"""Sick cover agent.

  1. Someone can't make a shift (magic link or texting SICK) → the shift is unassigned and a callout opens.
  2. Ask the best replacements in waves of 3 (everyone at once if the shift starts within 3h):
     ranked by skill match → fairness (least loaded vs their own limit) → their preference for that day.
     Only people who could legally work it are asked: role, availability, time off, hour limit, 11h rest.
  3. First YES gets the shift; owner and the person who called out are told.
  4. All NO → next wave straight away. Every 10 minutes without a YES → next wave.
  5. 30 minutes without cover (or nobody left to ask) → text the owner with numbered options.
     They can reply "1" to assign. Late YESes are still accepted until the shift is filled.
"""

import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.billing.plans import SICK_COVER, has
from apps.notifications.models import Notification
from apps.notifications.services import notify, notify_owner, pick_route
from apps.scheduling import engine
from apps.scheduling.models import Schedule, Shift
from apps.scheduling.notify import shift_line
from apps.scheduling.services import bookings, build_candidates
from apps.staff.models import StaffMember

from .models import Callout, CalloutRequest

WAVE_SIZE = 3
WAVE_INTERVAL = timedelta(minutes=10)
ESCALATE_AFTER = timedelta(minutes=30)
URGENT_WITHIN = timedelta(hours=3)
MAX_URGENT_ASKS = 20
SICK_BY_TEXT_WINDOW = timedelta(hours=48)

YES_WORDS = {"YES", "Y", "YEP", "YEAH", "YUP", "OK", "OKAY", "SURE"}
NO_WORDS = {"NO", "N", "NOPE", "NAH"}
SICK_WORDS = {"SICK", "ILL", "UNWELL", "CANT", "CANNOT"}
STOP_WORDS = {"STOP", "STOPALL", "UNSUBSCRIBE", "CANCEL", "END", "QUIT"}  # Twilio's standard opt-out keywords
START_WORDS = {"START", "UNSTOP"}


class CalloutError(Exception):
    """Shown to the person as-is."""


# ---------- helpers ----------


def shift_start(shift: Shift) -> datetime:
    return datetime.combine(shift.date, shift.start_time, tzinfo=ZoneInfo(shift.schedule.business.timezone))


def describe(shift: Shift) -> str:
    """"Tue 13 2pm-8pm barista" """
    return shift_line(shift).replace(": ", " ", 1)


def _first(name: str | None) -> str:
    return (name or "someone").split(" ")[0]


def _ranked(callout: Callout, exclude: set[int]) -> list[StaffMember]:
    """People who could legally take the shift, best first."""
    shift = callout.shift
    schedule = shift.schedule
    staff = [
        s
        for s in StaffMember.objects.filter(business_id=schedule.business_id, is_active=True).exclude(id__in=exclude)
        if pick_route(s)
    ]
    if not staff:
        return []
    candidates = {c.id: c for c in build_candidates(staff, schedule.week_start_date)}
    booked, hours = bookings(list(schedule.shifts.exclude(pk=shift.pk).filter(staff__isnull=False)))
    slot = shift.as_slot()
    ranked = []
    for s in staff:
        c = candidates[s.id]
        if engine.problems(c, slot, booked[s.id], hours[s.id]):
            continue
        skill = 1 if slot.role and slot.role in c.roles else 0
        fairness = engine.load_after(c, slot, hours[s.id])
        preference = (c.days.get(slot.start.date()) or {}).get("preference", 2)
        ranked.append(((-skill, round(fairness, 4), -preference, s.name), s))
    ranked.sort(key=lambda r: r[0])
    return [s for _, s in ranked]


def problems_for(staff: StaffMember, shift: Shift) -> list[str]:
    schedule = shift.schedule
    c = build_candidates([staff], schedule.week_start_date)[0]
    booked, hours = bookings(list(schedule.shifts.exclude(pk=shift.pk).filter(staff=staff)))
    return engine.problems(c, shift.as_slot(), booked[staff.id], hours[staff.id])


def _lock(callout_id: int) -> Callout:
    # of=("self",): lock only the callout row. Postgres refuses FOR UPDATE across the nullable `staff`
    # join (SQLite ignores row locks entirely, so only Postgres catches this).
    return Callout.objects.select_for_update(of=("self",)).select_related("shift__schedule__business", "staff").get(pk=callout_id)


