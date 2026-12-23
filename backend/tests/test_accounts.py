from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APIClient, APITestCase

from apps.accounts.models import Role, User
from apps.audit.models import AuditLog

from .support import APITest

LOGIN, REFRESH, ME = "/api/v1/auth/login/", "/api/v1/auth/refresh/", "/api/v1/auth/me/"


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])  # Fast.
class LoginTests(APITestCase):
    def setUp(self):
        cache.clear()  # Throttle counters live in the cache.
        self.user = User.objects.create_user("sara", password="a-Long-pass-1", role=Role.HR)

    def test_login_refresh_and_profile(self):
        tokens = self.client.post(LOGIN, {"username": "sara", "password": "a-Long-pass-1"}).data
        access = self.client.post(REFRESH, {"refresh": tokens["refresh"]}).data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        profile = self.client.get(ME).data
        self.assertEqual((profile["username"], profile["role"]), ("sara", "hr"))
        self.assertTrue(AuditLog.objects.filter(action="auth.login", actor=self.user).exists())

    def test_profile_cannot_raise_own_role(self):
        self.client.force_authenticate(self.user)
        self.client.patch(ME, {"role": "admin", "is_superuser": True, "first_name": "Sara"})
        self.user.refresh_from_db()
        self.assertEqual((self.user.role, self.user.first_name), ("hr", "Sara"))
        self.assertFalse(self.user.is_superuser)

    def test_bad_password_is_audited_without_the_password(self):
        response = self.client.post(LOGIN, {"username": "sara", "password": "wrong-guess"})
        self.assertEqual(response.status_code, 401)
        self.assertEqual(set(response.data), {"code", "message", "errors"})
        entry = AuditLog.objects.get(action="auth.login_failed")
        self.assertEqual(entry.detail, {"username": "sara"})

    def test_login_is_throttled(self):
        body = {"username": "sara", "password": "wrong-guess"}
        codes = [self.client.post(LOGIN, body).status_code for _ in range(11)]
        self.assertEqual(codes, [401] * 10 + [429])

    def test_malformed_login_is_a_validation_error(self):
        for body in ({}, [], {"username": "sara"}):
            self.assertEqual(self.client.post(LOGIN, body).status_code, 400)


class RoleTests(APITest):
    def test_anonymous_requests_are_rejected(self):
        for path in ("employees", "devices", "attendance/records", "device-events", "audit-logs"):
            self.assertEqual(APIClient().get(f"/api/v1/{path}/").status_code, 401, path)

    def test_role_matrix(self):
        employee = {"employee_code": "N1", "full_name": "New"}
        device = {"name": "D", "host": "192.0.2.1", "username": "a", "password": "p"}
        requests = {
            "read": ("get", "/api/v1/employees/", None),
            "employee": ("post", "/api/v1/employees/", employee),
            "device": ("post", "/api/v1/devices/", device),
            "ingest": ("post", "/api/v1/device-events/ingest/", {}),
            "audit": ("get", "/api/v1/audit-logs/", None),
        }
        allowed = {
            Role.ADMIN: {"read", "employee", "device", "ingest", "audit"},
            Role.HR: {"read", "employee"},
            Role.VIEWER: {"read"},
            Role.INTEGRATION: {"ingest"},
        }
        for role, expected in allowed.items():
            client = self.client_as(role)
            actual = {
                name
                for name, (method, path, body) in requests.items()
                if getattr(client, method)(path, body).status_code != 403
            }
            self.assertEqual(actual, expected, role)
