"""Encryption at rest for device passwords, PINs and face images."""

from functools import lru_cache

from cryptography.fernet import Fernet, MultiFernet
from django.conf import settings


@lru_cache(maxsize=1)
def _cipher():
    return MultiFernet([Fernet(key.strip()) for key in settings.FIELD_ENCRYPTION_KEYS])


def encrypt(value):
    """Encrypt str or bytes; returns ASCII-safe bytes."""
    return _cipher().encrypt(value.encode() if isinstance(value, str) else value)


def decrypt(token):
    """Return the original bytes. Accepts str, bytes or the memoryview PostgreSQL returns."""
    return _cipher().decrypt(token.encode() if isinstance(token, str) else bytes(token))
