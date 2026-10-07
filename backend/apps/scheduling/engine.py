"""Rota generator. Pure Python, no database — services.py feeds it and saves the result.

Scored greedy assignment with a one-level repair (backtracking) step:
  1. Fill busy slots first (predicted demand), then the hardest (fewest people who could ever do them).
  2. For each slot, pick the feasible person with the best score:
       score = skill_match×3 + preference×2 + fairness_need×2 + seniority×1
  3. If nobody is free, try to free someone up by moving one of their other shifts to a third person.

Hard rules (never broken): role, availability incl. approved time off and time windows, the person's
weekly hour limit (max 48 — UK Working Time Regulations), 11h rest between shifts, no double-booking.

# ponytail: greedy + single-swap repair, fine for <50 staff; upgrade to OR-Tools/CP-SAT solver if >100 staff
"""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

MIN_REST = timedelta(hours=11)  # UK Working Time Regulations: 11 consecutive hours' rest in each 24
WEIGHTS = {"skill": 3, "preference": 2, "fairness": 2, "seniority": 1}
MAX_SCORE = sum(WEIGHTS.values())


def bounds(day: date, start: time, end: time) -> tuple[datetime, datetime]:
    """Shift times → datetimes. An end at or before the start means the shift runs past midnight."""
    s, e = datetime.combine(day, start), datetime.combine(day, end)
    if e <= s:
        e += timedelta(days=1)
    return s, e


@dataclass(frozen=True)
class Slot:
    key: int
    start: datetime
    end: datetime
    role: str = ""  # "" = anyone
    demand: float = 0.5  # predicted busyness 0–1 (0.5 = unknown)

    @property
    def hours(self) -> float:
        return (self.end - self.start).total_seconds() / 3600


@dataclass(frozen=True)
class Candidate:
    id: int
    roles: frozenset
    max_hours: float
    seniority: int  # 1-5
    past_weekly_hours: float  # average over the last 4 weeks, for fairness
    days: dict  # date → {"available", "start", "end", "preference", "time_off"}


Booking = tuple[datetime, datetime, int | None]  # (start, end, slot key or None for fixed shifts)


def problems(c: Candidate, slot: Slot, booked: list[Booking], hours: float) -> list[str]:
    """Why `c` can't (or shouldn't) work `slot`, given what they're already booked for. Empty = fine."""
    out = []
    if slot.role and slot.role not in c.roles:
        out.append(f"Not set up as {slot.role}")
    day = c.days.get(slot.start.date())
    if day is None or not day["available"]:
        out.append("On time off" if day and day.get("time_off") == "approved" else "Unavailable that day")
    elif day.get("start") and day.get("end"):
        win_start, win_end = bounds(slot.start.date(), time.fromisoformat(day["start"]), time.fromisoformat(day["end"]))
        if slot.start < win_start or slot.end > win_end:
            out.append(f"Only free {day['start']}–{day['end']}")
    if hours + slot.hours > c.max_hours + 1e-9:
        out.append(f"Goes over their {c.max_hours:g}h weekly limit")
    for s, e, _ in booked:
        if slot.start < e and s < slot.end:
            out.append("Clashes with another shift")
            break
        if slot.start < e + MIN_REST and s < slot.end + MIN_REST:
            out.append("Less than 11h rest between shifts")
            break
    return out


def load_after(c: Candidate, slot: Slot, hours_this_week: float) -> float:
    """Share of their own weekly capacity they'd be using if they took this slot (recent weeks included).

    Relative to each person's limit, so part-timers aren't pushed towards full-time hours just to
    "even out" with everyone else. Measured *after* the slot so a small gap now can't create a big one.
    """
    return (c.past_weekly_hours + hours_this_week + slot.hours) / c.max_hours


