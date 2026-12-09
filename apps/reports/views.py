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
from apps.accounts.models import User
from apps.job_requests.models import (AssignmentPersonnel, JobRequest, OPEN_STATUSES, RequestCategory,
                                      RequestStatusHistory, Status)
from apps.job_requests.services import visible_requests

from .metrics import GROUPS, build_report, hours, local_date, timings

S = Status
QUEUES = {  # role: [(status, heading)] shown on the dashboard, oldest first
    Role.ADMIN: [(S.PENDING_APPROVAL, 'Waiting for your approval'), (S.FOR_RECOMMENDATION, 'Paused, waiting for a part')],
    Role.FRONT_DESK: [(S.APPROVED, 'Approved, ready to assign'), (S.ASSIGNED, 'Assigned, form not yet released'),
                      (S.IN_PROGRESS, 'With IT personnel'), (S.FOR_RECOMMENDATION, 'Paused, waiting for a part')],
    Role.IT_PERSONNEL: [(S.ASSIGNED, 'Assigned to you'), (S.IN_PROGRESS, 'In progress')],
}


# The one status per role that means "new work waiting for you": the sidebar's unread badge.
INBOX = {Role.ADMIN: S.PENDING_APPROVAL, Role.FRONT_DESK: S.APPROVED, Role.IT_PERSONNEL: S.ASSIGNED}


class NavCountsView(APIView):
    def get(self, request):
        return Response({'requests': visible_requests(request.user).filter(status=INBOX[request.user.role]).count()})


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
                 'department_name': j.department.name, 'since': j.since} for j in items]})
        body = {'counts': counts, 'queues': queues}
        if user.role != Role.IT_PERSONNEL:
            body['trend'] = self.trend()
            month_start = timezone.localdate().replace(day=1)
            body['completed_this_month'] = RequestStatusHistory.objects.filter(
                to_status=S.COMPLETED, changed_at__date__gte=month_start).count()
            today = timezone.localdate()
            body['performance'] = {'month': performance(*period_bounds(today, 1), today),
                                   'quarter': performance(*period_bounds(today, 3), today)}
            periods = {k: period_bounds(today, months) for k, months in (('month', 1), ('quarter', 3), ('year', 12))}
            body['funnel'] = {k: funnel(*bounds) for k, bounds in periods.items()}
            body['services'] = {k: by_service(*bounds) for k, bounds in periods.items()}
            body['aging'] = aging(today)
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


FUNNEL = [S.APPROVED, S.ASSIGNED, S.IN_PROGRESS, S.COMPLETED]


def funnel(start, end):
    """Of the requests encoded in [start, end): how many ever reached each workflow step."""
    reached = {s.lower(): Count('id', filter=Q(history__to_status=s), distinct=True) for s in FUNNEL}
    return JobRequest.objects.filter(created_at__date__gte=start, created_at__date__lt=end) \
        .aggregate(encoded=Count('id', distinct=True), **reached)


def by_service(start, end):
    """Requests encoded in [start, end) per service, most asked first. A request counts under each of its services."""
    rows = RequestCategory.objects.filter(job_requests__created_at__date__gte=start,
                                          job_requests__created_at__date__lt=end) \
        .annotate(n=Count('job_requests')).order_by('-n', 'name').values_list('name', 'n')
    return [{'label': name, 'total': n} for name, n in rows]


AGING = [('Today', 0, 1), ('1–2 days', 1, 3), ('3–7 days', 3, 8), ('Over a week', 8, None)]


def aging(today):
    """Open requests by days since they were encoded: first come, first served, so the oldest should be few."""
    days = [(today - local_date(c)).days
            for c in JobRequest.objects.filter(status__in=OPEN_STATUSES).values_list('created_at', flat=True)]
    return [{'label': label, 'total': sum(lo <= d and (hi is None or d < hi) for d in days)} for label, lo, hi in AGING]


