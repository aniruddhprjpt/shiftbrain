from celery import shared_task
from django.utils import timezone

from .models import Notification
from .senders import PermanentError, TransientError, deliver

MAX_RETRIES = 4


@shared_task(bind=True, max_retries=MAX_RETRIES)
def send_notification(self, notification_id: int):
    # Claim it atomically: a redelivered or duplicated task finds nothing to do, so nobody gets two texts.
    claimed = Notification.objects.filter(pk=notification_id, status=Notification.Status.QUEUED).update(
        status=Notification.Status.SENDING
    )
    if not claimed:
        return
    n = Notification.objects.select_related("staff").get(pk=notification_id)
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
    # WhatsApp often refuses business-initiated free text; don't leave the person uninformed.
    if n.channel == Notification.Channel.WHATSAPP and n.staff and n.staff.phone:
        from .services import notify

        notify(n.staff, n.type, n.content, f"{n.dedupe_key}:sms-fallback", channel=Notification.Channel.SMS)