# ---------- the agent ----------


def start_callout(shift: Shift, staff: StaffMember, reason: str = "", via: str = Callout.Via.LINK, now: datetime | None = None) -> Callout:
    now = now or timezone.now()
    with transaction.atomic():
        shift = Shift.objects.select_for_update(of=("self",)).select_related("schedule__business").get(pk=shift.pk)
        existing = shift.callouts.filter(status__in=Callout.ACTIVE).first()
        if existing:
            return existing  # tapped twice, or texted after tapping
        if shift.staff_id != staff.id:
            raise CalloutError("That isn't your shift.")
        if shift.schedule.status != Schedule.Status.PUBLISHED:
            raise CalloutError("That rota hasn't been published yet — let your manager know directly.")
        if shift_start(shift) <= now:
            raise CalloutError("That shift has already started — please phone your manager.")
        callout = Callout.objects.create(shift=shift, staff=staff, reason=reason.strip()[:200], via=via)
        shift.staff, shift.is_override, shift.confidence = None, True, None
        shift.save(update_fields=["staff", "is_override", "confidence"])
        if has(shift.schedule.business, SICK_COVER):
            dispatch(callout, now)
        else:
            escalate(callout, now)  # Starter: no automatic outreach — the owner hears straight away
    return callout


def dispatch(callout: Callout, now: datetime | None = None) -> int:
    """Ask the next wave. Escalates if there's nobody left to ask and nobody still deciding."""
    now = now or timezone.now()
    shift = callout.shift
    asked = set(callout.requests.values_list("staff_id", flat=True)) | {callout.staff_id}
    people = _ranked(callout, asked)
    urgent = shift_start(shift) - now <= URGENT_WITHIN
    people = people[:MAX_URGENT_ASKS] if urgent else people[:WAVE_SIZE]

    business = shift.schedule.business
    for s in people:
        req = CalloutRequest.objects.create(callout=callout, staff=s)
        notify(
            s,
            Notification.Type.COVER_REQUEST,
            f"{business.name}: can you cover {describe(shift)}? Reply YES or NO.\nOr tap: {s.magic_link}",
            f"cover:{req.id}",
        )
    if people:
        callout.status, callout.last_wave_at = Callout.Status.COVERING, now
        callout.save(update_fields=["status", "last_wave_at"])
    elif not callout.requests.filter(response=CalloutRequest.Response.PENDING).exists():
        escalate(callout, now)
    return len(people)


def escalate(callout: Callout, now: datetime | None = None):
    """Hand over to the owner, with up to three people they could put on it."""
    if callout.status == Callout.Status.ESCALATED:
        return
    shift = callout.shift
    business = shift.schedule.business
    said_no = set(callout.requests.exclude(response=CalloutRequest.Response.PENDING).values_list("staff_id", flat=True))
    options = _ranked(callout, said_no | {callout.staff_id})[:3]
    callout.status, callout.escalated_at = Callout.Status.ESCALATED, now or timezone.now()
    callout.options = [s.id for s in options]
    callout.save(update_fields=["status", "escalated_at", "options"])

    said = {"pending": "no reply", "no": "no", "blocked": "can't, rules"}
    asked = [f"{_first(r.staff.name)} ({said[r.response]})" for r in callout.requests.select_related("staff") if r.response in said]
    lines = [f"{business.name}: no cover yet for {_first(callout.staff.name if callout.staff else None)}'s shift {describe(shift)}."]
    if asked:
        lines.append(f"Asked: {', '.join(asked)}.")
    if options:
        lines.append("Reply with a number to put them on it:")
        lines += [f"{i} {s.name}" for i, s in enumerate(options, start=1)]
    else:
        lines.append("Nobody else can take it without breaking hours or rest rules.")
    lines.append(f"Or open the rota: {settings.FRONTEND_URL}/schedule?week={shift.schedule.week_start_date.isoformat()}")
    notify_owner(business, Notification.Type.OWNER_ALERT, "\n".join(lines), f"escalate:{callout.id}")


