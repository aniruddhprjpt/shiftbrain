from django.urls import path

from .views import DemandStatusView, DemandUploadView, DemandWeekView

urlpatterns = [
    path("", DemandStatusView.as_view(), name="demand-status"),
    path("upload/", DemandUploadView.as_view(), name="demand-upload"),
    path("week/", DemandWeekView.as_view(), name="demand-week"),
]
