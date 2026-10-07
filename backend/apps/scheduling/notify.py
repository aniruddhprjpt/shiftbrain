"""What staff get told about the rota, and when. Keeps texts few and short: SMS costs money."""

from functools import partial
from hashlib import sha1

from django.conf import settings
from django.core.cache import cache
from django.db import transaction

from apps.notifications.models import Notification
from apps.billing.plans import SMS, has
from apps.notifications.services import notify, pick_route

from .models import Schedule, Shift


def _time(t) -> str:
    """07:00 → 7am, 15:30 → 3:30pm"""
    suffix = "am" if t.hour < 12 else "pm"
    hour = t.hour % 12 or 12
    return f"{hour}:{t.minute:02d}{suffix}" if t.minute else f"{hour}{suffix}"


def shift_line(sh: Shift) -> str:
    role = f" {sh.role_required}" if sh.role_required else ""
    return f"{sh.date:%a} {sh.date.day}: {_time(sh.start_time)}-{_time(sh.end_time)}{role}"


def _week(schedule: Schedule) -> str:
    d = schedule.week_start_date
    return f"w/c {d.day} {d:%b}"


def send_rota_message(schedule: Schedule, staff) -> Notification | None:
    """Tell one person their shifts for this rota — only if it differs from what we last told them.

    First message = "here are your shifts"; later ones = "your shifts have changed". Undoing a change
    before the update goes out means nothing is sent at all.
    """
    shifts = list(schedule.shifts.filter(staff=staff).order_by("date", "start_time"))
    lines = "\n".join(shift_line(s) for s in shifts)
    digest = sha1(lines.encode()).hexdigest()[:12]
    prefix = f"rota:{schedule.id}:{staff.id}:"
    told = Notification.objects.filter(dedupe_key__startswith=prefix).exclude(dedupe_key__endswith=":sms-fallback")
    previous = told.order_by("-id").first()
    if previous is not None and previous.dedupe_key.endswith(f":{digest}"):
        return None  # they already know exactly this
    if previous is None and not shifts:
        return None  # never told them anything, nothing to take back

    business = schedule.business
    if previous is None:
        kind = Notification.Type.SCHEDULE_PUBLISHED
        body = f"{business.name}: your shifts for {_week(schedule)}\n{lines}\nSee your rota: {staff.magic_link}"
    elif shifts:
        kind = Notification.Type.SCHEDULE_UPDATED
        body = f"{business.name}: your shifts for {_week(schedule)} have changed. Now:\n{lines}\n{staff.magic_link}"
    else:
        kind = Notification.Type.SCHEDULE_UPDATED
        body = f"{business.name}: you're no longer on the rota for {_week(schedule)}.\n{staff.magic_link}"
    return notify(staff, kind, body, f"{prefix}{told.count() + 1}:{digest}")


def notify_schedule_published(schedule: Schedule) -> tuple[int, list[str]]:
    """One message per person with all their shifts — not one per shift.
    Returns (how many were queued, names of people we had no way to reach on this plan)."""
    staff_ids = schedule.shifts.filter(staff__isnull=False, staff__is_active=True).values_list("staff_id", flat=True).distinct()
    staff = list(schedule.business.staff_members.filter(id__in=list(staff_ids)))
    texts_allowed = has(schedule.business, SMS)
    unreachable = [s.name for s in staff if pick_route(s, texts_allowed) is None]
    sent = sum(1 for s in staff if s.name not in unreachable and send_rota_message(schedule, s))
    return sent, unreachable


def queue_rota_updates(schedule: Schedule, staff_ids) -> None:
    """After an edit to a published rota: wait a couple of minutes, then send each affected person
    their current shifts. Several quick edits collapse into one text."""
    if schedule.status != Schedule.Status.PUBLISHED:
        return
    from .tasks import send_rota_update

    delay = settings.SCHEDULE_UPDATE_DELAY_SECONDS
    for sid in {s for s in staff_ids if s}:
        if cache.add(f"rota-update:{schedule.id}:{sid}", 1, timeout=delay * 5):
            transaction.on_commit(partial(send_rota_update.apply_async, (schedule.id, sid), countdown=delay))