def cover(callout: Callout, staff: StaffMember, by_owner: bool, now: datetime | None = None):
    """Put `staff` on the shift and tell the people who need to know."""
    shift = callout.shift
    business = shift.schedule.business
    shift.staff, shift.is_override = staff, True
    shift.save(update_fields=["staff", "is_override"])
    callout.status, callout.replacement, callout.resolved_at = Callout.Status.COVERED, staff, now or timezone.now()
    callout.save(update_fields=["status", "replacement", "resolved_at"])

    when = describe(shift)
    if by_owner:
        notify(staff, Notification.Type.COVER_UPDATE, f"{business.name}: you've been put on {when} to cover. Your shifts: {staff.magic_link}", f"assigned:{callout.id}")
    else:
        notify_owner(business, Notification.Type.OWNER_ALERT, f"{business.name}: {staff.name} is covering {_first(callout.staff.name if callout.staff else None)}'s shift {when}. Rota updated.", f"covered:{callout.id}")
    if callout.staff:
        notify(callout.staff, Notification.Type.COVER_UPDATE, f"{business.name}: {_first(staff.name)} is covering your shift {when}. Hope all's OK.", f"covered-caller:{callout.id}")


def respond(request_id: int, yes: bool, now: datetime | None = None) -> tuple[str, str]:
    """A YES/NO from someone we asked. Returns (outcome, message for them)."""
    now = now or timezone.now()
    with transaction.atomic():
        callout_id = CalloutRequest.objects.values_list("callout_id", flat=True).get(pk=request_id)
        callout = _lock(callout_id)  # lock the callout first: two YESes at once get served one after the other
        req = CalloutRequest.objects.select_for_update(of=("self",)).select_related("staff").get(pk=request_id)
        shift = callout.shift
        if req.response != CalloutRequest.Response.PENDING:
            return "already", "You've already replied - thanks."
        req.responded_at = now
        if not yes:
            req.response = CalloutRequest.Response.NO
            req.save(update_fields=["response", "responded_at"])
            if callout.status == Callout.Status.COVERING and not callout.requests.filter(response=CalloutRequest.Response.PENDING).exists():
                dispatch(callout, now)  # everyone asked said no — don't wait for the timer
            return "no", "No problem, thanks for letting us know."
        if not callout.is_active or shift.staff_id:
            req.response = CalloutRequest.Response.LATE
            req.save(update_fields=["response", "responded_at"])
            return "late", "Thanks! Someone's already covering it, so you're not needed this time."
        if shift_start(shift) <= now:
            req.response = CalloutRequest.Response.LATE
            req.save(update_fields=["response", "responded_at"])
            return "late", "That shift has already started - thanks anyway."
        blocked = problems_for(req.staff, shift)
        if blocked:
            req.response = CalloutRequest.Response.BLOCKED
            req.save(update_fields=["response", "responded_at"])
            return "blocked", f"Thanks, but you can't take this one: {blocked[0].lower()}."
        req.response = CalloutRequest.Response.YES
        req.save(update_fields=["response", "responded_at"])
        cover(callout, req.staff, by_owner=False, now=now)
        return "yes", f"Thanks! You're on {describe(shift)}."


def assign_by_owner(callout_id: int, staff: StaffMember, now: datetime | None = None) -> Callout:
    with transaction.atomic():
        callout = _lock(callout_id)
        if not callout.is_active:
            raise CalloutError("That shift is already covered.")
        if staff.business_id != callout.shift.schedule.business_id or not staff.is_active:
            raise CalloutError("That person isn't on your team.")
        cover(callout, staff, by_owner=True, now=now)
        return callout


def resolve_if_filled(shift: Shift):
    """The owner filled the shift in the rota editor — close any open callout quietly."""
    if shift.staff_id:
        Callout.objects.filter(shift=shift, status__in=Callout.ACTIVE).update(
            status=Callout.Status.COVERED, replacement_id=shift.staff_id, resolved_at=timezone.now()
        )


def sweep(now: datetime | None = None) -> None:
    """Runs every minute: next waves, escalations, and tidying callouts resolved elsewhere."""
    now = now or timezone.now()
    ids = Callout.objects.filter(
        status__in=[Callout.Status.OPEN, Callout.Status.COVERING], shift__date__gte=now.date() - timedelta(days=1)
    ).values_list("id", flat=True)
    for callout_id in ids:
        with transaction.atomic():
            callout = _lock(callout_id)
            if not callout.is_active or callout.status == Callout.Status.ESCALATED:
                continue
            if callout.shift.staff_id:
                resolve_if_filled(callout.shift)
            elif shift_start(callout.shift) <= now or now - callout.created_at >= ESCALATE_AFTER:
                escalate(callout, now)
            elif callout.last_wave_at is None or now - callout.last_wave_at >= WAVE_INTERVAL:
                dispatch(callout, now)


