# Attendance backend

Django REST API that enrolls employees on Dahua access terminals and turns their unlock events into
attendance. It is independent of the Next.js application in the repository root.

| Read this | For |
|---|---|
| [docs/API.md](docs/API.md) | Frontend development: sign-in, conventions, endpoints, flows |
| [docs/DAHUA_INTEGRATION.md](docs/DAHUA_INTEGRATION.md) | SDK installation, device setup, what is and is not verified |
| [docs/DEPLOYMENT_LINUX.md](docs/DEPLOYMENT_LINUX.md) | Production on Linux |

## How it works

```
Next.js ── REST/JWT ──> Django API ───> database <─── run_device_listener <── events ── Dahua device
                            │                              (own process)                     ▲
                            └── Redis ──> Celery worker ── people, faces, cards, PINs ───────┘
```

- **The API never waits for a device.** It stores the desired state and a background job makes the
  device match it. Failures are retried and shown per device. Only `test-connection` talks to a
  device directly.
- **Attendance comes only from successful face, card or PIN events.** Failures, unknown people and
  remote unlocks are stored as device events and nothing more.
- **Two transports** sit behind one interface in `integrations/dahua/`: `netsdk` (native library,
  live events) and `cgi` (HTTP, polled). Each device chooses one.

## Windows development setup

You only need Python 3.12 (64-bit). Development uses SQLite, so there is no database server, Redis or
configuration to set up. In PowerShell, from the `backend` folder:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements\development.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Swagger is at <http://127.0.0.1:8000/api/docs/> and the admin site at <http://127.0.0.1:8000/admin/>.

To receive punches from a device, run the listener in a second terminal:

```powershell
.\.venv\Scripts\Activate.ps1
python manage.py run_device_listener
```

If PowerShell refuses to run `Activate.ps1`, run
`Set-ExecutionPolicy -Scope Process Bypass` first, in the same window.

### What happens on the first start

- `migrate` creates the database, `backend/db.sqlite3`.
- `backend/.env` is created with your own secret keys. Git ignores both files.
- **Keep the two together.** The key in `.env` decrypts the PINs, face photos and device passwords in the
  database. To start over, stop the server and the listener, run `Remove-Item db.sqlite3*`, then `migrate`.

Optional settings go in `.env`. The useful ones for development:

```
ATTENDANCE_TIME_ZONE=Asia/Karachi
DAHUA_NETSDK_LIB_DIR=C:\path\to\the\dahua\dlls
```

Without `ATTENDANCE_TIME_ZONE`, "today" follows UTC.

### Background jobs

Without Redis, jobs run inside the request. Automatic retries and scheduled synchronization do not run;
use `POST /api/v1/devices/{id}/sync/` instead. To get them, run Redis (for example in WSL), set
`REDIS_URL=redis://127.0.0.1:6379/0` in `.env`, remove `CELERY_TASK_ALWAYS_EAGER` if it is there, and
start both of these, each in its own terminal:

```powershell
$env:DJANGO_SETTINGS_MODULE = "config.settings.development"
celery -A config worker --pool=solo -l info     # Celery on Windows supports only this pool
celery -A config beat -l info
```

## Settings

| | Development | Production |
|---|---|---|
| Module | `config.settings.development` | `config.settings.production` |
| Database | SQLite | PostgreSQL |
| Requirements | `requirements/development.txt` | `requirements/production.txt` |
| Used by | `manage.py`, unless `.env` says otherwise | Gunicorn and Celery, and `manage.py` when `.env` contains `DJANGO_SETTINGS_MODULE=config.settings.production` |

Shared settings are in `config/settings/base.py`. SQLite is for one developer's PC only.

## Checks

```powershell
ruff check .
python manage.py check
python manage.py makemigrations --check
python manage.py test
python manage.py spectacular --validate --fail-on-warn --file docs/openapi.yaml
```

Run the tests without `--parallel`: Django does not support it on Windows with a SQLite file.

Production uses PostgreSQL, so also run the tests there before a release or after changing a model. The
database role needs the `CREATEDB` permission:

```powershell
pip install -r requirements\production.txt
$env:DJANGO_SETTINGS_MODULE = "config.settings.production"
$env:POSTGRES_PASSWORD = "your-password"
$env:SECURE_SSL_REDIRECT = "False"; $env:API_DOCS_PUBLIC = "True"; $env:CELERY_TASK_ALWAYS_EAGER = "True"
python manage.py test --parallel 4
```

Close that terminal afterwards, so that the settings do not stay active.

All automated tests use fake devices. They prove nothing about a physical terminal; for that, use the
checklist in [docs/DAHUA_INTEGRATION.md](docs/DAHUA_INTEGRATION.md#hardware-checklist).
`tests/netsdk_abi/` checks the NetSDK binding against Dahua's own C header on Linux.

## Security

- `.env` holds all secrets and is ignored by git. **Back up `FIELD_ENCRYPTION_KEYS` separately from
  the database**: without it, device passwords, PINs and face photos are lost.
- PINs are encrypted rather than hashed, because a device needs the real PIN when it is provisioned.
- Face photos, PINs and device passwords never appear in an API response, a log or the audit trail.
- Keep devices on a private network. Never forward their ports (37777, 80, 443) to the internet.
