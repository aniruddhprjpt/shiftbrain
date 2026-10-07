import re
from datetime import date, timedelta

from django.db import transaction
from rest_framework import serializers

from .models import DAY_KEYS, PREF_NEUTRAL, SUBMIT_WEEKS_AHEAD, Availability, TimeOffRequest, monday_of

_TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
MAX_TIME_OFF_DAYS = 60


def parse_week(value: str | None, default: date) -> date:
    """`?week=` query param → the Monday of that week."""
    if not value:
        return default
    try:
        return monday_of(date.fromisoformat(value))
    except ValueError:
        raise serializers.ValidationError({"week": "Use a date like 2026-10-12."})


def clean_days(value) -> dict:
    """Validate and normalise a 7-day availability object. Extra keys sent back by clients are dropped."""
    if not isinstance(value, dict):
        raise serializers.ValidationError("Expected one entry per day.")
    missing = [k for k in DAY_KEYS if k not in value]
    if missing:
        raise serializers.ValidationError(f"Missing days: {', '.join(missing)}.")

    out, errors = {}, {}
    for key in DAY_KEYS:
        day = value[key]
        if not isinstance(day, dict) or not isinstance(day.get("available"), bool):
            errors[key] = "Say whether you're available."
            continue
        pref = day.get("preference", PREF_NEUTRAL)
        if isinstance(pref, bool) or pref not in (1, 2, 3):
            errors[key] = "Preference must be 1, 2 or 3."
            continue
        start, end = day.get("start") or None, day.get("end") or None
        if not day["available"]:
            start = end = None  # hours mean nothing on a day off
        elif (start is None) != (end is None):
            errors[key] = "Set both a start and end time, or neither."
            continue
        elif start is not None:
            if not (isinstance(start, str) and isinstance(end, str) and _TIME.match(start) and _TIME.match(end)):
                errors[key] = "Times must look like 09:00."
                continue
            # ponytail: same-day windows only; add overnight (end < start) when late-night venues ask
            if start >= end:
                errors[key] = "End time must be after start time."
                continue
        out[key] = {"available": day["available"], "start": start, "end": end, "preference": pref}
    if errors:
        raise serializers.ValidationError(errors)
    return out


class AvailabilitySubmitSerializer(serializers.Serializer):
    """Staff submission via magic link. context: {"staff": StaffMember}."""

    week_start = serializers.DateField(required=False, allow_null=True)
    recurring = serializers.BooleanField(default=False)
    days = serializers.JSONField()
    notes = serializers.CharField(required=False, allow_blank=True, max_length=500, default="")
    save_as_pattern = serializers.BooleanField(default=False, help_text="Also make this my usual week.")

    def validate_days(self, value):
        return clean_days(value)

    def validate_notes(self, value):
        return value.strip()

    def validate(self, attrs):
        if attrs["recurring"]:
            attrs["week_start"] = None
            return attrs
        week = attrs.get("week_start")
        if week is None:
            raise serializers.ValidationError({"week_start": "Pick a week."})
        if week.weekday() != 0:
            raise serializers.ValidationError({"week_start": "Weeks start on a Monday."})
        this_monday = monday_of(self.context["staff"].business.today())
        if week < this_monday:
            raise serializers.ValidationError({"week_start": "That week has already passed."})
        if week > this_monday + timedelta(weeks=SUBMIT_WEEKS_AHEAD):
            raise serializers.ValidationError({"week_start": f"You can plan up to {SUBMIT_WEEKS_AHEAD} weeks ahead."})
        return attrs

    @transaction.atomic
    def save(self):
        staff, d = self.context["staff"], self.validated_data
        row = Availability.submit(staff, d["days"], d["notes"], week_start=d["week_start"])
        if d["save_as_pattern"] and not d["recurring"]:
            Availability.submit(staff, d["days"], week_start=None)
        return row


class TimeOffSerializer(serializers.ModelSerializer):
    staff_id = serializers.IntegerField(read_only=True)
    staff_name = serializers.CharField(source="staff.name", read_only=True)

    class Meta:
        model = TimeOffRequest
        fields = ["id", "staff_id", "staff_name", "start_date", "end_date", "reason", "status", "decided_at", "created_at"]
        read_only_fields = ["status", "decided_at", "created_at"]

    def validate_reason(self, value):
        value = " ".join(value.split())
        if not value:
            raise serializers.ValidationError("Let your manager know why — a word or two is fine.")
        return value

    def validate(self, attrs):
        staff = self.context["staff"]
        start, end = attrs["start_date"], attrs["end_date"]
        if start < staff.business.today():
            raise serializers.ValidationError({"start_date": "Pick a date from today onwards."})
        if end < start:
            raise serializers.ValidationError({"end_date": "The last day can't be before the first day."})
        if (end - start).days + 1 > MAX_TIME_OFF_DAYS:
            raise serializers.ValidationError({"end_date": f"Up to {MAX_TIME_OFF_DAYS} days per request."})
        overlap = staff.time_off_requests.filter(start_date__lte=end, end_date__gte=start).exclude(
            status=TimeOffRequest.Status.DECLINED
        )
        if overlap.exists():
            raise serializers.ValidationError({"start_date": "You've already asked for time off on some of these days."})
        return attrs

    def create(self, validated_data):
        return TimeOffRequest.objects.create(staff=self.context["staff"], **validated_data)
