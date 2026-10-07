from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path

from apps.availability.views import PortalAvailabilityView, PortalTimeOffDetailView, PortalTimeOffView
from apps.scheduling.views import PortalShiftsView
from apps.staff.views import StaffPortalView

# Magic-link endpoints for staff (no login; the token is the credential).
portal_urls = [
    path("", StaffPortalView.as_view(), name="staff-portal"),
    path("availability/", PortalAvailabilityView.as_view(), name="portal-availability"),
    path("time-off/", PortalTimeOffView.as_view(), name="portal-time-off"),
    path("time-off/<int:pk>/", PortalTimeOffDetailView.as_view(), name="portal-time-off-detail"),
    path("shifts/", PortalShiftsView.as_view(), name="portal-shifts"),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", lambda request: JsonResponse({"status": "ok"})),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/staff/", include("apps.staff.urls")),
    path("api/availability/", include("apps.availability.urls")),
    path("api/scheduling/", include("apps.scheduling.urls")),
    path("api/notifications/", include("apps.notifications.urls")),
    path("api/predict/", include("apps.prediction.urls")),
    path("api/portal/<str:token>/", include(portal_urls)),
]
