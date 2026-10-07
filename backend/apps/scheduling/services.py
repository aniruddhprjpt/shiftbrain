"""Glue between the database and the pure rota engine."""

from collections import Counter, defaultdict
from datetime import date, time, timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction

from apps.availability.models import week_availability
from apps.staff.models import StaffMember

from . import engine
from .models import Schedule, Shift

FAIRNESS_LOOKBACK_WEEKS = 4


class ScheduleLocked(Exception):
    """The week is already published, so it can't be regenerated."""


def build_candidates(staff: list[StaffMember], week_start: date) -> list[engine.Candidate]:
    """Staff → engine candidates: their resolved availability for the week plus recent hours for fairness."""
    weeks = week_availability(staff, week_start)
    past = Counter()
    for sh in Shift.objects.filter(
        staff__in=staff,
        schedule__status=Schedule.Status.PUBLISHED,
        date__gte=week_start - timedelta(weeks=FAIRNESS_LOOKBACK_WEEKS),
        date__lt=week_start,
    ).only("staff_id", "date", "start_time", "end_time"):
        past[sh.staff_id] += sh.hours
    return [
        engine.Candidate(
            id=s.id,
            roles=frozenset(s.role_tags),
            max_hours=s.max_hours_week,
            seniority=s.seniority_level,
            past_weekly_hours=past[s.id] / FAIRNESS_LOOKBACK_WEEKS,
            days={date.fromisoformat(d["date"]): d for d in weeks[s.id].days.values()},
        )
        for s in staff
    ]


def template_slots(business, week_start: date) -> list[tuple[date, time, time, str]]:
    """The week's required shifts from the owner's templates, one entry per person needed."""
    return [
        (week_start + timedelta(days=t.weekday), t.start_time, t.end_time, t.role)
        for t in business.shift_templates.all()
        for _ in range(t.headcount)
    ]


@transaction.atomic
def generate_schedule(business, week_start: date) -> Schedule:
    """Build (or rebuild) the draft rota for a week. Shifts the owner set by hand are kept."""
    schedule, _ = Schedule.objects.select_for_update().get_or_create(business=business, week_start_date=week_start)
    if schedule.status == Schedule.Status.PUBLISHED:
        raise ScheduleLocked("This week's rota is already published.")

    fixed_shifts = list(schedule.shifts.filter(is_override=True))
    schedule.shifts.filter(is_override=False).delete()

    # Hand-set shifts already cover matching template slots.
    covered = Counter((s.date, s.start_time, s.end_time, s.role_required) for s in fixed_shifts)
    needed = []
    for spec in template_slots(business, week_start):
        if covered[spec]:
            covered[spec] -= 1
        else:
            needed.append(spec)

    from apps.prediction.services import forecast_week, slot_demand_level  # optional: works with no sales data

    from apps.billing.plans import PREDICTION, has

    forecaster, preds = forecast_week(business, week_start) if has(business, PREDICTION) else (None, {})
    slots = [
        engine.Slot(i, *engine.bounds(d, s, e), role, demand=slot_demand_level(forecaster, preds, d, s, e))
        for i, (d, s, e, role) in enumerate(needed)
    ]
    staff = list(StaffMember.objects.filter(business=business, is_active=True))
    fixed = defaultdict(list)
    for sh in fixed_shifts:
        if sh.staff_id:
            slot = sh.as_slot()
            fixed[sh.staff_id].append((slot.start, slot.end))

    result = engine.generate(slots, build_candidates(staff, week_start), fixed)
    Shift.objects.bulk_create(
        Shift(
            schedule=schedule,
            staff_id=result[i][0],
            date=d,
            start_time=s,
            end_time=e,
            role_required=role,
            confidence=round(result[i][1] / engine.MAX_SCORE, 2) if result[i][0] else None,
        )
        for i, (d, s, e, role) in enumerate(needed)
    )
    schedule.generated_by = Schedule.GeneratedBy.AI
    schedule.save(update_fields=["generated_by", "updated_at"])
    return schedule


