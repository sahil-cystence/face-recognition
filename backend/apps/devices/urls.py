from rest_framework.routers import SimpleRouter

from .views import DeviceViewSet, SyncLogViewSet

router = SimpleRouter()
router.register("devices", DeviceViewSet)
router.register("sync-logs", SyncLogViewSet)
urlpatterns = router.urls
