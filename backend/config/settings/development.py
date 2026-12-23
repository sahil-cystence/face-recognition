"""Local development: SQLite, and no PostgreSQL, Redis or .env file to set up. Not for servers."""

import os
import secrets
from pathlib import Path

from cryptography.fernet import Fernet
from dotenv import load_dotenv, set_key

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(ENV_FILE)

# Created once and kept: with another encryption key, stored PINs and photos become unreadable.
for name, generate in {
    "DJANGO_SECRET_KEY": lambda: secrets.token_urlsafe(50),
    "FIELD_ENCRYPTION_KEYS": lambda: Fernet.generate_key().decode(),
}.items():
    if not os.environ.get(name, "").strip():
        os.environ[name] = generate()
        set_key(ENV_FILE, name, os.environ[name], quote_mode="never")

os.environ.setdefault("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
os.environ.setdefault("CORS_ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
os.environ.setdefault("API_DOCS_PUBLIC", "True")

from .base import *
from .base import BASE_DIR, REDIS_URL, env_bool

DEBUG = True

DATABASES = {
    "default": {
        "ENGINE": "config.sqlite",
        "NAME": BASE_DIR / "db.sqlite3",
        # The API and the event listener write at the same time. Taking the write lock when a
        # transaction starts makes them wait for each other instead of failing as "locked".
        "OPTIONS": {
            "transaction_mode": "IMMEDIATE",
            "timeout": 20,
            "init_command": "PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;",  # Much faster.
        },
        # A file, because threads cannot share an in-memory database the way they share a real one.
        "TEST": {"NAME": BASE_DIR / "test_db.sqlite3"},
    }
}

# Without Redis there is no worker, so background jobs run inside the request.
CELERY_TASK_ALWAYS_EAGER = env_bool("CELERY_TASK_ALWAYS_EAGER", not REDIS_URL)
