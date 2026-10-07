from rest_framework.routers import SimpleRouter

from .views import StaffMemberViewSet

router = SimpleRouter()
router.register("", StaffMemberViewSet, basename="staff")

urlpatterns = router.urls
