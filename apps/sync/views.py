from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.accounts.permissions import roles_required

from .models import SyncLog


class SyncLogView(APIView):
    permission_classes = [roles_required(Role.ADMIN)]

    def get(self, request):
        fields = ['id', 'started_at', 'finished_at', 'status', 'attempts', 'response_code', 'error']
        return Response(list(SyncLog.objects.values(*fields)[:20]))
