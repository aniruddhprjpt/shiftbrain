from django.urls import path

from .views import NotificationListView, TwilioStatusCallbackView

urlpatterns = [
    path("", NotificationListView.as_view(), name="notifications"),
    path("twilio/status/", TwilioStatusCallbackView.as_view(), name="twilio-status"),
]