def score(c: Candidate, slot: Slot, load: float, max_load: float) -> float:
    """Higher = better fit. Each part is 0..1 before weighting.

    fairness_need: the spec's "most hours by anyone − this person's hours", normalised to 0..1
    using `load_after` — 1 for the least-loaded person, 0 for the most-loaded.
    """
    skill = 1.0 if slot.role else 0.5  # a role-specific match is worth more than "anyone"
    day = c.days.get(slot.start.date()) or {}
    preference = (day.get("preference", 2) - 1) / 2  # rather not 0, no answer 0.5, keen 1
    fairness = 1 - load / max_load if max_load > 0 else 1.0
    seniority = (c.seniority - 1) / 4
    return (
        WEIGHTS["skill"] * skill
        + WEIGHTS["preference"] * preference
        + WEIGHTS["fairness"] * fairness
        + WEIGHTS["seniority"] * seniority
    )


def busyness_bands(slots: list[Slot]) -> dict[int, int]:
    """Quiet (0) / normal (1) / busy (2), relative to this week's other slots — so it works the
    same for a quiet village cafe and a busy city bar. No forecast → everything is "normal"."""
    levels = sorted({s.demand for s in slots})
    if len(levels) < 2:
        return {s.key: 1 for s in slots}
    position = {v: i / (len(levels) - 1) for i, v in enumerate(levels)}
    return {s.key: 2 if position[s.demand] >= 2 / 3 else 1 if position[s.demand] >= 1 / 3 else 0 for s in slots}


def generate(
    slots: list[Slot], candidates: list[Candidate], fixed: dict[int, list[tuple[datetime, datetime]]] | None = None
) -> dict[int, tuple[int | None, float | None]]:
    """Assign each slot. `fixed` = shifts the owner already set by hand (they count towards hours and rest).

    Returns {slot.key: (staff id or None if unfilled, score or None)}.
    """
    fixed = fixed or {}
    booked: dict[int, list[Booking]] = {c.id: [(s, e, None) for s, e in fixed.get(c.id, [])] for c in candidates}
    hours = {cid: sum((e - s).total_seconds() / 3600 for s, e, _ in b) for cid, b in booked.items()}
    result: dict[int, tuple[int | None, float | None]] = {}
    slot_by_key = {s.key: s for s in slots}

    def scores(slot: Slot, options: list[Candidate]) -> dict[int, float]:
        loads = {c.id: load_after(c, slot, hours[c.id]) for c in candidates}
        max_load = max(loads.values())
        return {c.id: score(c, slot, loads[c.id], max_load) for c in options}

    def is_free(c: Candidate, slot: Slot) -> bool:
        return not problems(c, slot, booked[c.id], hours[c.id])

    def assign(c: Candidate, slot: Slot):
        result[slot.key] = (c.id, scores(slot, [c])[c.id])
        booked[c.id].append((slot.start, slot.end, slot.key))
        hours[c.id] += slot.hours

    def unassign(c: Candidate, slot: Slot):
        booked[c.id] = [b for b in booked[c.id] if b[2] != slot.key]
        hours[c.id] -= slot.hours
        del result[slot.key]

    def best(slot: Slot, exclude: int | None = None) -> Candidate | None:
        options = [c for c in candidates if c.id != exclude and is_free(c, slot)]
        if not options:
            return None
        s = scores(slot, options)
        return max(options, key=lambda c: (s[c.id], -c.id))

    def repair(slot: Slot) -> Candidate | None:
        """Someone could do this slot but is tied up: hand one of their shifts to a third person."""
        for c in candidates:
            if problems(c, slot, [], 0):
                continue  # couldn't do it even with a free week
            for _, _, key in list(booked[c.id]):
                if key is None:
                    continue  # owner's fixed shifts stay put
                other = slot_by_key[key]
                unassign(c, other)
                if is_free(c, slot):
                    replacement = best(other, exclude=c.id)
                    if replacement:
                        assign(replacement, other)
                        return c
                assign(c, other)
        return None

    # Busy shifts first, so if there aren't enough people it's the quiet shifts left empty.
    # Within the same busyness band, hardest first: those the fewest people could ever cover.
    reach = {s.key: sum(1 for c in candidates if not problems(c, s, [], 0)) for s in slots}
    band = busyness_bands(slots)
    for slot in sorted(slots, key=lambda s: (-band[s.key], reach[s.key], s.start, s.key)):
        chosen = best(slot) or repair(slot)
        if chosen:
            assign(chosen, slot)
        else:
            result[slot.key] = (None, None)
    return result
