from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import mixins, status, viewsets
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.audit.services import field_changes, log_activity

from .models import Role, User
from .permissions import roles_required
from .serializers import ChangePasswordSerializer, LoginSerializer, UserSerializer


@method_decorator(ensure_csrf_cookie, name='get')
class CsrfView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response(status=status.HTTP_204_NO_CONTENT)


@method_decorator(csrf_protect, name='post')  # DRF skips CSRF for anonymous users; login still needs it
class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'login'  # per client IP; shortcut: per-process cache, so N app workers allow N x the rate

    def post(self, request):
        data = LoginSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        user = authenticate(request, **data.validated_data)
        if user is None:
            log_activity(request, 'LOGIN_FAILED', details={'username': data.validated_data['username']})
            return Response({'detail': 'Invalid username or password.'}, status=status.HTTP_400_BAD_REQUEST)
        login(request, user)
        log_activity(request, 'LOGIN', target=user)
        return Response(UserSerializer(user).data)


class LogoutView(APIView):
    def post(self, request):
        log_activity(request, 'LOGOUT', target=request.user)
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    def get(self, request):
        return Response(UserSerializer(request.user).data)


class ChangePasswordView(APIView):
    def post(self, request):
        data = ChangePasswordSerializer(data=request.data, context={'request': request})
        data.is_valid(raise_exception=True)
        request.user.set_password(data.validated_data['new_password'])
        request.user.save(update_fields=['password'])
        update_session_auth_hash(request, request.user)
        log_activity(request, 'PASSWORD_CHANGED', target=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class UserViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, mixins.RetrieveModelMixin,
                  mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """Admin-only user management. No delete: users are deactivated."""
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [roles_required(Role.ADMIN)]

    def perform_create(self, serializer):
        user = serializer.save()
        log_activity(self.request, 'USER_CREATED', target=user,
                     details={'username': user.username, 'role': user.role})

    def perform_update(self, serializer):
        changes = field_changes(serializer.instance, serializer.validated_data, skip=('password',))
        user = serializer.save()
        if 'password' in serializer.validated_data:
            changes['password'] = 'reset'
        if changes:
            log_activity(self.request, 'USER_UPDATED', target=user, details=changes)


class PersonnelView(APIView):
    """Active IT personnel, for the assignment picker."""
    permission_classes = [roles_required(Role.ADMIN, Role.FRONT_DESK)]

    def get(self, request):
        users = User.objects.filter(role=Role.IT_PERSONNEL, is_active=True)
        return Response([{'id': u.id, 'full_name': u.full_name, 'position': u.position} for u in users])
