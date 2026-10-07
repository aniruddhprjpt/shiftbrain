"""Actually getting a message out: Twilio (SMS/WhatsApp), Django email, or the console in dev."""

import hmac
import json
import logging
from base64 import b64encode
from hashlib import sha1
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.mail import send_mail

from .models import Notification

logger = logging.getLogger(__name__)

TWILIO_API = "https://api.twilio.com/2010-04-01"
STATUS_CALLBACK_PATH = "/api/notifications/twilio/status/"

EMAIL_SUBJECTS = {
    Notification.Type.SCHEDULE_PUBLISHED: "Your shifts for next week",
    Notification.Type.SCHEDULE_UPDATED: "Your shifts have changed",
    Notification.Type.REMINDER: "Shift reminder for tomorrow",
    Notification.Type.COVER_REQUEST: "Can you cover a shift?",
    Notification.Type.COVER_UPDATE: "Shift cover update",
    Notification.Type.OWNER_ALERT: "ShiftBrain: sick cover",
}


class TransientError(Exception):
    """Worth retrying: network trouble, rate limits, Twilio 5xx."""


class PermanentError(Exception):
    """Retrying won't help: bad number, opted out, WhatsApp template required, etc."""


def deliver(n: Notification) -> str:
    """Send one notification. Returns the provider's message id. Raises Transient/PermanentError."""
    if n.channel == Notification.Channel.EMAIL:
        try:
            send_mail(EMAIL_SUBJECTS.get(n.type, "ShiftBrain"), n.content, settings.DEFAULT_FROM_EMAIL, [n.to])
        except OSError as e:  # SMTP/network failures
            raise TransientError(str(e))
        return ""
    if settings.SMS_BACKEND == "console":
        logger.info("[%s → %s]\n%s", n.channel.upper(), n.to, n.content)
        return f"console-{n.id}"
    return _twilio_send(n)


def _twilio_send(n: Notification) -> str:
    data = {"To": n.to, "Body": n.content}
    if n.channel == Notification.Channel.WHATSAPP:
        # Note: outside a 24h customer-initiated window WhatsApp only accepts pre-approved templates;
        # such failures come back as permanent and the task falls back to SMS.
        if not settings.TWILIO_WHATSAPP_FROM:
            raise PermanentError("WhatsApp isn't set up (TWILIO_WHATSAPP_FROM).")
        data.update(To=f"whatsapp:{n.to}", From=f"whatsapp:{settings.TWILIO_WHATSAPP_FROM}")
    elif settings.TWILIO_MESSAGING_SERVICE_SID:
        data["MessagingServiceSid"] = settings.TWILIO_MESSAGING_SERVICE_SID
    else:
        data["From"] = settings.TWILIO_FROM_NUMBER
    if settings.PUBLIC_API_URL:
        data["StatusCallback"] = settings.PUBLIC_API_URL + STATUS_CALLBACK_PATH

    status, body = twilio_request(f"Accounts/{settings.TWILIO_ACCOUNT_SID}/Messages.json", data)
    if status in (200, 201) and body.get("sid"):
        return body["sid"]
    message = f"Twilio {status} {body.get('code', '')}: {body.get('message', 'unknown error')}"
    if status == 429 or status >= 500:
        raise TransientError(message)
    raise PermanentError(message)


def twilio_request(path: str, data: dict) -> tuple[int, dict]:
    auth = b64encode(f"{settings.TWILIO_ACCOUNT_SID}:{settings.TWILIO_AUTH_TOKEN}".encode()).decode()
    req = Request(f"{TWILIO_API}/{path}", data=urlencode(data).encode(), method="POST")
    req.add_header("Authorization", f"Basic {auth}")
    try:
        with urlopen(req, timeout=15) as res:
            return res.status, json.load(res)
    except HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except ValueError:
            return e.code, {}
    except (URLError, TimeoutError) as e:
        raise TransientError(f"Couldn't reach Twilio: {e}")


def valid_twilio_signature(url: str, params: dict, signature: str) -> bool:
    """https://www.twilio.com/docs/usage/security#validating-requests"""
    payload = url + "".join(k + params[k] for k in sorted(params))
    expected = b64encode(hmac.new(settings.TWILIO_AUTH_TOKEN.encode(), payload.encode(), sha1).digest()).decode()
    return bool(settings.TWILIO_AUTH_TOKEN) and hmac.compare_digest(expected, signature or "")
