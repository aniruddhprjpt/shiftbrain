import copy
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from django.db import models
from django.db.models import F, Q
from django.utils import timezone

DAY_KEYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")

# Day preference, used by the scheduler's score (preference × 2).
PREF_RATHER_NOT = 1
PREF_NEUTRAL = 2  # no answer / didn't say
PREF_KEEN = 3

SUBMIT_WEEKS_AHEAD = 5  # staff can plan this week + 5 more


def default_days() -> dict:
    """What we assume for someone who hasn't told us anything: free all week, no strong feelings."""
    return {k: {"available": True, "start": None, "end": None, "preference": PREF_NEUTRAL} for k in DAY_KEYS}


def monday_of(d: date) -> date:
    return d - timedelta(days=d.weekday())


class Availability(models.Model):
    """One staff member's availability: either for a specific week, or their recurring "usual week".

    A specific week beats the usual week, which beats `default_days()`.
    days = {"mon": {"available": bool, "start": "HH:MM"|None, "end": "HH:MM"|None, "preference": 1-3}, ...}
    """

    staff = models.ForeignKey("staff.StaffMember", on_delete=models.CASCADE, related_name="availabilities")
    week_start_date = models.DateField(null=True, blank=True, help_text="Monday. Empty for the recurring pattern.")
    days = models.JSONField(default=default_days)
    recurring = models.BooleanField(default=False)
    notes = models.TextField(blank=True, max_length=500)
    submitted_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "availability"
        verbose_name_plural = "availability"
        constraints = [
            models.UniqueConstraint(
                fields=["staff", "week_start_date"], condition=Q(recurring=False), name="uniq_staff_week_availability"
            ),
            models.UniqueConstraint(fields=["staff"], condition=Q(recurring=True), name="uniq_staff_recurring_pattern"),
            models.CheckConstraint(
                condition=Q(recurring=True, week_start_date__isnull=True) | Q(recurring=False, week_start_date__isnull=False),
                name="availability_recurring_xor_week",
            ),
        ]

    def __str__(self):
        return f"{self.staff} — {'usual week' if self.recurring else self.week_start_date}"

    @classmethod
    def submit(cls, staff, days: dict, notes: str = "", week_start: date | None = None) -> "Availability":
        """Create or replace a week (or the recurring pattern when week_start is None)."""
        row, _ = cls.objects.update_or_create(
            staff=staff,
            recurring=week_start is None,
            week_start_date=week_start,
            defaults={"days": days, "notes": notes},
        )
        return row


class TimeOffRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        DECLINED = "declined", "Declined"

    staff = models.ForeignKey("staff.StaffMember", on_delete=models.CASCADE, related_name="time_off_requests")
    start_date = models.DateField()
    end_date = models.DateField()
    reason = models.CharField(max_length=300)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    decided_at = models.DateTimeField(null=True, blank=True)
    decided_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "time_off_requests"
        ordering = ["start_date", "id"]
        constraints = [
            models.CheckConstraint(condition=Q(end_date__gte=F("start_date")), name="time_off_end_after_start"),
        ]

    def __str__(self):
        return f"{self.staff}: {self.start_date}–{self.end_date} ({self.status})"

    def decide(self, approve: bool, user):
        """Owners can change their mind, so deciding again just overwrites."""
        self.status = self.Status.APPROVED if approve else self.Status.DECLINED
        self.decided_at = timezone.now()
        self.decided_by = user
        self.save(update_fields=["status", "decided_at", "decided_by"])


@dataclass
class EffectiveWeek:
    source: str  # "week" | "pattern" | "none"
    days: dict  # day key → {available, start, end, preference, date, time_off}
    notes: str = ""
    submitted_at: datetime | None = None
    time_off: list = field(default_factory=list)  # non-declined TimeOffRequests touching this week


def week_availability(staff_members, week_start: date) -> dict[int, EffectiveWeek]:
    """Resolve what each staff member can actually do in a given week. Three queries regardless of team size.

    Approved time off makes a day unavailable. Pending time off is flagged on the day but doesn't block it —
    the owner hasn't agreed yet.
    """
    ids = [s.id for s in staff_members]
    week_end = week_start + timedelta(days=6)
    weekly, patterns = {}, {}
    for row in Availability.objects.filter(
        Q(recurring=False, week_start_date=week_start) | Q(recurring=True), staff_id__in=ids
    ):
        (patterns if row.recurring else weekly)[row.staff_id] = row
    time_off = defaultdict(list)
    for req in TimeOffRequest.objects.filter(
        staff_id__in=ids, start_date__lte=week_end, end_date__gte=week_start
    ).exclude(status=TimeOffRequest.Status.DECLINED):
        time_off[req.staff_id].append(req)

    result = {}
    for sid in ids:
        row = weekly.get(sid) or patterns.get(sid)
        source = "week" if sid in weekly else "pattern" if row else "none"
        days = copy.deepcopy(row.days) if row else default_days()
        for i, key in enumerate(DAY_KEYS):
            day_date = week_start + timedelta(days=i)
            day = days[key]
            day["date"] = day_date.isoformat()
            day["time_off"] = None
            for req in time_off[sid]:
                if req.start_date <= day_date <= req.end_date:
                    day["time_off"] = req.status
                    if req.status == TimeOffRequest.Status.APPROVED:
                        day.update(available=False, start=None, end=None)
                        break
        result[sid] = EffectiveWeek(
            source=source,
            days=days,
            notes=row.notes if row else "",
            submitted_at=weekly[sid].submitted_at if sid in weekly else None,
            time_off=time_off[sid],
        )
    return result
