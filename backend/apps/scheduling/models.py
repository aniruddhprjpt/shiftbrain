from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from .engine import Slot, bounds


class ShiftTemplate(models.Model):
    """The owner's standard week: "Mondays 07:00–15:00 need 2 baristas". One row per role per time slot."""

    business = models.ForeignKey("accounts.Business", on_delete=models.CASCADE, related_name="shift_templates")
    weekday = models.PositiveSmallIntegerField(validators=[MaxValueValidator(6)], help_text="0 = Monday")
    start_time = models.TimeField()
    end_time = models.TimeField(help_text="At or before start_time = finishes after midnight.")
    role = models.CharField(max_length=30, blank=True, help_text="Blank = anyone.")
    headcount = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1), MaxValueValidator(20)])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "shift_templates"
        ordering = ["weekday", "start_time", "end_time", "role"]

    def __str__(self):
        return f"{self.get_weekday_display()} {self.start_time:%H:%M}–{self.end_time:%H:%M} ×{self.headcount} {self.role or 'anyone'}"

    def get_weekday_display(self):
        return ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][self.weekday]


class Schedule(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"

    class GeneratedBy(models.TextChoices):
        AI = "ai", "AI"
        MANUAL = "manual", "Manual"

    business = models.ForeignKey("accounts.Business", on_delete=models.CASCADE, related_name="schedules")
    week_start_date = models.DateField(help_text="Monday")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    generated_by = models.CharField(max_length=10, choices=GeneratedBy.choices, default=GeneratedBy.MANUAL)
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "schedules"
        constraints = [models.UniqueConstraint(fields=["business", "week_start_date"], name="uniq_schedule_per_week")]

    def __str__(self):
        return f"{self.business} w/c {self.week_start_date} ({self.status})"

    def publish(self):
        self.status = self.Status.PUBLISHED
        self.published_at = timezone.now()
        self.save(update_fields=["status", "published_at", "updated_at"])


class Shift(models.Model):
    """One person (or nobody yet — an unfilled slot) working one stretch of time."""

    schedule = models.ForeignKey(Schedule, on_delete=models.CASCADE, related_name="shifts")
    staff = models.ForeignKey("staff.StaffMember", null=True, blank=True, on_delete=models.SET_NULL, related_name="shifts")
    date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField(help_text="At or before start_time = finishes after midnight.")
    role_required = models.CharField(max_length=30, blank=True)
    is_override = models.BooleanField(default=False, help_text="Set by hand; kept when the rota is regenerated.")
    confidence = models.FloatField(null=True, blank=True, help_text="0–1, how good a match the generator thought this was.")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "shifts"
        ordering = ["date", "start_time", "end_time", "role_required", "id"]
        indexes = [models.Index(fields=["staff", "date"])]

    def __str__(self):
        return f"{self.date} {self.start_time:%H:%M}–{self.end_time:%H:%M} {self.staff or 'UNFILLED'}"

    def as_slot(self) -> Slot:
        return Slot(self.id, *bounds(self.date, self.start_time, self.end_time), self.role_required)

    @property
    def hours(self) -> float:
        return self.as_slot().hours
