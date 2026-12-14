import asyncio

from asgiref.sync import sync_to_async

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.handlers.asgi import ASGIRequest
from django.db.models import Max, Q
from django.http import HttpResponse, StreamingHttpResponse
from rest_framework import generics, serializers
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.accounts.permissions import roles_required
from apps.accounts.views import OPEN_APPS
from apps.job_requests.views import BOARD_PCS, board_key_matches

from .models import ActivityLog
from .services import client_ip


class ActivityLogSerializer(serializers.ModelSerializer):
    actor_name = serializers.CharField(source='actor.full_name', read_only=True, default=None)

    class Meta:
        model = ActivityLog
        fields = ['id', 'actor_name', 'action', 'target_type', 'target_id', 'details', 'ip_address', 'created_at']


class LogPagination(PageNumberPagination):
    page_size = 50


class ActivityLogView(generics.ListAPIView):
    """Admin: everything the system logged, newest first."""
    permission_classes = [roles_required(Role.ADMIN)]
    serializer_class = ActivityLogSerializer
    pagination_class = LogPagination

    def get_queryset(self):
        p = self.request.query_params
        qs = ActivityLog.objects.select_related('actor')
        try:
            if action := p.get('action'):
                qs = qs.filter(action=action)
            if actor := p.get('actor'):
                qs = qs.filter(actor=actor)
            if value := p.get('date_from'):
                qs = qs.filter(created_at__date__gte=value)
            if value := p.get('date_to'):
                qs = qs.filter(created_at__date__lte=value)
            if q := p.get('search', '').strip():  # tracking no., username in failed logins, etc.
                qs = qs.filter(Q(details__icontains=q) | Q(target_id=q))
            return qs
        except (ValueError, DjangoValidationError):
            raise ValidationError({'detail': 'One of the filters has an invalid value.'})


class ActionListView(APIView):
    permission_classes = [roles_required(Role.ADMIN)]

    def get(self, request):
        return Response(list(ActivityLog.objects.order_by('action').values_list('action', flat=True).distinct()))


async def live(request):
    """Instant updates (server-sent events): sends the newest activity log id whenever it changes. Every write in the
    system logs an activity, so a new id means "something changed"; each page then reloads its own data through the
    normal API, which keeps all permission checks there. Nothing about the change itself is sent."""
    key = request.GET.get('key')  # the wall display's private link, instead of a login
    key_ok = sync_to_async(board_key_matches)
    if not (await key_ok(key) if key is not None else (await request.auser()).is_authenticated):
        return HttpResponse(status=403)
    if not isinstance(request, ASGIRequest):  # runserver or waitress: an endless stream would hold a thread forever
        return HttpResponse(status=204)

    # Counted while open: board PCs for the Big screen link dialog, signed-in apps for one-device-per-account.
    tally, slot = (BOARD_PCS, (key, client_ip(request))) if key is not None else (OPEN_APPS, request.session.session_key)

    async def events():
        tally[slot] += 1
        try:
            async for chunk in _events():
                yield chunk
        finally:  # runs when the page disconnects (the server cancels the stream) or the board link is replaced
            tally[slot] -= 1
            if tally[slot] <= 0:
                del tally[slot]

    async def _events():
        last, quiet, seconds = None, 0, 0
        while True:
            seconds += 1
            if key is not None and seconds % 15 == 0 and not await key_ok(key):
                return  # the link was replaced: end the stream; reconnecting is refused
            # shortcut: one tiny query per open page per second; fine for an office LAN, use a message bus for hundreds
            latest = (await ActivityLog.objects.aaggregate(m=Max('id')))['m'] or 0
            if latest != last:
                yield f'data: {latest}\n\n'
                last, quiet = latest, 0
            elif quiet >= 15:
                yield ': keep-alive\n\n'  # stops proxies and browsers from dropping an idle connection
                quiet = 0
            await asyncio.sleep(1)
            quiet += 1

    response = StreamingHttpResponse(events(), content_type='text/event-stream')
    response['Cache-Control'] = 'no-cache'
    response['X-Accel-Buffering'] = 'no'  # nginx: pass each event on at once
    return response
