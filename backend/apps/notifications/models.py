from django.db import models


class Notification(models.Model):
    """Every message we send, one row per recipient. Also the guard against sending anything twice."""

    class Channel(models.TextChoices):
        SMS = "sms", "SMS"
        WHATSAPP = "whatsapp", "WhatsApp"
        EMAIL = "email", "Email"

    class Type(models.TextChoices):
        SCHEDULE_PUBLISHED = "schedule_published", "Rota published"
        SCHEDULE_UPDATED = "schedule_updated", "Rota changed"
        REMINDER = "reminder", "Shift reminder"
        COVER_REQUEST = "cover_request", "Cover request"
        COVER_UPDATE = "cover_update", "Cover update"
        OWNER_ALERT = "owner_alert", "Owner alert"
        REPLY = "reply", "Reply to a text"

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        SENDING = "sending", "Sending"
        SENT = "sent", "Sent"
        DELIVERED = "delivered", "Delivered"
        FAILED = "failed", "Failed"

    business = models.ForeignKey("accounts.Business", on_delete=models.CASCADE, related_name="notifications")
    staff = models.ForeignKey("staff.StaffMember", null=True, blank=True, on_delete=models.SET_NULL, related_name="notifications")
    channel = models.CharField(max_length=10, choices=Channel.choices)
    type = models.CharField(max_length=30, choices=Type.choices)
    to = models.CharField(max_length=254, help_text="Phone (E.164) or email at the time of sending.")
    content = models.TextField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.QUEUED)
    provider_id = models.CharField(max_length=64, blank=True, db_index=True, help_text="Twilio message SID.")
    error = models.CharField(max_length=300, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    # Same key → never sent again. Built by callers from what the message is about.
    dedupe_key = models.CharField(max_length=200, unique=True, null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "notifications"
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["business", "-created_at"])]

    def __str__(self):
        return f"{self.get_type_display()} → {self.to} ({self.status})"