def bookings(shifts: list[Shift]):
    booked, hours = defaultdict(list), defaultdict(float)
    for sh in shifts:
        if sh.staff_id:
            slot = sh.as_slot()
            booked[sh.staff_id].append((slot.start, slot.end, sh.id))
            hours[sh.staff_id] += slot.hours
    return booked, hours


def _money(value: Decimal) -> str:
    return str(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def schedule_payload(schedule: Schedule) -> dict:
    """Everything the rota screen needs: shifts with warnings, hours and cost per person, totals."""
    shifts = list(schedule.shifts.select_related("staff"))
    staff = {sh.staff_id: sh.staff for sh in shifts if sh.staff_id}
    candidates = {c.id: c for c in build_candidates(list(staff.values()), schedule.week_start_date)}
    booked, hours = bookings(shifts)

    rows = []
    for sh in shifts:
        if not sh.staff_id:
            warnings = ["Nobody assigned"]
        elif not sh.staff.is_active:
            warnings = [f"{sh.staff.name} is no longer on the team"]
        else:
            others = [b for b in booked[sh.staff_id] if b[2] != sh.id]
            warnings = engine.problems(candidates[sh.staff_id], sh.as_slot(), others, hours[sh.staff_id] - sh.hours)
        rows.append(
            {
                "id": sh.id,
                "date": sh.date,
                "start_time": sh.start_time.strftime("%H:%M"),
                "end_time": sh.end_time.strftime("%H:%M"),
                "role_required": sh.role_required,
                "staff_id": sh.staff_id,
                "staff_name": sh.staff.name if sh.staff_id else None,
                "is_override": sh.is_override,
                "confidence": sh.confidence,
                "hours": round(sh.hours, 2),
                "warnings": warnings,
            }
        )

    summary, total_cost = [], Decimal(0)
    for sid, s in sorted(staff.items(), key=lambda kv: kv[1].name):
        cost = s.hourly_rate * Decimal(str(round(hours[sid], 2)))
        total_cost += cost
        summary.append(
            {
                "staff_id": sid,
                "name": s.name,
                "hours": round(hours[sid], 2),
                "max_hours": s.max_hours_week,
                "shifts": len(booked[sid]),
                "cost": _money(cost),
            }
        )

    return {
        "id": schedule.id,
        "week_start": schedule.week_start_date,
        "status": schedule.status,
        "generated_by": schedule.generated_by,
        "published_at": schedule.published_at,
        "shifts": rows,
        "staff_summary": summary,
        "totals": {
            "shifts": len(rows),
            "unfilled": sum(1 for r in rows if r["staff_id"] is None),
            "with_warnings": sum(1 for r in rows if r["staff_id"] and r["warnings"]),
            "hours": round(sum(hours.values()), 2),
            "cost": _money(total_cost),
        },
    }


def rank_candidates(schedule: Schedule, day: date, start: time, end: time, role: str, exclude_shift_id: int | None = None):
    """Everyone on the team, best fit first, with the reasons anyone is a poor fit — for the shift editor."""
    staff = list(StaffMember.objects.filter(business=schedule.business_id, is_active=True))
    candidates = build_candidates(staff, schedule.week_start_date)
    others = list(schedule.shifts.exclude(id=exclude_shift_id).filter(staff__isnull=False))
    booked, hours = bookings(others)
    slot = engine.Slot(0, *engine.bounds(day, start, end), role)
    loads = {c.id: engine.load_after(c, slot, hours[c.id]) for c in candidates}
    max_load = max(loads.values(), default=0)
    names = {s.id: s.name for s in staff}
    rows = [
        {
            "staff_id": c.id,
            "name": names[c.id],
            "problems": engine.problems(c, slot, booked[c.id], hours[c.id]),
            "score": round(engine.score(c, slot, loads[c.id], max_load) / engine.MAX_SCORE, 2),
            "hours_this_week": round(hours[c.id], 2),
        }
        for c in candidates
    ]
    rows.sort(key=lambda r: (bool(r["problems"]), -r["score"], r["name"]))
    return rows
