import io
from datetime import date, timedelta

from django.db.models import Count, F, Max, Q
from django.http import HttpResponse
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Font
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.accounts.permissions import roles_required
from apps.job_requests.models import JobRequest, RequestStatusHistory, Status
from apps.job_requests.services import visible_requests

from .metrics import GROUPS, build_report, hours, timings

S = Status
QUEUES = {  # role: [(status, heading)] shown on the dashboard, oldest first
    Role.ADMIN: [(S.PENDING_APPROVAL, 'Waiting for your approval'), (S.FOR_RECOMMENDATION, 'Paused, waiting for a part')],
    Role.FRONT_DESK: [(S.APPROVED, 'Approved, ready to assign'), (S.ASSIGNED, 'Assigned, form not yet released'),
                      (S.IN_PROGRESS, 'With IT personnel'), (S.FOR_RECOMMENDATION, 'Paused, waiting for a part')],
    Role.IT_PERSONNEL: [(S.ASSIGNED, 'Assigned to you'), (S.IN_PROGRESS, 'In progress')],
}


class DashboardView(APIView):
    def get(self, request):
        user = request.user
        qs = visible_requests(user).order_by()
        counts = dict(qs.values('status').annotate(n=Count('id', distinct=True)).values_list('status', 'n'))
        # When each request entered its current status: how long it has been waiting.
        waiting = qs.annotate(since=Max('history__changed_at', filter=Q(history__to_status=F('status'))))
        queues = []
        for status, heading in QUEUES[user.role]:
            items = waiting.filter(status=status).order_by('since')[:8]
            queues.append({'status': status, 'heading': heading, 'count': counts.get(status, 0), 'items': [
                {'id': j.id, 'tracking_no': j.tracking_no, 'client_name': j.client_name,
                 'department_name': j.department.name, 'priority': j.priority, 'since': j.since} for j in items]})
        body = {'counts': counts, 'queues': queues}
        if user.role != Role.IT_PERSONNEL:
            body['trend'] = self.trend()
            month_start = timezone.localdate().replace(day=1)
            body['completed_this_month'] = RequestStatusHistory.objects.filter(
                to_status=S.COMPLETED, changed_at__date__gte=month_start).count()
        return Response(body)

    def trend(self):
        """Requests encoded and completed per month, last 6 months."""
        first = timezone.localdate().replace(day=1)
        months = []
        for _ in range(6):
            months.insert(0, first)
            first = (first - timedelta(days=1)).replace(day=1)
        start = months[0]
        encoded = JobRequest.objects.filter(created_at__date__gte=start).values_list('created_at', flat=True)
        completed = RequestStatusHistory.objects.filter(to_status=S.COMPLETED, changed_at__date__gte=start) \
            .values_list('changed_at', flat=True)
        key = lambda dt: timezone.localtime(dt).strftime('%Y-%m')  # noqa: E731
        enc, done = [key(d) for d in encoded], [key(d) for d in completed]
        return [{'month': m.strftime('%Y-%m'), 'encoded': enc.count(m.strftime('%Y-%m')),
                 'completed': done.count(m.strftime('%Y-%m'))} for m in months]


def report_params(request):
    p = request.query_params
    today = timezone.localdate()
    try:
        date_from = date.fromisoformat(p['date_from']) if p.get('date_from') else today.replace(day=1)
        date_to = date.fromisoformat(p['date_to']) if p.get('date_to') else today
    except ValueError:
        raise ValidationError({'detail': 'Dates must look like 2026-12-31.'})
    if date_from > date_to:
        raise ValidationError({'detail': 'The start date is after the end date.'})
    group_by = p.get('group_by', 'department')
    if group_by not in GROUPS:
        raise ValidationError({'detail': f'Group by one of: {", ".join(GROUPS)}.'})
    # shortcut: computes in Python over every request in the range; fine for an office's yearly volume (thousands).
    jobs = list(JobRequest.objects.filter(created_at__date__gte=date_from, created_at__date__lte=date_to)
                .select_related('department', 'category')
                .prefetch_related('history', 'assignments__personnel__personnel').order_by('created_at'))
    return date_from, date_to, group_by, jobs


class ReportView(APIView):
    permission_classes = [roles_required(Role.ADMIN)]

    def get(self, request):
        date_from, date_to, group_by, jobs = report_params(request)
        return Response({'date_from': date_from, 'date_to': date_to, 'group_by': group_by,
                         **build_report(jobs, group_by)})


class ReportExportView(APIView):
    """Excel workbook: the grouped summary plus one row per request."""
    permission_classes = [roles_required(Role.ADMIN)]

    def get(self, request):
        date_from, date_to, group_by, jobs = report_params(request)
        report = build_report(jobs, group_by)
        wb = Workbook()
        ws = wb.active
        ws.title = 'Summary'
        ws.append([f'ICT job requests encoded {date_from:%b %d, %Y} to {date_to:%b %d, %Y}'])
        ws.append([])
        ws.append([report['group_label'], 'Total', 'Open', 'Completed', 'Disapproved / cancelled / unresolved',
                   'Avg approval wait (h)', 'Avg completion time (h)'])
        for r in report['rows'] + [{'label': 'All requests', **report['totals']}]:
            ws.append([r['label'], r['total'], r['open'], r['completed'], r['closed_other'],
                       r['avg_approval_wait_hours'], r['avg_active_hours']])
        for cell in ws[3] + ws[ws.max_row]:
            cell.font = Font(bold=True)

        detail = wb.create_sheet('Requests')
        detail.append(['Tracking no.', 'Encoded', 'Client', 'Department', 'Category', 'Priority', 'Status',
                       'Approval wait (h)', 'Completion time (h)'])
        for cell in detail[1]:
            cell.font = Font(bold=True)
        for j in jobs:
            t = timings(list(j.history.all()))
            detail.append([j.tracking_no, timezone.localtime(j.created_at).replace(tzinfo=None), j.client_name,
                           j.department.name, j.category.name, j.get_priority_display(), j.get_status_display(),
                           hours(t['approval_wait']), hours(t['active'])])
        for sheet in (ws, detail):
            for row in sheet.iter_rows():
                for cell in row:  # typed text like "=HYPERLINK(...)" must stay text, never become a formula
                    if isinstance(cell.value, str) and cell.value.startswith('='):
                        cell.data_type = 's'
            for col in sheet.columns:
                sheet.column_dimensions[col[0].column_letter].width = max(12, min(40, max(len(str(c.value or '')) for c in col) + 2))

        buf = io.BytesIO()
        wb.save(buf)
        response = HttpResponse(buf.getvalue(),
                                content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = f'attachment; filename="ict-requests-{date_from}-to-{date_to}-by-{group_by}.xlsx"'
        return response
