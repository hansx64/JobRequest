import secrets
import socket
from collections import Counter

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, Q
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role, User
from apps.accounts.permissions import roles_required
from apps.audit.services import field_changes, log_activity

from . import services
from .models import OPEN_STATUSES, Department, JobRequest, RequestCategory, Status, SystemSetting
from . import serializers as sz
from .serializers import CategorySerializer, DepartmentSerializer, JobRequestListSerializer, JobRequestSerializer


class LookupViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, mixins.RetrieveModelMixin,
                    mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """Everyone reads (for dropdowns); only the admin edits. No delete: deactivate instead."""

    def get_permissions(self):
        if self.action in ('list', 'retrieve'):
            return [IsAuthenticated()]
        return [roles_required(Role.ADMIN)()]

    def get_queryset(self):
        qs = self.queryset.all()
        return qs.filter(is_active=True) if self.request.query_params.get('active') else qs

    def perform_create(self, serializer):
        obj = serializer.save()
        log_activity(self.request, f'{obj._meta.model_name.upper()}_CREATED', target=obj, details={'name': obj.name})

    def perform_update(self, serializer):
        changes = field_changes(serializer.instance, serializer.validated_data)
        obj = serializer.save()
        if changes:
            log_activity(self.request, f'{obj._meta.model_name.upper()}_UPDATED', target=obj, details=changes)


class DepartmentViewSet(LookupViewSet):
    queryset = Department.objects.all()
    serializer_class = DepartmentSerializer


class CategoryViewSet(LookupViewSet):
    queryset = RequestCategory.objects.all()
    serializer_class = CategorySerializer


class RequestPagination(PageNumberPagination):
    page_size = 24  # fills 2, 3 or 4 card columns evenly


FIRST_COME = ['created_at', 'id']
# Section buttons on the job request list: (statuses, order). None = every status.
SECTIONS = {
    'all': (None, ['-created_at', '-id']),
    'assignment': ({Status.FOR_ASSIGNMENT}, FIRST_COME),  # waiting for IT personnel
    'assigned': ({Status.ASSIGNED}, FIRST_COME),  # with IT personnel, not started yet
    'in_progress': ({Status.IN_PROGRESS}, FIRST_COME),
    'recommendation': ({Status.FOR_RECOMMENDATION}, FIRST_COME),  # paused, waiting for a part
    'finished': (set(Status) - OPEN_STATUSES - {Status.DISAPPROVED}, ['-closed_at', '-id']),  # most recently closed first; disapproved only under All
}


class JobRequestViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, mixins.RetrieveModelMixin,
                        mixins.UpdateModelMixin, viewsets.GenericViewSet):
    pagination_class = RequestPagination

    def get_permissions(self):
        if self.action in ('create', 'past'):
            return [roles_required(Role.FRONT_DESK)()]
        if self.action in ('update', 'partial_update'):
            return [roles_required(*services.EDITORS)()]
        return [IsAuthenticated()]

    def get_serializer_class(self):
        return JobRequestListSerializer if self.action == 'list' else JobRequestSerializer

    def get_queryset(self):
        qs = services.visible_requests(self.request.user)
        if self.action != 'list':
            return qs.select_related('approval__decided_by').prefetch_related(
                'history__changed_by', 'assignments__assigned_by', 'assignments__released_by',
                'assignments__personnel__personnel', 'assignments__result__encoded_by',
                'print_logs__printed_by', 'print_logs__assignment')
        qs = qs.prefetch_related('assignments__personnel__personnel', 'assignments__result')
        try:
            qs = self._filter(qs, self.request.query_params)
        except (ValueError, DjangoValidationError):
            raise ValidationError({'detail': 'One of the filters has an invalid value.'})
        if self.request.query_params.get('section') in SECTIONS:
            name = self.request.query_params['section']
            qs = qs.order_by(*SECTIONS[name][1])
            return qs.filter(self._section(name)).distinct() if SECTIONS[name][0] else qs
        return qs

    def _section(self, name):
        """Which requests a section holds. IT personnel's Assigned and In progress: only jobs on their open cycle."""
        q = Q(status__in=SECTIONS[name][0])
        if name in ('assigned', 'in_progress') and self.request.user.role == Role.IT_PERSONNEL:
            q &= services.on_open_cycle(self.request.user)
        return q

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        # How many requests each section holds under the same filters, for the section buttons.
        # The status filter (All section only) narrows the list, not the section counts.
        params = request.query_params.copy()
        params.pop('status', None)
        qs = self._filter(services.visible_requests(request.user), params)
        response.data['sections'] = qs.aggregate(**{
            name: Count('id', filter=self._section(name) if statuses else None, distinct=True)
            for name, (statuses, _) in SECTIONS.items()})
        return response

    def _filter(self, qs, p):
        if q := p.get('search', '').strip():
            qs = qs.filter(Q(tracking_no__icontains=q) | Q(client_name__icontains=q) | Q(description__icontains=q)
                           | Q(serial_no__icontains=q) | Q(property_no__icontains=q))
        if status := p.get('status'):
            qs = qs.filter(status__in=status.split(','))
        if value := p.get('department'):
            qs = qs.filter(department=value)
        if value := p.get('category'):
            qs = qs.filter(categories=value).distinct()
        if value := p.get('date_from'):
            qs = qs.filter(created_at__date__gte=value)
        if value := p.get('date_to'):
            qs = qs.filter(created_at__date__lte=value)
        return qs

    def perform_create(self, serializer):
        serializer.instance = services.create_request(self.request, serializer.validated_data)

    def perform_update(self, serializer):
        serializer.instance = services.update_request(self.request, serializer.instance, serializer.validated_data)

    @action(detail=False, methods=['post'])
    def past(self, request):
        """A job already finished on paper, added to the records as Completed."""
        job, past = self.get_serializer(data=request.data), sz.PastInput(data=request.data)
        if not all([job.is_valid(), past.is_valid()]):  # check both, so every mistake shows at once
            raise ValidationError({**job.errors, **past.errors})
        self.kwargs['pk'] = services.add_past_request(request, job.validated_data, past.validated_data).pk
        response = self._respond()
        response.status_code = 201
        return response

    # --- Status actions: input is validated here, every rule lives in services.py ------------------------------

    def _input(self, input_class):
        inp = input_class(data=self.request.data)
        inp.is_valid(raise_exception=True)
        return inp.validated_data

    def _respond(self, **extra):
        job = self.get_queryset().get(pk=self.kwargs['pk'])  # fresh copy with the new history and cycles
        return Response({**JobRequestSerializer(job, context={'request': self.request}).data, **extra})

    @action(detail=True, methods=['post'])
    def disapprove(self, request, pk=None):
        services.disapprove(request, self.get_object(), **self._input(sz.ReasonInput))
        return self._respond()

    @action(detail=True, methods=['post'], url_path='disapprove-job')
    def disapprove_job(self, request, pk=None):
        services.disapprove(request, self.get_object(), **self._input(sz.ReasonInput), action='disapprove_job')
        return self._respond()

    @action(detail=True, methods=['post'])
    def assign(self, request, pk=None):
        services.assign(request, self.get_object(), **self._input(sz.PersonnelInput))
        return self._respond()

    @action(detail=True, methods=['post'], url_path='encode-result')
    def encode_result(self, request, pk=None):
        services.encode_result(request, self.get_object(), dict(self._input(sz.ResultInput)))
        return self._respond()

    @action(detail=True, methods=['post'])
    def resume(self, request, pk=None):
        services.resume(request, self.get_object(), **self._input(sz.ResumeInput))
        return self._respond()

    @action(detail=True, methods=['post'], url_path='close-unresolved')
    def close_unresolved(self, request, pk=None):
        services.close_unresolved(request, self.get_object(), **self._input(sz.ReasonInput))
        return self._respond()

    @action(detail=True, methods=['post'])
    def finish(self, request, pk=None):
        services.finish(request, self.get_object(), **self._input(sz.ReasonInput))
        return self._respond()

    @action(detail=True, methods=['post'], url_path='set-personnel')
    def set_personnel(self, request, pk=None):
        reprint = services.set_personnel(request, self.get_object(), **self._input(sz.PersonnelInput))
        return self._respond(needs_reprint=reprint)

    # --- Printing -----------------------------------------------------------------------------------------------

    @action(detail=True, methods=['post'])
    def start(self, request, pk=None):
        services.start_job(request, self.get_object())
        return self._respond()

    @action(detail=True, methods=['post'], url_path='print')
    def print_job_order(self, request, pk=None):
        services.log_print(request, self.get_object())
        return self._respond()


SETTINGS = {  # key: default. Shown on printed forms.
    'organization_name': '',
    'office_name': 'ICT Office',
    'office_address': '',
    'ict_director_name': '',  # signs CONFIRMED on the printed form; blank = the admin's name (SettingsView.get)
}


