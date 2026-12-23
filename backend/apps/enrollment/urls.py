from django.urls import path

from .views import (
    CardDetailView,
    CardListView,
    EnrollmentListView,
    FaceEnrollView,
    FaceView,
    PinView,
)

urlpatterns = [
    path("employees/<int:employee_id>/enrollments/", EnrollmentListView.as_view()),
    path("employees/<int:employee_id>/face/", FaceView.as_view()),
    path("employees/<int:employee_id>/face/enroll/", FaceEnrollView.as_view()),
    path("employees/<int:employee_id>/cards/", CardListView.as_view()),
    path("employees/<int:employee_id>/cards/<int:card_id>/", CardDetailView.as_view()),
    path("employees/<int:employee_id>/pin/", PinView.as_view()),
]
