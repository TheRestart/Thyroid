# accounts/views.py
from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework_simplejwt.tokens import RefreshToken

from .serializers import RegisterSerializer, ProfileSerializer, RoleUpdateSerializer
from .permissions import IsAdmin
from .models import UserProfile

class RegisterView(APIView):
    permission_classes = [AllowAny]
    def post(self, request):
        ser = RegisterSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = ser.save()
        refresh = RefreshToken.for_user(user)
        return Response({"access": str(refresh.access_token), "refresh": str(refresh)}, status=201)

class LoginView(APIView):
    permission_classes = [AllowAny]
    def post(self, request):
        username = request.data.get("username")
        password = request.data.get("password")
        try:
            user = User.objects.get(username=username)
        except User.DoesNotExist:
            return Response({"detail": "invalid credentials"}, status=401)
        if not user.check_password(password):
            return Response({"detail": "invalid credentials"}, status=401)
        refresh = RefreshToken.for_user(user)
        return Response({"access": str(refresh.access_token), "refresh": str(refresh)}, status=200)

class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # 프로필이 혹시 없다면 생성(시그널 누락 대비)
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        return Response(ProfileSerializer(profile).data, status=200)

class ChangeRoleView(APIView):
    permission_classes = [IsAdmin]
    def post(self, request):
        ser = RoleUpdateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        username = ser.validated_data["username"]
        role = ser.validated_data["role"]
        try:
            user = User.objects.get(username=username)
        except User.DoesNotExist:
            return Response({"detail": "user not found"}, status=404)
        user.profile.role = role
        user.profile.save()
        return Response({"detail": "role updated"}, status=200)


# 전체 유저 조회 API (관리자 전용)
class AdminUserListView(APIView):
    """
    GET /api/auth/users/
    - 관리자(admin)만 접근 가능
    - 모든 사용자와 그들의 role을 반환
    """
    permission_classes = [IsAdmin]

    def get(self, request):
        users = User.objects.all().select_related("profile")
        data = [
            {
                "id": u.id,
                "username": u.username,
                "email": u.email,
                "role": getattr(u.profile, "role", "general"),
                "is_superuser": u.is_superuser,
            }
            for u in users
        ]
        return Response(data, status=200)
    
