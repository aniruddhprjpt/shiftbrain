from uuid import uuid4

from django.conf import settings
from django.http import HttpResponse
from rest_framework import generics, serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasBusiness
from apps.phone import normalise_uk_mobile

from .models import Notification
from .senders import STATUS_CALLBACK_PATH, valid_twilio_signature

TWILIO_STATUS = {
    "delivered": Notification.Status.DELIVERED,
    "undelivered": Notification.Status.FAILED,
    "failed": Notification.Status.FAILED,
}


class NotificationSerializer(serializers.ModelSerializer):
    staff_name = serializers.CharField(source="staff.name", default=None, read_only=True)

    class Meta:
        model = Notification
        fields = ["id", "staff_id", "staff_name", "channel", "type", "to", "content", "status", "error", "sent_at", "created_at"]


class NotificationListView(generics.ListAPIView):
    """Owner: the last 50 messages sent on the business's behalf."""

    permission_classes = [HasBusiness]
    serializer_class = NotificationSerializer

    def get_queryset(self):
        return Notification.objects.filter(business_id=self.request.user.business_id).select_related("staff")[:50]


INBOUND_PATH = "/api/notifications/twilio/inbound/"
EMPTY_TWIML = '<?xml version="1.0" encoding="UTF-8"?><Response></Response>'


def _route_inbound(sender: str, body: str, message_id: str) -> str:
    from apps.callout.services import handle_inbound  # the only consumer of incoming texts (for now)

    channel = Notification.Channel.WHATSAPP if sender.startswith("whatsapp:") else Notification.Channel.SMS
    return handle_inbound(sender.removeprefix("whatsapp:"), body, message_id, channel)


class TwilioInboundView(APIView):
    """Texts sent to our Twilio number (Messaging webhook). We reply via our own queue, not TwiML,
    so replies are logged and deduped — Twilio retrying a webhook never sends two answers."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        params = {k: request.POST.get(k, "") for k in request.POST}
        if not valid_twilio_signature(settings.PUBLIC_API_URL + INBOUND_PATH, params, request.headers.get("X-Twilio-Signature", "")):
            return Response(status=status.HTTP_403_FORBIDDEN)
        if params.get("From") and params.get("MessageSid"):
            _route_inbound(params["From"], params.get("Body", ""), params["MessageSid"])
        return HttpResponse(EMPTY_TWIML, content_type="text/xml")


class DevInboundView(APIView):
    """Local testing without Twilio: pretend a text arrived. Only with DEBUG and the console SMS backend."""

    permission_classes = [HasBusiness]

    def post(self, request):
        if not (settings.DEBUG and settings.SMS_BACKEND == "console"):
            return Response(status=status.HTTP_404_NOT_FOUND)
        sender, body = request.data.get("from", ""), request.data.get("body", "")
        try:
            sender = normalise_uk_mobile(sender)
        except ValueError as e:
            return Response({"from": [str(e)]}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"result": _route_inbound(sender, body, f"dev-{uuid4().hex}")})


class TwilioStatusCallbackView(APIView):
    """Twilio tells us when a message is delivered or fails."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        params = {k: request.POST.get(k, "") for k in request.POST}
        url = settings.PUBLIC_API_URL + STATUS_CALLBACK_PATH
        if not valid_twilio_signature(url, params, request.headers.get("X-Twilio-Signature", "")):
            return Response(status=status.HTTP_403_FORBIDDEN)
        new_status = TWILIO_STATUS.get(params.get("MessageStatus", ""))
        if new_status and params.get("MessageSid"):
            fields = {"status": new_status}
            if new_status == Notification.Status.FAILED:
                fields["error"] = f"Twilio {params.get('ErrorCode', '')}: not delivered"
            Notification.objects.filter(provider_id=params["MessageSid"]).update(**fields)
        return Response(status=status.HTTP_204_NO_CONTENT)
