from rest_framework.routers import SimpleRouter

from .views import ScheduleViewSet, ShiftTemplateViewSet, ShiftViewSet

router = SimpleRouter()
router.register("templates", ShiftTemplateViewSet, basename="shift-template")
router.register("schedules", ScheduleViewSet, basename="schedule")
router.register("shifts", ShiftViewSet, basename="shift")

urlpatterns = router.urls
