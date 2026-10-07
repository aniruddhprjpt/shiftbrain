from collections import defaultdict
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from celery import shared_task
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from apps.accounts.models import Business
from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.staff.models import StaffMember

from .models import Schedule, Shift
from .notify import send_rota_message, shift_line


@shared_task
def send_rota_update(schedule_id: int, staff_id: int):
    cache.delete(f"rota-update:{schedule_id}:{staff_id}")  # later edits can queue a fresh update
    schedule = Schedule.objects.select_related("business").filter(pk=schedule_id).first()
    staff = StaffMember.objects.filter(pk=staff_id, is_active=True).first()
    if schedule and staff and schedule.status == Schedule.Status.PUBLISHED:
        send_rota_message(schedule, staff)


@shared_task
def send_shift_reminders(now: datetime | None = None) -> int:
    """Runs hourly. At REMINDER_HOUR local time, each business's staff get one text about tomorrow."""
    now = now or timezone.now()
    sent = 0
    for business in Business.objects.filter(shift_reminders=True):
        local = now.astimezone(ZoneInfo(business.timezone))
        if local.hour != settings.REMINDER_HOUR:
            continue
        tomorrow = local.date() + timedelta(days=1)
        by_staff = defaultdict(list)
        for sh in Shift.objects.filter(
            schedule__business=business, schedule__status=Schedule.Status.PUBLISHED, date=tomorrow, staff__is_active=True
        ).select_related("staff"):
            by_staff[sh.staff].append(sh)
        for staff, shifts in by_staff.items():
            when = ", ".join(shift_line(s).split(": ", 1)[1] for s in shifts)
            body = (
                f"Reminder from {business.name}: you're working tomorrow ({tomorrow:%a} {tomorrow.day}) {when}.\n"
                f"Can't make it? {staff.magic_link}"
            )
            if notify(staff, Notification.Type.REMINDER, body, f"reminder:{staff.id}:{tomorrow.isoformat()}"):
                sent += 1
    return sent
