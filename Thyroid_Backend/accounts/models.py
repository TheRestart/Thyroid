from django.db import models
from django.contrib.auth.models import User

class UserProfile(models.Model):
    ROLE_CHOICES = [
        ("general", "일반"),
        ("doctor", "의사"),
        ("admin", "관리자"),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="general")

    def __str__(self):
        return f"{self.user.username} ({self.role})"
