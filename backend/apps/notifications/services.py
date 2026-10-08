import logging

from django.db import transaction

from apps.billing.plans import SMS, has
from apps.staff.models import StaffMember

from .models import Notification

logger = logging.getLogger(__name__)

# Characters that silently switch an SMS to UCS-2 encoding (70 chars/segment instead of 160 —
# up to triple the cost). Swap the common ones for plain equivalents.
_SMS_SAFE = str.maketrans({"–": "-", "—": "-", "‘": "'", "’": "'", "“": '"', "”": '"', "…": "...", "·": "-", " ": " "})


def sms_safe(text: str) -> str:
    return text.translate(_SMS_SAFE)


def pick_route(staff: StaffMember, texts_allowed: bool = True) -> tuple[str, str] | None:
    """(channel, address) honouring the person's preference, falling back to whatever we have.
    Without texts on the plan (Starter), it's email or nothing."""
    order = [staff.preferred_channel] + [c for c in (Notification.Channel.SMS, Notification.Channel.EMAIL) if c != staff.preferred_channel]
    if not texts_allowed or staff.sms_opt_out:
        order = [Notification.Channel.EMAIL]
    for channel in order:
        address = staff.email if channel == Notification.Channel.EMAIL else staff.phone
        if address:
            return channel, address
    return None


def notify(staff: StaffMember, type: str, body: str, dedupe_key: str, channel: str | None = None) -> Notification | None:
    """Queue a message to one staff member. Returns None if it's a duplicate or they can't be reached.

    The message is sent after the surrounding transaction commits, by a Celery task.
    """
    texts_allowed = has(staff.business, SMS) and not staff.sms_opt_out
    if channel is not None and channel != Notification.Channel.EMAIL and not texts_allowed:
        channel = None  # plan doesn't include texts — reroute to email
    if channel is None:
        route = pick_route(staff, texts_allowed)
    else:
        address = staff.email if channel == Notification.Channel.EMAIL else staff.phone
        route = (channel, address) if address else None
    if route is None:
        logger.warning("No way to contact staff %s (%s) for %s", staff.id, staff.name, type)
        return None
    return _queue(staff.business_id, staff, *route, type, body, dedupe_key)


def notify_owner(business, type: str, body: str, dedupe_key: str) -> Notification | None:
    """Text the owner if we have their mobile, otherwise email them."""
    owner = business.owner
    if owner is None:
        return None
    texts = owner.phone and has(business, SMS)
    route = (Notification.Channel.SMS, owner.phone) if texts else (Notification.Channel.EMAIL, owner.email)
    return _queue(business.id, None, *route, type, body, dedupe_key)


def _queue(business_id, staff, channel, to, type, body, dedupe_key) -> Notification | None:
    n, created = Notification.objects.get_or_create(
        dedupe_key=dedupe_key,
        defaults={
            "business_id": business_id,
            "staff": staff,
            "channel": channel,
            "type": type,
            "to": to,
            "content": body if channel == Notification.Channel.EMAIL else sms_safe(body),
        },
    )
    if not created:
        return None
    from .tasks import send_notification  # avoid import cycle at module load

    transaction.on_commit(lambda: send_notification.delay(n.id))
    return n
