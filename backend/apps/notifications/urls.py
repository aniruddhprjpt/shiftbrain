from django.urls import path

from .views import DevInboundView, NotificationListView, TwilioInboundView, TwilioStatusCallbackView

urlpatterns = [
    path("", NotificationListView.as_view(), name="notifications"),
    path("twilio/status/", TwilioStatusCallbackView.as_view(), name="twilio-status"),
    path("twilio/inbound/", TwilioInboundView.as_view(), name="twilio-inbound"),
    path("dev/inbound/", DevInboundView.as_view(), name="dev-inbound"),
]
