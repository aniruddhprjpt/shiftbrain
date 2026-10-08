from django.conf import settings
from django.contrib import admin
from django.urls import include, path

from config.views import cron_tick, health

from apps.availability.views import PortalAvailabilityView, PortalTimeOffDetailView, PortalTimeOffView
from apps.callout.views import PortalCalloutView, PortalCoverAnswerView, PortalCoverRequestsView
from apps.scheduling.views import PortalShiftsView
from apps.staff.views import StaffPortalView

# Magic-link endpoints for staff (no login; the token is the credential).
portal_urls = [
    path("", StaffPortalView.as_view(), name="staff-portal"),
    path("availability/", PortalAvailabilityView.as_view(), name="portal-availability"),
    path("time-off/", PortalTimeOffView.as_view(), name="portal-time-off"),
    path("time-off/<int:pk>/", PortalTimeOffDetailView.as_view(), name="portal-time-off-detail"),
    path("shifts/", PortalShiftsView.as_view(), name="portal-shifts"),
    path("callouts/", PortalCalloutView.as_view(), name="portal-callouts"),
    path("cover-requests/", PortalCoverRequestsView.as_view(), name="portal-cover-requests"),
    path("cover-requests/<int:pk>/", PortalCoverAnswerView.as_view(), name="portal-cover-answer"),
]

handler404 = "config.views.not_found"
handler500 = "config.views.server_error"

urlpatterns = [
    path(settings.ADMIN_URL, admin.site.urls),
    path("api/health/", health),
    path("api/cron/tick/", cron_tick),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/staff/", include("apps.staff.urls")),
    path("api/availability/", include("apps.availability.urls")),
    path("api/scheduling/", include("apps.scheduling.urls")),
    path("api/notifications/", include("apps.notifications.urls")),
    path("api/predict/", include("apps.prediction.urls")),
    path("api/callouts/", include("apps.callout.urls")),
    path("api/billing/", include("apps.billing.urls")),
    path("api/portal/<str:token>/", include(portal_urls)),
]
