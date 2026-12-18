import json
from collections import Counter
from datetime import date, timedelta

from django.db.models import Count, Exists, F, Max, Min, OuterRef, Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.accounts.permissions import roles_required
from apps.accounts.models import User
from apps.job_requests.models import (AssignmentPersonnel, JobRequest, OPEN_STATUSES, PrintLog, RequestCategory,
                                      RequestStatusHistory, Status)
from apps.job_requests.services import on_open_cycle, visible_requests

from .export import report_document, workbook_bytes
from .accomplishment import daily_accomplishments
from .models import AccomplishmentDraft
from .metrics import CLOSED_OTHER, GROUPS, build_report, hours, job_personnel, local_date, timings

S = Status
QUEUES = {  # role: [(status, heading)] shown on the dashboard, oldest first
    Role.ADMIN: [(S.FOR_ASSIGNMENT, 'For assignment'), (S.FOR_RECOMMENDATION, 'For recommendation')],
    Role.FRONT_DESK: [(S.FOR_ASSIGNMENT, 'For assignment'), (S.ASSIGNED, 'Assigned'),
                      (S.IN_PROGRESS, 'In progress'), (S.FOR_RECOMMENDATION, 'For recommendation')],
    Role.IT_PERSONNEL: [(S.ASSIGNED, 'Assigned to you'), (S.IN_PROGRESS, 'In progress')],
}


# The one status per role that means "new work waiting for you": the sidebar's unread badge.
INBOX = {Role.ADMIN: S.FOR_ASSIGNMENT, Role.FRONT_DESK: S.FOR_ASSIGNMENT, Role.IT_PERSONNEL: S.ASSIGNED}


class NavCountsView(APIView):
    def get(self, request):
        qs = visible_requests(request.user).filter(status=INBOX[request.user.role])
        if request.user.role == Role.IT_PERSONNEL:
            qs = qs.filter(on_open_cycle(request.user)).distinct()
        return Response({'requests': qs.count()})


class DashboardView(APIView):
    def get(self, request):
        user = request.user
        qs = visible_requests(user).order_by()
        if user.role == Role.IT_PERSONNEL:  # their queues are assigned and in-progress jobs: the open cycle only
            qs = qs.filter(on_open_cycle(user)).distinct()
        counts = dict(qs.values('status').annotate(n=Count('id', distinct=True)).values_list('status', 'n'))
        # When each request entered its current status: how long it has been waiting.
        waiting = qs.annotate(since=Max('history__changed_at', filter=Q(history__to_status=F('status'))),
                              # an unreleased cycle with a print: the form is printed but the job isn't started
                              printed=Exists(PrintLog.objects.filter(job_request=OuterRef('pk'), assignment__released_at__isnull=True)))
        queues = []
        for status, heading in QUEUES[user.role]:
            items = waiting.filter(status=status).order_by('since')[:8]
            queues.append({'status': status, 'heading': heading, 'count': counts.get(status, 0), 'items': [
                {'id': j.id, 'tracking_no': j.tracking_no, 'client_name': j.client_name,
                 'department_name': j.department.name, 'since': j.since,
                 'printed': j.printed and j.status == S.ASSIGNED} for j in items]})
        body = {'counts': counts, 'queues': queues}
        if user.role == Role.IT_PERSONNEL:
            body['mine'] = my_performance(user)
        else:
            body['trend'] = self.trend()
            month_start = timezone.localdate().replace(day=1)
            body['completed_this_month'] = RequestStatusHistory.objects.filter(
                to_status=S.COMPLETED, changed_at__date__gte=month_start).count()
            today = timezone.localdate()
            body['performance'] = {'month': performance(*period_bounds(today, 1)),
                                   'quarter': performance(*period_bounds(today, 3))}
            periods = {k: period_bounds(today, months) for k, months in (('month', 1), ('quarter', 3), ('year', 12))}
            body['funnel'] = {k: funnel(*bounds) for k, bounds in periods.items()}
            body['services'] = {k: by_service(*bounds) for k, bounds in periods.items()}
            body['waiting_time'] = waiting_time()
        return Response(body)

    def trend(self):
        """Requests encoded and completed per month, last 6 months."""
        months = last_months()
        start = months[0]
        encoded = JobRequest.objects.filter(created_at__date__gte=start).values_list('created_at', flat=True)
        completed = RequestStatusHistory.objects.filter(to_status=S.COMPLETED, changed_at__date__gte=start) \
            .values_list('changed_at', flat=True)
        key = lambda dt: timezone.localtime(dt).strftime('%Y-%m')  # noqa: E731
        enc, done = [key(d) for d in encoded], [key(d) for d in completed]
        return [{'month': m.strftime('%Y-%m'), 'encoded': enc.count(m.strftime('%Y-%m')),
                 'completed': done.count(m.strftime('%Y-%m'))} for m in months]


