import logging

from celery import shared_task
from django.conf import settings
from django.utils import timezone

from .models import Notification
from .senders import PermanentError, TransientError, deliver

logger = logging.getLogger(__name__)

MAX_RETRIES = 4
TEXT_CHANNELS = (Notification.Channel.SMS, Notification.Channel.WHATSAPP)
TWILIO_UNSUBSCRIBED = "21610"  # "Attempt to send to unsubscribed recipient" — they texted STOP


def _over_daily_text_cap(n: Notification) -> bool:
    start_of_day = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
    sent_today = Notification.objects.filter(
        business_id=n.business_id,
        channel__in=TEXT_CHANNELS,
        created_at__gte=start_of_day,
        status__in=[Notification.Status.SENT, Notification.Status.DELIVERED, Notification.Status.SENDING],
    ).exclude(pk=n.pk)
    return sent_today.count() >= settings.MAX_TEXTS_PER_BUSINESS_PER_DAY


@shared_task(bind=True, max_retries=MAX_RETRIES)
def send_notification(self, notification_id: int):
    # Claim it atomically: a redelivered or duplicated task finds nothing to do, so nobody gets two texts.
    claimed = Notification.objects.filter(pk=notification_id, status=Notification.Status.QUEUED).update(
        status=Notification.Status.SENDING
    )
    if not claimed:
        return
    n = Notification.objects.select_related("staff").get(pk=notification_id)
    if n.channel in TEXT_CHANNELS and _over_daily_text_cap(n):
        logger.error("Business %s hit the daily text cap; notification %s not sent", n.business_id, n.id)
        n.status, n.error = Notification.Status.FAILED, "Daily text limit reached — contact support if this is expected."
        n.save(update_fields=["status", "error"])
        return
    n.attempts += 1
    try:
        provider_id = deliver(n)
    except TransientError as e:
        n.error = str(e)[:300]
        if self.request.retries < MAX_RETRIES:
            n.status = Notification.Status.QUEUED
            n.save(update_fields=["status", "error", "attempts"])
            raise self.retry(countdown=30 * 2**self.request.retries)
        _fail(n, n.error)
    except PermanentError as e:
        _fail(n, str(e))
    else:
        n.status, n.provider_id, n.sent_at, n.error = Notification.Status.SENT, provider_id, timezone.now(), ""
        n.save(update_fields=["status", "provider_id", "sent_at", "error", "attempts"])


def _fail(n: Notification, error: str):
    n.status, n.error = Notification.Status.FAILED, error[:300]
    n.save(update_fields=["status", "error", "attempts"])
    if n.staff and TWILIO_UNSUBSCRIBED in error:
        n.staff.sms_opt_out = True  # respect it from now on, even if we missed their STOP text
        n.staff.save(update_fields=["sms_opt_out"])
        return
    # WhatsApp often refuses business-initiated free text; don't leave the person uninformed.
    if n.channel == Notification.Channel.WHATSAPP and n.staff and n.staff.phone:
        from .services import notify

        notify(n.staff, n.type, n.content, f"{n.dedupe_key}:sms-fallback", channel=Notification.Channel.SMS)
