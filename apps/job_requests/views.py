from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from rest_framework import mixins, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated

from apps.accounts.models import Role
from apps.accounts.permissions import roles_required
from apps.audit.services import field_changes, log_activity

from . import services
from .models import Department, RequestCategory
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
    page_size = 25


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
            return qs.prefetch_related('history__changed_by')
        try:
            return self._filter(qs, self.request.query_params)
        except (ValueError, DjangoValidationError):
            raise ValidationError({'detail': 'One of the filters has an invalid value.'})

    def _filter(self, qs, p):
        if q := p.get('search', '').strip():
            qs = qs.filter(Q(tracking_no__icontains=q) | Q(client_name__icontains=q) | Q(description__icontains=q)
                           | Q(serial_no__icontains=q) | Q(property_no__icontains=q))
        if status := p.get('status'):
            qs = qs.filter(status__in=status.split(','))
        for field in ('department', 'category', 'priority'):
            if value := p.get(field):
                qs = qs.filter(**{field: value})
        if value := p.get('date_from'):
            qs = qs.filter(created_at__date__gte=value)
        if value := p.get('date_to'):
            qs = qs.filter(created_at__date__lte=value)
        return qs

    def perform_create(self, serializer):
        serializer.instance = services.create_request(self.request, serializer.validated_data)

    def perform_update(self, serializer):
        serializer.instance = services.update_request(self.request, serializer.instance, serializer.validated_data)
