from rest_framework.routers import SimpleRouter

from .views import CalloutViewSet

router = SimpleRouter()
router.register("", CalloutViewSet, basename="callout")

urlpatterns = router.urls
