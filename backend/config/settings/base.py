"""Settings shared by development.py and production.py. Never used on its own."""

import os
from datetime import timedelta
from pathlib import Path

from celery.schedules import crontab
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")


def env_bool(name, default=False):
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def env_list(name, default=""):
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


def env_required(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise ImproperlyConfigured(f"Environment variable {name} is required (see .env.example).")
    return value


DEBUG = False
SECRET_KEY = env_required("DJANGO_SECRET_KEY")
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS")

# Comma-separated Fernet keys. The first encrypts; all of them can decrypt (rotation).
FIELD_ENCRYPTION_KEYS = env_required("FIELD_ENCRYPTION_KEYS").split(",")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "django_filters",
    "drf_spectacular",
    "apps.accounts",
    "apps.audit",
    "apps.employees",
    "apps.devices",
    "apps.enrollment",
    "apps.attendance",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_USER_MODEL = "accounts.User"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]

REDIS_URL = os.environ.get("REDIS_URL", "").strip()
if REDIS_URL:
    # Login throttling is only accurate when all web workers share one cache.
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": REDIS_URL,
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": f"django.contrib.auth.password_validation.{name}"}
    for name in (
        "UserAttributeSimilarityValidator",
        "MinimumLengthValidator",
        "CommonPasswordValidator",
        "NumericPasswordValidator",
    )
]

LANGUAGE_CODE = "en-us"
USE_I18N = False
USE_TZ = True
TIME_ZONE = "UTC"  # Storage and API output. Local time is a per-device setting.

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# --- Attendance -------------------------------------------------------------
# Decides what "today" means, and is the default time zone of newly registered devices.
ATTENDANCE_TIME_ZONE = os.environ.get("ATTENDANCE_TIME_ZONE", "UTC")
# A second punch by the same person on the same device within this window is not a new punch.
ATTENDANCE_DUPLICATE_WINDOW_SECONDS = int(
    os.environ.get("ATTENDANCE_DUPLICATE_WINDOW_SECONDS", "60")
)
FACE_UPLOAD_MAX_BYTES = 5 * 1024 * 1024

# --- API --------------------------------------------------------------------
API_DOCS_PUBLIC = env_bool("API_DOCS_PUBLIC")

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework_simplejwt.authentication.JWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["apps.common.permissions.RolePermission"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PAGINATION_CLASS": "apps.common.api.Pagination",
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "apps.common.api.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "apps.common.api.exception_handler",
    "DEFAULT_THROTTLE_RATES": {"login": os.environ.get("LOGIN_THROTTLE_RATE", "10/min")},
    "NUM_PROXIES": int(os.environ.get("NUM_PROXIES", "0")),
    "TEST_REQUEST_DEFAULT_FORMAT": "json",
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=int(os.environ.get("JWT_ACCESS_MINUTES", "15"))),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=int(os.environ.get("JWT_REFRESH_DAYS", "7"))),
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Dahua Attendance Management API",
    "VERSION": "1.0.0",
    "DESCRIPTION": (
        "Employee, device, enrollment and attendance API for the Next.js frontend.\n\n"
        "**Authentication:** `POST /api/v1/auth/login/`, then send "
        "`Authorization: Bearer <access>`.\n\n"
        "**Timestamps** are ISO 8601 in UTC. `attendance_date` is the local working day.\n\n"
        "**Lists** are paginated: `count`, `next`, `previous`, `results` "
        "(`page`, `page_size` up to 200).\n\n"
        "**Errors** always have the shape `{code, message, errors}`; `errors` maps field names "
        "to messages and is only filled for validation errors.\n\n"
        "**Device work is asynchronous:** requests that must reach a device return immediately "
        "and expose a `status` to poll."
    ),
    "SERVE_INCLUDE_SCHEMA": False,
    "SCHEMA_PATH_PREFIX": r"/api/v1",
    "COMPONENT_SPLIT_REQUEST": True,
    "POSTPROCESSING_HOOKS": [
        "drf_spectacular.hooks.postprocess_schema_enums",
        "apps.common.api.document_error_responses",
    ],
    "SERVE_PERMISSIONS": [
        "rest_framework.permissions.AllowAny"
        if API_DOCS_PUBLIC
        else "rest_framework.permissions.IsAdminUser"
    ],
    # A browser cannot send a bearer token, so protected docs use the Django admin login.
    "SERVE_AUTHENTICATION": ["rest_framework.authentication.SessionAuthentication"],
    "ENUM_NAME_OVERRIDES": {
        "AuthMethodEnum": "apps.attendance.models.AuthMethod",
        "DeviceSyncStateEnum": "apps.devices.models.SyncState.Status",
        "SyncStatusEnum": "apps.devices.models.DeviceSyncLog.Status",
        "ConnectionStatusEnum": "apps.devices.models.AttendanceDevice.Status",
        "EventProcessingStatusEnum": "apps.attendance.models.DeviceEvent.Processing",
        "DirectionEnum": "apps.attendance.models.Direction",
    },
}

# --- CORS: only the configured frontend origins ------------------------------
CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS")

# --- Background jobs ----------------------------------------------------------
CELERY_BROKER_URL = REDIS_URL or "redis://127.0.0.1:6379/0"
CELERY_TASK_IGNORE_RESULT = True  # Outcomes live in DeviceSyncLog / CredentialEnrollment.
CELERY_TASK_ALWAYS_EAGER = env_bool("CELERY_TASK_ALWAYS_EAGER")
CELERY_TASK_TIME_LIMIT = 30 * 60
CELERY_TIMEZONE = "UTC"
# Fail fast when Redis is down instead of blocking the HTTP request.
CELERY_BROKER_TRANSPORT_OPTIONS = {"socket_connect_timeout": 2, "socket_timeout": 5}
CELERY_TASK_PUBLISH_RETRY = False
CELERY_BEAT_SCHEDULE = {
    "check-device-health": {
        "task": "apps.devices.tasks.check_device_health",
        "schedule": 60.0,
    },
    "sync-attendance-history": {
        "task": "apps.attendance.tasks.sync_all_devices",
        "schedule": crontab(minute="*/15"),
    },
    "delete-expired-face-captures": {
        "task": "apps.enrollment.tasks.delete_expired_captures",
        "schedule": 600.0,
    },
    "retry-pending-enrollments": {
        "task": "apps.enrollment.tasks.retry_pending",
        "schedule": 120.0,
    },
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "root": {"handlers": ["console"], "level": os.environ.get("LOG_LEVEL", "INFO")},
}
