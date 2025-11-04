# accounts/permissions.py
from rest_framework.permissions import BasePermission

class IsDoctorOrAdmin(BasePermission):
    def has_permission(self, request, view):
        u = request.user
        if not u or not u.is_authenticated:
            return False
        # superuser면 통과
        if getattr(u, "is_superuser", False):
            return True
        prof = getattr(u, "profile", None)
        return bool(prof and prof.role in ("doctor", "admin"))

class IsAdmin(BasePermission):
    def has_permission(self, request, view):
        u = request.user
        if not u or not u.is_authenticated:
            return False
        # superuser면 통과
        if getattr(u, "is_superuser", False):
            return True
        prof = getattr(u, "profile", None)
        return bool(prof and prof.role == "admin")
