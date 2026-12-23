"""Django's SQLite backend with PostgreSQL's integer limits, so that both refuse the same values."""

from django.db.backends.base.operations import BaseDatabaseOperations
from django.db.backends.sqlite3 import base


class DatabaseOperations(base.DatabaseOperations):
    def integer_field_range(self, internal_type):
        return BaseDatabaseOperations.integer_field_range(self, internal_type)


class DatabaseWrapper(base.DatabaseWrapper):
    ops_class = DatabaseOperations
