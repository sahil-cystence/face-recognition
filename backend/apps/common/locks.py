import threading
from contextlib import contextmanager

from django.db import connection

_held, _guard = set(), threading.Lock()


@contextmanager
def try_lock(name):
    """Yields True to one holder of `name` at a time, and False to everyone else."""
    lock = _advisory_lock if connection.vendor == "postgresql" else _process_lock
    with lock(name) as acquired:
        yield acquired


@contextmanager
def _advisory_lock(name):
    """Shared by all processes and servers that use the database."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_try_advisory_lock(hashtextextended(%s, 0))", [name])
        acquired = cursor.fetchone()[0]
    try:
        yield acquired
    finally:
        if acquired:
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_unlock(hashtextextended(%s, 0))", [name])


@contextmanager
def _process_lock(name):
    # shortcut: covers one process, enough for SQLite development; use PostgreSQL for more.
    with _guard:
        acquired = name not in _held
        _held.add(name)
    try:
        yield acquired
    finally:
        if acquired:
            with _guard:
                _held.discard(name)