class SettingsView(APIView):
    def get_permissions(self):
        return [IsAuthenticated()] if self.request.method == 'GET' else [roles_required(Role.ADMIN)()]

    def get(self, request):
        saved = dict(SystemSetting.objects.filter(key__in=SETTINGS).values_list('key', 'value'))
        data = {k: saved.get(k, default) for k, default in SETTINGS.items()}
        data['ict_director_name'] = data['ict_director_name'] or (  # the office has one admin: the ICT Director
            User.objects.filter(role=Role.ADMIN, is_active=True).order_by('id').values_list('full_name', flat=True).first() or '')
        return Response(data)

    def patch(self, request):
        if not isinstance(request.data, dict):
            raise ValidationError({'detail': 'Send the settings as an object.'})
        unknown = set(request.data) - set(SETTINGS)
        if unknown:
            raise ValidationError({'detail': f'Unknown settings: {", ".join(sorted(unknown))}.'})
        before = self.get(request).data
        changes = {}
        for key, value in request.data.items():
            value = str(value).strip()[:500]
            if value != before[key]:
                SystemSetting.objects.update_or_create(key=key, defaults={'value': value})
                changes[key] = [before[key], value]
        if changes:
            log_activity(request, 'SETTINGS_UPDATED', details=changes)
        return self.get(request)


# --- Job board (/board) -----------------------------------------------------------------------------------------
BOARD_KEY = 'board_key'  # the big screen's private link; not in SETTINGS so the settings page never shows or saves it
BOARD_STAFF = (Role.ADMIN, Role.FRONT_DESK)


# shortcut: kept in this process's memory (one uvicorn process); move to the database if the app runs several workers
BOARD_PCS = Counter()  # (board key, PC address) -> open live connections; apps/audit/views.py live() keeps it


def board_pcs(key):
    """How many PCs (distinct addresses) have the board open with this link right now."""
    return sum(1 for (k, _), n in BOARD_PCS.items() if k == key and n > 0)


def _board_key():
    return SystemSetting.objects.filter(key=BOARD_KEY).values_list('value', flat=True).first()


def new_board_key(request, action):
    key = secrets.token_urlsafe(24)
    SystemSetting.objects.update_or_create(key=BOARD_KEY, defaults={'value': key})
    log_activity(request, action)  # the key itself is never logged
    return key


def replace_board_key(request):
    """Someone who could read the link left (apps/accounts/views.py): the old link stops working."""
    if _board_key():
        new_board_key(request, 'BOARD_LINK_REPLACED')


def lan_addresses():
    """This server's network IPs: a board link copied on the server itself (localhost) must use one of these."""
    try:
        ips = socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        return []
    return [ip for ip in ips if not ip.startswith(('127.', '169.254.'))]


def board_key_matches(key):
    saved = _board_key()
    return bool(saved and key) and secrets.compare_digest(saved, key)


class BoardRowSerializer(JobRequestListSerializer):
    class Meta(JobRequestListSerializer.Meta):  # only what the wall shows: no description, contact or equipment
        fields = ['id', 'tracking_no', 'client_name', 'department_name', 'category_names', 'latest']


class BoardView(APIView):
    """Assigned and in-progress jobs for the wall display: for the admin and front desk, or anyone with the board link."""
    permission_classes = [AllowAny]  # checked below: staff login or the board key

    def get(self, request):
        key = request.GET.get('key')  # a link in the address must be the current one, even for a logged-in user
        if not (board_key_matches(key) if key is not None else getattr(request.user, 'role', None) in BOARD_STAFF):
            raise PermissionDenied('This board link is no longer valid. Ask the front desk for the new one.')
        qs = (JobRequest.objects.select_related('department').order_by(*FIRST_COME)
              .prefetch_related('categories', 'assignments__personnel__personnel', 'assignments__result'))
        return Response({name: {'count': qs.filter(status__in=statuses).count(),
                                'results': BoardRowSerializer(qs.filter(status__in=statuses)[:24], many=True).data}
                         for name, (statuses, _) in SECTIONS.items() if name in ('assigned', 'in_progress')})


class BoardLinkView(APIView):
    """The board key: the admin and front desk can read it (to set up the screen) and replace it."""
    permission_classes = [roles_required(*BOARD_STAFF)]

    def get(self, request):
        key = _board_key() or new_board_key(request, 'BOARD_LINK_CREATED')
        return Response({'key': key, 'pcs': board_pcs(key), 'addresses': lan_addresses()})

    def post(self, request):
        return Response({'key': new_board_key(request, 'BOARD_LINK_REPLACED'), 'pcs': 0, 'addresses': lan_addresses()})
