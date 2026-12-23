# Production on Linux

For Ubuntu 24.04 or similar, x86-64, Python 3.12. The installation, the application under Gunicorn and
the management commands were tried on Linux; the systemd and nginx files below were not.

## 1. Install

```bash
sudo apt install python3.12-venv postgresql redis-server nginx
sudo useradd --system --home /opt/attendance --shell /usr/sbin/nologin attendance
sudo git clone <repository> /opt/attendance
sudo chown -R attendance: /opt/attendance
cd /opt/attendance/backend
sudo -u attendance python3.12 -m venv .venv
sudo -u attendance .venv/bin/pip install -r requirements/production.txt

sudo -u postgres createuser --pwprompt attendance
sudo -u postgres createdb --owner attendance attendance
```

## 2. Configure

```bash
sudo -u attendance install -m 600 .env.example .env
sudo -u attendance nano .env
```

Set at least the following. **Do not leave out `DJANGO_SETTINGS_MODULE`**: without it, `manage.py` uses the
development settings and a SQLite file instead of PostgreSQL.

```
DJANGO_SETTINGS_MODULE=config.settings.production
DJANGO_SECRET_KEY=<generated>
FIELD_ENCRYPTION_KEYS=<generated; back it up apart from the database>
DJANGO_ALLOWED_HOSTS=attendance-api.example.com
CORS_ALLOWED_ORIGINS=https://attendance.example.com
CSRF_TRUSTED_ORIGINS=https://attendance-api.example.com
POSTGRES_PASSWORD=<password>
REDIS_URL=redis://127.0.0.1:6379/0
ATTENDANCE_TIME_ZONE=Asia/Karachi
BEHIND_TLS_PROXY=True
NUM_PROXIES=1
DAHUA_NETSDK_LIB_DIR=/opt/dahua/netsdk
```

HTTPS is enforced (redirect and HSTS) unless the `SECURE_*` settings say otherwise. For NetSDK, install
the Linux library first: [DAHUA_INTEGRATION.md](DAHUA_INTEGRATION.md#linux). Leave
`DAHUA_NETSDK_LIB_DIR` empty if you only use CGI.

```bash
sudo -u attendance .venv/bin/python manage.py check --deploy
sudo -u attendance .venv/bin/python manage.py migrate
sudo -u attendance .venv/bin/python manage.py collectstatic --noinput
sudo -u attendance .venv/bin/python manage.py createsuperuser
```

## 3. Services

Four processes. **Run exactly one `beat` and one `listener`**, however many web servers there are.

| Service | Command |
|---|---|
| `attendance-web` | `.venv/bin/gunicorn config.wsgi --bind 127.0.0.1:8000 --workers 3 --timeout 60` |
| `attendance-worker` | `.venv/bin/celery -A config worker -l info --concurrency 4` |
| `attendance-beat` | `.venv/bin/celery -A config beat -l info -s /var/lib/attendance/celerybeat-schedule` |
| `attendance-listener` | `.venv/bin/python manage.py run_device_listener` |

Create one file per service, for example `/etc/systemd/system/attendance-web.service`, changing the
description and `ExecStart`:

```ini
[Unit]
Description=Attendance web
After=network-online.target postgresql.service redis-server.service
Wants=network-online.target

[Service]
User=attendance
WorkingDirectory=/opt/attendance/backend
Environment=LD_LIBRARY_PATH=/opt/dahua/netsdk
ExecStart=/opt/attendance/backend/.venv/bin/gunicorn config.wsgi --bind 127.0.0.1:8000 --workers 3 --timeout 60
Restart=always
RestartSec=5
StateDirectory=attendance
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=full

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now attendance-web attendance-worker attendance-beat attendance-listener
```

## 4. nginx

```nginx
server {
    listen 443 ssl;
    server_name attendance-api.example.com;
    ssl_certificate     /etc/letsencrypt/live/attendance-api.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/attendance-api.example.com/privkey.pem;

    client_max_body_size 6m;      # Face photos: up to 5 MB.

    location /static/ { alias /opt/attendance/backend/staticfiles/; }
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_read_timeout 60s;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
server {
    listen 80;
    server_name attendance-api.example.com;
    return 301 https://$host$request_uri;
}
```

Consider limiting `/admin/` to your office network. Swagger is visible only to signed-in Django admins
unless `API_DOCS_PUBLIC=True`.

## 5. Operate

- **Update:** `git pull`, `pip install -r requirements/production.txt`, `migrate`, `collectstatic`, then
  `sudo systemctl restart 'attendance-*'`.
- **Watch:** `journalctl -u attendance-listener -f`. In the API, `GET /devices/{id}/status/` shows the
  listener's last heartbeat, and `GET /sync-logs/?status=failed` failed synchronizations.
- **Back up** the database and `.env` separately. Together they reveal PINs and faces; without the key in
  `.env`, the encrypted fields are lost.
- **Rotate the encryption key** by putting the new one first in `FIELD_ENCRYPTION_KEYS` and keeping the
  old one. Existing values are re-encrypted only when they are saved again, so keep the old key.
