from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models


class Role(models.TextChoices):
    ADMIN = "admin", "Administrator"
    HR = "hr", "HR"
    VIEWER = "viewer", "Viewer"
    # Machine account of an on-site bridge; it may only push device events.
    INTEGRATION = "integration", "Integration"


class AccountManager(UserManager):
    def create_superuser(self, username, email=None, password=None, **extra):
        extra.setdefault("role", Role.ADMIN)
        return super().create_superuser(username, email, password, **extra)


class User(AbstractUser):
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.VIEWER)

    objects = AccountManager()
