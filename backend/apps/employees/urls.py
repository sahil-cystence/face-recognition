from rest_framework.routers import SimpleRouter

from .views import DepartmentViewSet, EmployeeViewSet, WorkScheduleViewSet

router = SimpleRouter()
router.register("departments", DepartmentViewSet)
router.register("schedules", WorkScheduleViewSet)
router.register("employees", EmployeeViewSet)
urlpatterns = router.urls
