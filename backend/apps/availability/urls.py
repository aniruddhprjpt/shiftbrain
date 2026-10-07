from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import AvailabilityOverviewView, OwnerStaffAvailabilityView, TimeOffViewSet

router = SimpleRouter()
router.register("time-off", TimeOffViewSet, basename="time-off")

urlpatterns = [
    path("", AvailabilityOverviewView.as_view(), name="availability-overview"),
    path("staff/<int:staff_id>/", OwnerStaffAvailabilityView.as_view(), name="staff-availability"),
    *router.urls,
]