FUNNEL = [S.ASSIGNED, S.IN_PROGRESS, S.COMPLETED]


def funnel(start, end):
    """Of the requests encoded in [start, end): how many ever reached each workflow step."""
    # Reaching a later step counts for the earlier ones: past requests added from paper went straight to COMPLETED.
    reached = {s.lower(): Count('id', filter=Q(history__to_status__in=FUNNEL[i:]), distinct=True)
               for i, s in enumerate(FUNNEL)}
    return JobRequest.objects.filter(created_at__date__gte=start, created_at__date__lt=end) \
        .aggregate(encoded=Count('id', distinct=True), **reached)


def by_service(start, end):
    """Requests encoded in [start, end) per service, most asked first. A request counts under each of its services."""
    rows = RequestCategory.objects.filter(job_requests__created_at__date__gte=start,
                                          job_requests__created_at__date__lt=end) \
        .annotate(n=Count('job_requests')).order_by('-n', 'name').values_list('name', 'n')
    return [{'label': name, 'total': n} for name, n in rows]


def last_months(n=6):
    """First days of the last n months, oldest first, this month included."""
    months = [timezone.localdate().replace(day=1)]
    while len(months) < n:
        months.insert(0, (months[0] - timedelta(days=1)).replace(day=1))
    return months


def waiting_time():
    """Average wait, of every request ever encoded and per month encoded: from encoding to its first assignment. A request
    closed without one stops waiting when it was closed; one still waiting counts up to now. Past requests added from
    paper (COMPLETED but never ASSIGNED here) are left out."""
    ended = Min('history__changed_at', filter=Q(history__to_status__in=[S.ASSIGNED, *CLOSED_OTHER]))
    now = timezone.now()
    # shortcut: averages in Python over every request; fine for an office's volume (thousands).
    waits = [(local_date(created).replace(day=1), (end or now) - created)
             for created, end in JobRequest.objects.order_by().annotate(ended=ended)
             .exclude(status=S.COMPLETED, ended=None).values_list('created_at', 'ended')]
    average = lambda xs: sum(xs, timedelta(0)).total_seconds() / 60 / len(xs) if xs else None  # noqa: E731
    months = []
    for m in last_months():
        own = [w for month, w in waits if month == m]
        months.append({'month': m.strftime('%Y-%m'), 'minutes': average(own), 'requests': len(own)})
    return {'minutes': average([w for _, w in waits]), 'requests': len(waits), 'months': months,
            'still_waiting': JobRequest.objects.filter(status=S.FOR_ASSIGNMENT).count()}


