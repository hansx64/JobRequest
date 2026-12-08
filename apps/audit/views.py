from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from rest_framework import generics, serializers
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.accounts.permissions import roles_required

from .models import ActivityLog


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
