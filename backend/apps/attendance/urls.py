from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import (
    AttendanceRecordViewSet,
    DailySummaryView,
    DeviceEventViewSet,
    EmployeeAttendanceView,
    HistorySyncView,
    IngestView,
    MonthlySummaryView,
)

router = SimpleRouter()
router.register("attendance/records", AttendanceRecordViewSet, basename="attendance-record")
router.register("device-events", DeviceEventViewSet, basename="device-event")

urlpatterns = [
    path("employees/<int:employee_id>/attendance/", EmployeeAttendanceView.as_view()),
    path("attendance/summary/daily/", DailySummaryView.as_view()),
    path("attendance/summary/monthly/", MonthlySummaryView.as_view()),
    path("attendance/sync/", HistorySyncView.as_view()),
    path("device-events/ingest/", IngestView.as_view()),
    *router.urls,
]
