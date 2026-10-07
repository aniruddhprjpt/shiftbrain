from django.db import models
from django.db.models import Q


class Callout(models.Model):
    """Someone can't make a shift. The agent works it until it's covered or handed to the owner."""

    class Status(models.TextChoices):
        OPEN = "open", "Open"  # created, nobody asked yet
        COVERING = "covering", "Finding cover"  # requests out
        COVERED = "covered", "Covered"
        ESCALATED = "escalated", "Needs owner"  # owner told; YES replies still accepted

    class Via(models.TextChoices):
        LINK = "link", "Magic link"
        SMS = "sms", "Text message"

    ACTIVE = (Status.OPEN, Status.COVERING, Status.ESCALATED)

    shift = models.ForeignKey("scheduling.Shift", on_delete=models.CASCADE, related_name="callouts")
    staff = models.ForeignKey("staff.StaffMember", null=True, on_delete=models.SET_NULL, related_name="callouts")
    reason = models.CharField(max_length=200, blank=True)
    via = models.CharField(max_length=10, choices=Via.choices, default=Via.LINK)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)
    replacement = models.ForeignKey("staff.StaffMember", null=True, blank=True, on_delete=models.SET_NULL, related_name="covers")
    options = models.JSONField(default=list, blank=True, help_text="Staff ids offered to the owner, in order (reply 1/2/3).")
    last_wave_at = models.DateTimeField(null=True, blank=True)
    escalated_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "callouts"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["shift"], condition=Q(status__in=["open", "covering", "escalated"]), name="one_active_callout_per_shift"
            )
        ]

    def __str__(self):
        return f"{self.staff} can't do {self.shift} ({self.status})"

    @property
    def is_active(self) -> bool:
        return self.status in self.ACTIVE


class CalloutRequest(models.Model):
    """One person asked to cover."""

    class Response(models.TextChoices):
        PENDING = "pending", "Waiting"
        YES = "yes", "Yes"
        NO = "no", "No"
        LATE = "late", "Said yes after it was covered"
        BLOCKED = "blocked", "Said yes but it would break a rule"

    callout = models.ForeignKey(Callout, on_delete=models.CASCADE, related_name="requests")
    staff = models.ForeignKey("staff.StaffMember", on_delete=models.CASCADE, related_name="cover_requests")
    sent_at = models.DateTimeField(auto_now_add=True)
    response = models.CharField(max_length=10, choices=Response.choices, default=Response.PENDING)
    responded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "callout_requests"
        ordering = ["sent_at", "id"]
        constraints = [models.UniqueConstraint(fields=["callout", "staff"], name="ask_each_person_once")]
