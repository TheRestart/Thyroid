from django.urls import path
from .views import RegisterView, LoginView, MeView, ChangeRoleView, AdminUserListView

urlpatterns = [
    path("register", RegisterView.as_view(), name="register"),
    path("login", LoginView.as_view(), name="login"),
    path("me", MeView.as_view(), name="me"),
    path("change-role", ChangeRoleView.as_view(), name="change-role"),
    path("users", AdminUserListView.as_view(), name="user-list"),  # ✅ 추가
]
