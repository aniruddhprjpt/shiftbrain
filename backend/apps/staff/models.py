import secrets

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

WTR_MAX_WEEKLY_HOURS = 48  # UK Working Time Regulations average weekly limit


def generate_magic_token() -> str:
    return secrets.token_urlsafe(32)


class StaffMember(models.Model):
    """Someone on the rota. No account, no password — they reach their page via `magic_link`."""

    class Channel(models.TextChoices):
        SMS = "sms", "SMS"
        WHATSAPP = "whatsapp", "WhatsApp"
        EMAIL = "email", "Email"

    business = models.ForeignKey("accounts.Business", on_delete=models.CASCADE, related_name="staff_members")
    name = models.CharField(max_length=100)
    phone = models.CharField(max_length=16, blank=True, help_text="UK mobile, E.164 (+447...).")
    email = models.EmailField(blank=True)
    role_tags = models.JSONField(default=list, blank=True, help_text='e.g. ["barista", "cashier"]')
    hourly_rate = models.DecimalField(
        max_digits=6, decimal_places=2, default=0, validators=[MinValueValidator(0)], help_text="GBP"
    )
    max_hours_week = models.PositiveSmallIntegerField(
        default=WTR_MAX_WEEKLY_HOURS, validators=[MinValueValidator(1), MaxValueValidator(WTR_MAX_WEEKLY_HOURS)]
    )
    seniority_level = models.PositiveSmallIntegerField(
        default=1, validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    magic_token = models.CharField(max_length=64, unique=True, default=generate_magic_token, editable=False)
    preferred_channel = models.CharField(max_length=10, choices=Channel.choices, default=Channel.SMS)
    is_active = models.BooleanField(default=True)
    sms_opt_out = models.BooleanField(default=False, help_text="Texted STOP: no texts or WhatsApp until they text START.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "staff_members"
        ordering = ["name"]
        constraints = [
            # Inbound SMS replies are matched to staff by phone, so it must be unambiguous per business.
            models.UniqueConstraint(
                fields=["business", "phone"], condition=~Q(phone=""), name="uniq_staff_phone_per_business"
            ),
        ]

    def __str__(self):
        return self.name

    @property
    def magic_link(self) -> str:
        return f"{settings.FRONTEND_URL}/s/{self.magic_token}"

    def regenerate_magic_token(self):
        """Old link stops working immediately — use when a link was shared with the wrong person."""
        self.magic_token = generate_magic_token()
        self.save(update_fields=["magic_token", "updated_at"])

    def deactivate(self):
        """Soft delete: keeps shift history intact; inactive staff can't use their link."""
        self.is_active = False
        self.save(update_fields=["is_active", "updated_at"])
