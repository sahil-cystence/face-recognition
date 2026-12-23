from drf_spectacular.utils import OpenApiExample, extend_schema, extend_schema_view
from rest_framework import generics
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.audit.services import record

from .models import User
from .serializers import ProfileSerializer


@extend_schema(
    tags=["Authentication"],
    summary="Log in",
    description="Exchange a username and password for a short-lived `access` token and a "
    "longer-lived `refresh` token.",
    examples=[
        OpenApiExample(
            "Login", value={"username": "hr.manager", "password": "secret"}, request_only=True
        )
    ],
)
class LoginView(TokenObtainPairView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except AuthenticationFailed:
            record(request, "auth.login_failed", username=str(request.data["username"])[:150])
            raise
        record(request, "auth.login", serializer.user, actor=serializer.user)
        return Response(serializer.validated_data)


@extend_schema(
    tags=["Authentication"],
    summary="Refresh the access token",
    description="Exchange a valid `refresh` token for a new `access` token.",
)
class RefreshView(TokenRefreshView):
    pass


@extend_schema(tags=["Authentication"])
@extend_schema_view(
    get=extend_schema(summary="Get my profile"),
    patch=extend_schema(
        summary="Update my profile", description="Only name and email can be changed here."
    ),
)
class ProfileView(generics.RetrieveUpdateAPIView):
    queryset = User.objects.none()
    serializer_class = ProfileSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return self.request.user
