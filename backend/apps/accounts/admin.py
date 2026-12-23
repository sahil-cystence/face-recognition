from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class AccountAdmin(UserAdmin):
    list_display = ("username", "email", "role", "is_active", "is_superuser")
    list_filter = ("role", "is_active")
    fieldsets = (*UserAdmin.fieldsets, ("Application role", {"fields": ("role",)}))
    add_fieldsets = (*UserAdmin.add_fieldsets, ("Application role", {"fields": ("role",)}))
