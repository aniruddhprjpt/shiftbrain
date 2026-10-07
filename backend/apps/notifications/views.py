from django.conf import settings
from rest_framework import generics, serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasBusiness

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