def period_bounds(today, months):
    """First day of the current month (months=1) or quarter (months=3), and first day of the next one."""
    start = today.replace(month=(today.month - 1) // months * months + 1, day=1)
    year, month = divmod(start.month - 1 + months, 12)
    return start, date(start.year + year, month + 1, 1)


def performance(start, end, today):
    """Dashboard panel: how much of the period's intake is done, and each IT personnel's completed and open jobs."""
    received = JobRequest.objects.filter(created_at__date__gte=start, created_at__date__lt=end)
    statuses = list(received.values_list('status', flat=True))
    completions = (RequestStatusHistory.objects.filter(to_status=S.COMPLETED, changed_at__date__gte=start,
                                                      changed_at__date__lt=end)
                   .select_related('job_request').order_by('-changed_at')
                   .prefetch_related('job_request__categories', 'job_request__history', 'job_request__assignments__personnel__personnel'))
    people = {u.id: {'id': u.id, 'name': u.full_name or u.username, 'position': u.position, 'completed': 0,
                     'open': 0, '_hours': [], '_services': {}}
              for u in User.objects.filter(role=Role.IT_PERSONNEL, is_active=True)}
    recent, all_hours = [], []
    for h in completions:
        job = h.job_request
        active = timings(list(job.history.all()))['active']
        if active is not None:
            all_hours.append(active)
        cycle = max(job.assignments.all(), key=lambda a: a.cycle_no, default=None)  # the cycle that finished it
        names = []
        for link in (cycle.personnel.all() if cycle else []):
            if link.removed_at is None:
                names.append(link.personnel.full_name or link.personnel.username)
                if link.personnel_id in people:
                    people[link.personnel_id]['completed'] += 1
                    services = people[link.personnel_id]['_services']
                    for c in job.categories.all():
                        services[c.name] = services.get(c.name, 0) + 1
                    if active is not None:
                        people[link.personnel_id]['_hours'].append(active)
        if len(recent) < 5:
            recent.append({'id': h.id, 'job_id': job.id, 'tracking_no': job.tracking_no, 'service': ', '.join(c.name for c in job.categories.all()),
                           'personnel': names, 'at': h.changed_at})
    # Open work now: on the current cycle (no result yet) of a request that is assigned or in progress.
    for pid in AssignmentPersonnel.objects.filter(
            removed_at=None, assignment__result__isnull=True,
            assignment__job_request__status__in=[S.ASSIGNED, S.IN_PROGRESS]).values_list('personnel_id', flat=True):
        if pid in people:
            people[pid]['open'] += 1
    avg = lambda xs: hours(sum(xs, timedelta(0)) / len(xs)) if xs else None  # noqa: E731
    rows = [{**{k: v for k, v in p.items() if not k.startswith('_')}, 'avg_hours': avg(p['_hours']),
             'by_service': sorted(({'service': k, 'completed': n} for k, n in p['_services'].items()),
                                  key=lambda x: (-x['completed'], x['service']))}
            for p in people.values()]
    rows.sort(key=lambda r: (-r['completed'], r['open'], r['name']))
    return {
        'start': start, 'end': end - timedelta(days=1), 'days_left': (end - today).days - 1,
        'received': len(statuses), 'completed': statuses.count(S.COMPLETED),
        'open': sum(st in OPEN_STATUSES for st in statuses), 'avg_hours': avg(all_hours),
        'personnel': rows, 'recent': recent,
    }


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
                .select_related('department')
                .prefetch_related('categories', 'history', 'assignments__personnel__personnel').order_by('created_at'))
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
        ws.append([f'ICT job requests received {date_from:%b %d, %Y} to {date_to:%b %d, %Y}'])
        ws.append([])
        ws.append([report['group_label'], 'Total', 'Open', 'Completed', 'Disapproved / cancelled / unresolved',
                   'Avg approval wait (h)', 'Avg completion time (h)'])
        for r in report['rows'] + [{'label': 'All requests', **report['totals']}]:
            ws.append([r['label'], r['total'], r['open'], r['completed'], r['closed_other'],
                       r['avg_approval_wait_hours'], r['avg_active_hours']])
        for cell in ws[3] + ws[ws.max_row]:
            cell.font = Font(bold=True)

        detail = wb.create_sheet('Requests')
        detail.append(['Tracking no.', 'Date requested', 'Client', 'Department', 'Category', 'Status',
                       'Approval wait (h)', 'Completion time (h)'])
        for cell in detail[1]:
            cell.font = Font(bold=True)
        for j in jobs:
            t = timings(list(j.history.all()))
            detail.append([j.tracking_no, timezone.localtime(j.created_at).replace(tzinfo=None), j.client_name,
                           j.department.name, ', '.join(c.name for c in j.categories.all()), j.get_status_display(),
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
