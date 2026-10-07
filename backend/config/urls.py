from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path

from apps.staff.views import StaffPortalView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", lambda request: JsonResponse({"status": "ok"})),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/staff/", include("apps.staff.urls")),
    path("api/portal/<str:token>/", StaffPortalView.as_view(), name="staff-portal"),
]