# ---------- incoming texts ----------


def _first_word(body: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", (body or "").strip().split(" ")[0].upper()) if body and body.strip() else ""


def handle_inbound(phone: str, body: str, message_id: str, channel: str = Notification.Channel.SMS) -> str:
    """A text arrived. Staff: YES/NO to a cover request, or SICK. Owner: a number to pick an option.
    Returns what happened (for logs/tests). Replies go out through the normal (deduped) pipeline."""
    word = _first_word(body)
    reply_key = f"reply:{message_id}"

    # Opt-out keywords (Twilio sends its own confirmation; texting someone after STOP is blocked anyway).
    if word in STOP_WORDS | START_WORDS:
        StaffMember.objects.filter(phone=phone).update(sms_opt_out=word in STOP_WORDS)
        return "opted-out" if word in STOP_WORDS else "opted-in"

    staff_list = list(StaffMember.objects.filter(phone=phone, is_active=True).select_related("business"))

    def reply(staff: StaffMember, text: str):
        notify(staff, Notification.Type.REPLY, text, reply_key, channel=channel)

    if staff_list:
        now = timezone.now()
        pending = [
            r
            for r in CalloutRequest.objects.filter(
                staff__in=staff_list, response=CalloutRequest.Response.PENDING, callout__status__in=Callout.ACTIVE
            ).select_related("callout__shift__schedule__business", "staff")
            if shift_start(r.callout.shift) > now
        ]
        if pending and word in YES_WORDS | NO_WORDS:
            req = pending[0]  # oldest first
            outcome, message = respond(req.id, word in YES_WORDS)
            reply(req.staff, f"{message} Your shifts: {req.staff.magic_link}" if outcome == "yes" else message)
            return f"cover-{outcome}"
        if word in SICK_WORDS:
            for s in staff_list:
                shift = (
                    Shift.objects.filter(staff=s, schedule__status=Schedule.Status.PUBLISHED, date__gte=now.date())
                    .select_related("schedule__business")
                    .order_by("date", "start_time")
                    .first()
                )
                if shift and now < shift_start(shift) <= now + SICK_BY_TEXT_WINDOW:
                    try:
                        start_callout(shift, s, reason=body, via=Callout.Via.SMS)
                    except CalloutError as e:
                        reply(s, str(e))
                        return "sick-error"
                    reply(s, f"Sorry to hear that. We're finding cover for your shift {describe(shift)} and will let {s.business.name} know.")
                    return "sick"
            reply(staff_list[0], "You don't have a shift in the next 2 days. For anything else, please contact your manager.")
            return "sick-no-shift"
        s = staff_list[0]
        reply(s, f"Reply SICK if you can't make your next shift, or YES/NO to a cover request. Your shifts: {s.magic_link}")
        return "help"

    owner = User.objects.filter(phone=phone, business__isnull=False).select_related("business").first()
    if owner and word.isdigit():
        business = owner.business
        escalated = [
            c
            for c in Callout.objects.filter(status=Callout.Status.ESCALATED, shift__schedule__business=business).select_related("shift__schedule__business")
            if shift_start(c.shift) > timezone.now()
        ]
        link = f"{settings.FRONTEND_URL}/schedule"

        def tell_owner(text: str):
            notify_owner(business, Notification.Type.REPLY, text, reply_key)

        if len(escalated) != 1:
            tell_owner(f"There's {'more than one shift' if escalated else 'no shift'} waiting for cover - choose in ShiftBrain: {link}")
            return "owner-ambiguous"
        callout, choice = escalated[0], int(word)
        if not 1 <= choice <= len(callout.options):
            tell_owner(f"Reply with a number from 1 to {len(callout.options)}, or choose in ShiftBrain: {link}" if callout.options else f"Choose in ShiftBrain: {link}")
            return "owner-bad-choice"
        staff = StaffMember.objects.get(pk=callout.options[choice - 1])
        try:
            assign_by_owner(callout.id, staff)
        except CalloutError as e:
            tell_owner(str(e))
            return "owner-error"
        tell_owner(f"Done - {staff.name} is on {describe(callout.shift)}. We've told them.")
        return "owner-assigned"
    return "ignored"  # unknown number: never reply to strangers
