import secrets
import time
from collections import Counter

from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.sessions.models import Session
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import mixins, status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.audit.services import client_ip, field_changes, log_activity
from apps.job_requests.services import busy_personnel
from apps.job_requests.views import BOARD_STAFF, replace_board_key

from .models import Role, User
from .permissions import roles_required
from .serializers import ChangePasswordSerializer, LoginSerializer, UserSerializer


@method_decorator(ensure_csrf_cookie, name='get')
class CsrfView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response(status=status.HTTP_204_NO_CONTENT)


# One device per account. If the account's app is open on another device, that device is asked to hand the login
# over; the new device waits (LoginTransferView) and is refused after TRANSFER_WAIT seconds without an answer.
# shortcut: kept in this process's memory (one uvicorn process); move to the database if the app runs several workers
OPEN_APPS = Counter()  # user id -> open live connections; apps/audit/views.py live() keeps it
TRANSFER_WAIT = 60


def app_open(user):
    """Is this account's current login open in a browser right now (and still valid)?"""
    key = user.session_key
    return bool(key) and OPEN_APPS[user.pk] > 0 and Session.objects.filter(
        session_key=key, expire_date__gt=timezone.now()).exists()


@transaction.atomic
def sign_in(request, user, **details):
    """Log in and make this the account's only login: any older login on another device ends."""
    # Read again under a lock: another sign-in may have finished while this one's password was checked.
    old = User.objects.select_for_update().get(pk=user.pk).session_key
    login(request, user)
    if not request.session.session_key:  # another account was signed in here: Django starts an empty, unsaved session
        request.session.save()
    if old and old != request.session.session_key and Session.objects.filter(session_key=old).delete()[0]:
        details['ended_other_login'] = True
    user.session_key = request.session.session_key
    user.save(update_fields=['session_key'])
    log_activity(request, 'LOGIN', target=user, details=details)


def _transfer(token):
    return cache.get(f'login-transfer:{token}') if token else None


def _save_transfer(token, req):
    cache.set(f'login-transfer:{token}', req, TRANSFER_WAIT + 60)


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
        if app_open(user):
            token = secrets.token_urlsafe(24)
            _save_transfer(token, {'id': secrets.token_hex(8), 'user_id': user.pk, 'ip': client_ip(request), 'at': time.time(),
                                   'state': 'pending', 'password': user.get_session_auth_hash()})
            cache.set(f'login-transfer-user:{user.pk}', token, TRANSFER_WAIT)
            log_activity(request, 'LOGIN_TRANSFER_REQUESTED', target=user, actor=user)
            return Response({'detail': 'This account is already signed in on another device. We asked that device '
                                       'to move the login here.', 'transfer': token, 'wait': TRANSFER_WAIT},
                            status=status.HTTP_409_CONFLICT)
        sign_in(request, user)
        return Response(UserSerializer(user).data)


@method_decorator(csrf_protect, name='post')
class LoginTransferView(APIView):
    """The new device waits here (polling) with the token from LoginView until the signed-in device answers."""
    permission_classes = [AllowAny]

    def post(self, request):
        token = str(request.data.get('token', ''))
        req = _transfer(token)
        if req and request.data.get('cancel') is True:
            cache.delete(f'login-transfer:{token}')
            owner = User.objects.filter(pk=req['user_id']).first()
            log_activity(request, 'LOGIN_TRANSFER_CANCELLED', target=owner, actor=owner)  # also closes the question there
            return Response(status=status.HTTP_204_NO_CONTENT)
        if req and req['state'] == 'pending' and time.time() - req['at'] >= TRANSFER_WAIT:
            req['state'] = 'expired'
            _save_transfer(token, req)
            owner = User.objects.filter(pk=req['user_id']).first()
            log_activity(request, 'LOGIN_TRANSFER_EXPIRED', target=owner, actor=owner)
        state = req['state'] if req else 'gone'
        if state == 'pending':
            return Response({'seconds_left': round(TRANSFER_WAIT - (time.time() - req['at']))},
                            status=status.HTTP_202_ACCEPTED)
        cache.delete(f'login-transfer:{token}')  # an answer is used once
        user = User.objects.filter(pk=req['user_id'], is_active=True).first() if state == 'approved' else None
        if user and user.get_session_auth_hash() == req['password']:  # a password reset in between ends the request
            sign_in(request, user, transferred_from_other_device=True)
            return Response(UserSerializer(user).data)
        if state == 'denied':
            return Response({'detail': 'The other device kept the login. If that isn’t you, tell the ICT admin.'},
                            status=status.HTTP_403_FORBIDDEN)
        return Response({'detail': 'No answer from the other device. Try again later, or ask the ICT admin.'},
                        status=status.HTTP_410_GONE)