def period_bounds(today, months):
    """First day of the current month (months=1) or quarter (months=3), and first day of the next one."""
    start = today.replace(month=(today.month - 1) // months * months + 1, day=1)
    year, month = divmod(start.month - 1 + months, 12)
    return start, date(start.year + year, month + 1, 1)


def my_performance(user):
    """IT personnel's own dashboard: their completed jobs by month, service and time taken (minutes). No colleagues."""
    today, months = timezone.localdate(), last_months()
    periods = {k: period_bounds(today, n) for k, n in (('month', 1), ('quarter', 3), ('year', 12))}
    since = min(months[0], periods['year'][0])
    done = []
    for h in (RequestStatusHistory.objects
              .filter(to_status=S.COMPLETED, changed_at__date__gte=since,
                      job_request__assignments__personnel__personnel=user).distinct().order_by('-changed_at')
              .select_related('job_request')
              .prefetch_related('job_request__categories', 'job_request__history',
                                'job_request__assignments__personnel__personnel')):
        job = h.job_request
        if user not in job_personnel(job):
            continue
        t = timings(list(job.history.all()))
        # No times for a past request added from paper.
        wait = None if t['assignment_wait'] is None else t['assignment_wait'].total_seconds() / 60
        done.append({'id': job.id, 'tracking_no': job.tracking_no, 'at': h.changed_at, 'day': local_date(h.changed_at),
                     'services': [c.name for c in job.categories.all()],
                     'wait': wait, 'work': None if wait is None else t['active'].total_seconds() / 60 - wait})

    def summary(start, end):
        jobs = [j for j in done if start <= j['day'] < end]
        avg = lambda xs: sum(xs) / len(xs) if xs else None  # noqa: E731
        services = Counter(name for j in jobs for name in j['services'])
        timed = [j for j in jobs if j['wait'] is not None]
        return {'completed': len(jobs), 'avg_wait': avg([j['wait'] for j in timed]),
                'avg_work': avg([j['work'] for j in timed]), 'avg_total': avg([j['wait'] + j['work'] for j in timed]),
                'services': [{'label': k, 'total': n} for k, n in sorted(services.items(), key=lambda x: (-x[1], x[0]))],
                'jobs': [{k: j[k] for k in ('id', 'tracking_no', 'at', 'wait', 'work')} for j in timed[:10]]}

    per_month = Counter(j['day'].replace(day=1) for j in done)
    return {'periods': {k: summary(*bounds) for k, bounds in periods.items()},
            'months': [{'month': m.strftime('%Y-%m'), 'total': per_month[m]} for m in months]}


def performance(start, end):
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
        names = []
        for person in job_personnel(job):
            names.append(person.full_name or person.username)
            if person.id in people:
                people[person.id]['completed'] += 1
                services = people[person.id]['_services']
                for c in job.categories.all():
                    services[c.name] = services.get(c.name, 0) + 1
                if active is not None:
                    people[person.id]['_hours'].append(active)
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
        'start': start, 'end': end - timedelta(days=1),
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
    permission_classes = [roles_required(Role.ADMIN, Role.FRONT_DESK)]

    def get(self, request):
        date_from, date_to, group_by, jobs = report_params(request)
        return Response({'date_from': date_from, 'date_to': date_to, 'group_by': group_by,
                         **build_report(jobs, group_by)})


class ReportDocumentView(APIView):
    """The report as shown in the Excel and PDF previews (and printed as the PDF)."""
    permission_classes = [roles_required(Role.ADMIN, Role.FRONT_DESK)]

    def get(self, request):
        return Response(report_document(request.user, *report_params(request)))


class ReportExportView(APIView):
    """Excel workbook: a Summary sheet and one row per request, from the same document as the previews."""
    permission_classes = [roles_required(Role.ADMIN, Role.FRONT_DESK)]

    def get(self, request):
        date_from, date_to, group_by, jobs = report_params(request)
        doc = report_document(request.user, date_from, date_to, group_by, jobs)
        response = HttpResponse(workbook_bytes(doc),
                                content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = f'attachment; filename="ict-job-requests-{date_from}-to-{date_to}-by-{group_by}.xlsx"'
        return response


class AccomplishmentView(APIView):
    """IT personnel's monthly accomplishment report (HR form): ?month=YYYY-MM gives their name, position and
    daily accomplishments; the page draws the form, lets them edit it and saves it as PDF. PUT keeps their edits,
    DELETE drops them. Everything here is the signed-in person's own: no one's id is ever taken from the request."""
    permission_classes = [roles_required(Role.IT_PERSONNEL)]

    def _month(self, request):
        try:
            year, month = map(int, request.query_params.get('month', '').split('-'))
            return date(year, month, 1)
        except ValueError:
            raise ValidationError({'month': 'Pick a month (YYYY-MM).'})

    def _draft(self, request):
        return AccomplishmentDraft.objects.filter(user=request.user, month=f'{self._month(request):%Y-%m}')

    # Not in the activity log: it saves while they type, and each log entry makes every open page reload.
    def put(self, request):
        form = request.data.get('form')
        if not isinstance(form, dict) or len(json.dumps(form)) > 200_000:
            raise ValidationError({'form': 'The report is missing or too long to save.'})
        AccomplishmentDraft.objects.update_or_create(user=request.user, month=f'{self._month(request):%Y-%m}',
                                                     defaults={'form': form})
        return Response(status=204)

    def delete(self, request):
        self._draft(request).delete()
        return Response(status=204)

    def get(self, request):
        month = self._month(request)
        user, days = request.user, daily_accomplishments(request.user, month.year, month.month)
        return Response({'last_name': user.last_name, 'first_name': user.first_name, 'middle_name': user.middle_name,
                         'position': user.position,
                         'draft': self._draft(request).values_list('form', flat=True).first(),
                         'days': [{'day': d, 'lines': lines} for d, lines in sorted(days.items())]})
