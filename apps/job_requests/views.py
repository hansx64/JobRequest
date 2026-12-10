import mimetypes

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, Q
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.accounts.permissions import roles_required
from apps.audit.services import field_changes, log_activity

from . import services
from .models import OPEN_STATUSES, Department, RequestAttachment, RequestCategory, Status, SystemSetting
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
    'pending': ({Status.PENDING_APPROVAL}, FIRST_COME),
    'approved': ({Status.APPROVED}, FIRST_COME),  # waiting to be assigned
    'queue': ({Status.ASSIGNED, Status.IN_PROGRESS, Status.FOR_RECOMMENDATION}, FIRST_COME),  # being worked on
    'finished': (set(Status) - OPEN_STATUSES, ['-closed_at', '-id']),  # most recently closed first
}


class JobRequestViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, mixins.RetrieveModelMixin,
                        mixins.UpdateModelMixin, viewsets.GenericViewSet):
    pagination_class = RequestPagination

    def get_permissions(self):
        if self.action == 'create':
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
                'print_logs__printed_by', 'print_logs__assignment', 'attachments__uploaded_by',
                'attachments__assignment')
        try:
            qs = self._filter(qs, self.request.query_params)
        except (ValueError, DjangoValidationError):
            raise ValidationError({'detail': 'One of the filters has an invalid value.'})
        if self.request.query_params.get('section') in SECTIONS:
            statuses, order = SECTIONS[self.request.query_params['section']]
            qs = qs.order_by(*order)
            return qs.filter(status__in=statuses) if statuses else qs
        return qs

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        # How many requests each section holds under the same filters, for the section buttons.
        # The status filter (All section only) narrows the list, not the section counts.
        params = request.query_params.copy()
        params.pop('status', None)
        qs = self._filter(services.visible_requests(request.user), params)
        response.data['sections'] = qs.aggregate(**{
            name: Count('id', filter=Q(status__in=statuses) if statuses else None, distinct=True)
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

    # --- Status actions: input is validated here, every rule lives in services.py ------------------------------

    def _input(self, input_class):
        inp = input_class(data=self.request.data)
        inp.is_valid(raise_exception=True)
        return inp.validated_data

    def _respond(self, **extra):
        job = self.get_queryset().get(pk=self.kwargs['pk'])  # fresh copy with the new history and cycles
        return Response({**JobRequestSerializer(job, context={'request': self.request}).data, **extra})

    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        services.approve(request, self.get_object(), **self._input(sz.RemarksInput))
        return self._respond()

    @action(detail=True, methods=['post'])
    def disapprove(self, request, pk=None):
        services.disapprove(request, self.get_object(), **self._input(sz.ReasonInput))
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
    def cancel(self, request, pk=None):
        services.cancel(request, self.get_object(), **self._input(sz.ReasonInput))
        return self._respond()

    @action(detail=True, methods=['post'], url_path='set-personnel')
    def set_personnel(self, request, pk=None):
        reprint = services.set_personnel(request, self.get_object(), **self._input(sz.PersonnelInput))
        return self._respond(needs_reprint=reprint)

    # --- Printing and attachments --------------------------------------------------------------------------------

    @action(detail=True, methods=['post'], url_path='print')
    def print_job_order(self, request, pk=None):
        services.log_print(request, self.get_object())
        return self._respond()

    @action(detail=True, methods=['post'])
    def attachments(self, request, pk=None):
        inp = sz.AttachmentSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        services.add_attachment(request, self.get_object(), inp.validated_data['file'],
                                inp.validated_data.get('kind', RequestAttachment.Kind.SCANNED_FORM))
        return self._respond()


class AttachmentDownloadView(APIView):
    """Files live outside the web root; anyone who can see the request can open its files."""

    def get(self, request, pk):
        visible = services.visible_requests(request.user)
        attachment = get_object_or_404(RequestAttachment, pk=pk, job_request__in=visible)
        name = attachment.file.name.rsplit('/', 1)[-1]
        return FileResponse(attachment.file.open('rb'), filename=name,
                            content_type=mimetypes.guess_type(name)[0] or 'application/octet-stream')


SETTINGS = {  # key: default. Shown on printed forms.
    'organization_name': '',
    'office_name': 'ICT Office',
    'office_address': '',
}


class SettingsView(APIView):
    def get_permissions(self):
        return [IsAuthenticated()] if self.request.method == 'GET' else [roles_required(Role.ADMIN)()]

    def get(self, request):
        saved = dict(SystemSetting.objects.filter(key__in=SETTINGS).values_list('key', 'value'))
        return Response({k: saved.get(k, default) for k, default in SETTINGS.items()})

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