class TransferRequestView(APIView):
    """The signed-in device: is another device waiting for this login, and the answer (move it there or keep it)."""
    def _pending(self, request):
        token = cache.get(f'login-transfer-user:{request.user.pk}')
        req = _transfer(token)
        current = request.session.session_key == request.user.session_key  # only the current login answers
        if current and req and req['state'] == 'pending' and time.time() - req['at'] < TRANSFER_WAIT:
            return token, req
        return None, None

    def get(self, request):
        _, req = self._pending(request)
        return Response({'request': req and {'id': req['id'], 'ip': req['ip'],
                                             'seconds_left': round(TRANSFER_WAIT - (time.time() - req['at']))}})

    def post(self, request):
        token, req = self._pending(request)
        if not req or request.data.get('id') != req['id']:  # answer only the request that was shown, not a newer one
            return Response({'detail': 'That sign-in request has ended.'}, status=status.HTTP_409_CONFLICT)
        approve = request.data.get('approve') is True
        req['state'] = 'approved' if approve else 'denied'
        _save_transfer(token, req)
        cache.delete(f'login-transfer-user:{request.user.pk}')
        log_activity(request, 'LOGIN_TRANSFER_APPROVED' if approve else 'LOGIN_TRANSFER_DENIED', target=request.user,
                     details={'new_device_ip': req['ip']})
        if approve:
            request.user.session_key = ''
            request.user.save(update_fields=['session_key'])
            logout(request)
        return Response({'moved': approve})


class LogoutView(APIView):
    def post(self, request):
        log_activity(request, 'LOGOUT', target=request.user)
        if request.user.session_key == request.session.session_key:
            request.user.session_key = ''
            request.user.save(update_fields=['session_key'])
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    def get(self, request):
        return Response(UserSerializer(request.user).data)


class ChangePasswordView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'login'  # per user here

    def post(self, request):
        data = ChangePasswordSerializer(data=request.data, context={'request': request})
        if not data.is_valid():
            if 'current_password' in data.errors:
                log_activity(request, 'PASSWORD_CHANGE_FAILED', target=request.user)
            raise ValidationError(data.errors)
        request.user.set_password(data.validated_data['new_password'])
        request.user.save(update_fields=['password'])
        update_session_auth_hash(request, request.user)  # gives the session a new key: keep it as the current login
        request.user.session_key = request.session.session_key
        request.user.save(update_fields=['session_key'])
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
        knew_board_link = serializer.instance.is_active and serializer.instance.role in BOARD_STAFF
        user = serializer.save()
        if 'password' in serializer.validated_data:  # a reset ends their login, so a new sign-in isn't held up
            changes['password'] = 'reset'
            Session.objects.filter(session_key=user.session_key).delete()
            user.session_key = ''
            user.save(update_fields=['session_key'])
        if changes:
            log_activity(self.request, 'USER_UPDATED', target=user, details=changes)
        if knew_board_link and not (user.is_active and user.role in BOARD_STAFF):
            replace_board_key(self.request)


class PersonnelView(APIView):
    """Active IT personnel who are free, for the assignment picker. ?job=<id> keeps that job's own people.
    ?past=1 lists everyone, also busy or deactivated: who did an old job, for a past job request."""
    permission_classes = [roles_required(Role.ADMIN, Role.FRONT_DESK)]

    def get(self, request):
        job = request.query_params.get('job', '')
        users = User.objects.filter(role=Role.IT_PERSONNEL)
        if not request.query_params.get('past'):
            users = users.filter(is_active=True).exclude(pk__in=busy_personnel(int(job) if job.isdigit() else None))
        return Response([{'id': u.id, 'full_name': u.full_name, 'position': u.position} for u in users])
