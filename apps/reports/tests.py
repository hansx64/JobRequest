import io
from datetime import datetime, timedelta
from types import SimpleNamespace as H
from zoneinfo import ZoneInfo

from django.test import SimpleTestCase
from django.utils import timezone
from openpyxl import load_workbook

from apps.job_requests.models import JobRequest, RequestCategory, RequestStatusHistory, Status
from apps.job_requests.test_workflow import RESULT, WorkflowBase

from .metrics import timings
from .views import period_bounds, waiting_time

S = Status
T0 = datetime(2026, 3, 2, 8, 0, tzinfo=ZoneInfo('Asia/Manila'))


def at(hours):
    return T0 + timedelta(hours=hours)


class TimingTests(SimpleTestCase):
    def test_active_time_runs_from_encoding_and_excludes_paused_periods(self):
        history = [H(to_status=S.FOR_ASSIGNMENT, changed_at=at(0)), H(to_status=S.ASSIGNED, changed_at=at(6)), H(to_status=S.IN_PROGRESS, changed_at=at(7)),
                   H(to_status=S.FOR_RECOMMENDATION, changed_at=at(10)), H(to_status=S.ASSIGNED, changed_at=at(58)),
                   H(to_status=S.IN_PROGRESS, changed_at=at(59)), H(to_status=S.FOR_RECOMMENDATION, changed_at=at(60)),
                   H(to_status=S.ASSIGNED, changed_at=at(70)), H(to_status=S.IN_PROGRESS, changed_at=at(71)),
                   H(to_status=S.COMPLETED, changed_at=at(75))]
        t = timings(history)
        self.assertEqual(t['assignment_wait'], timedelta(hours=6))  # the first assignment, not later cycles
        self.assertEqual(t['active'], timedelta(hours=75 - 48 - 10))

    def test_unfinished_requests_have_no_times(self):
        self.assertEqual(timings([H(to_status=S.FOR_ASSIGNMENT, changed_at=at(0))]),
                         {'assignment_wait': None, 'active': None})
        t = timings([H(to_status=S.FOR_ASSIGNMENT, changed_at=at(0)), H(to_status=S.ASSIGNED, changed_at=at(2))])
        self.assertEqual((t['assignment_wait'], t['active']), (timedelta(hours=2), None))
        self.assertEqual(timings([]), {'assignment_wait': None, 'active': None})


class DashboardTests(WorkflowBase):
    def test_role_specific_queues(self):
        self.client.force_login(self.admin)
        r = self.client.get('/api/dashboard/').data
        self.assertEqual(r['queues'][0]['status'], S.FOR_ASSIGNMENT)
        self.assertEqual(r['queues'][0]['items'][0]['id'], self.job)
        self.assertIsNotNone(r['queues'][0]['items'][0]['since'])
        self.assertEqual(len(r['trend']), 6)
        self.assertEqual(r['trend'][-1]['encoded'], 1)
        self.to(S.ASSIGNED)
        self.client.force_login(self.tech)
        r = self.client.get('/api/dashboard/').data
        self.assertEqual(r['counts'], {S.ASSIGNED: 1})
        self.assertEqual(r['queues'][0]['items'][0]['id'], self.job)
        self.assertNotIn('trend', r)
        self.client.force_login(self.tech2)
        self.assertEqual(self.client.get('/api/dashboard/').data['counts'], {})

    def test_front_desk_sees_printed_jobs_not_started(self):
        self.to(S.ASSIGNED)
        self.client.force_login(self.desk)
        item = lambda: next(q for q in self.client.get('/api/dashboard/').data['queues'] if q['status'] == S.ASSIGNED)['items']  # noqa: E731
        self.assertFalse(item()[0]['printed'])
        self.ok(self.desk, 'print')
        self.client.force_login(self.desk)
        self.assertTrue(item()[0]['printed'])
        self.ok(self.desk, 'start')
        self.client.force_login(self.desk)
        self.assertEqual(item(), [])

    def test_funnel_counts_each_step_reached(self):
        self.client.force_login(self.admin)
        steps = lambda: self.client.get('/api/dashboard/').data['funnel']  # noqa: E731
        self.assertEqual(steps()['month'], {'encoded': 1, 'assigned': 0, 'in_progress': 0, 'completed': 0})
        self.to(S.IN_PROGRESS)
        f = steps()
        self.assertEqual(f['month'], {'encoded': 1, 'assigned': 1, 'in_progress': 1, 'completed': 0})
        self.assertEqual(f['year'], f['month'])
        r = self.client.get('/api/dashboard/').data
        self.assertEqual(r['services']['month'], [{'label': 'PC Repair', 'total': 1}])
        self.client.force_login(self.tech)
        self.assertNotIn('funnel', self.client.get('/api/dashboard/').data)

    def test_waiting_time_averages_all_requests(self):
        now = timezone.now()
        second, third = self.create()['id'], self.create()['id']
        self.to(S.ASSIGNED)
        self.ok(self.desk, 'start')
        JobRequest.objects.filter(pk=self.job).update(created_at=now - timedelta(days=9))
        RequestStatusHistory.objects.filter(job_request=self.job, to_status=S.ASSIGNED).update(changed_at=now - timedelta(days=9, hours=-2))
        JobRequest.objects.filter(pk=second).update(created_at=now - timedelta(hours=4))  # still waiting
        self.job = third
        self.ok(self.admin, 'disapprove', {'reason': 'Duplicate'})
        JobRequest.objects.filter(pk=third).update(created_at=now - timedelta(hours=10))
        RequestStatusHistory.objects.filter(job_request=third, to_status=S.DISAPPROVED).update(changed_at=now - timedelta(hours=7))
        self.client.force_login(self.admin)
        w = self.client.get('/api/dashboard/').data['waiting_time']
        self.assertAlmostEqual(w['minutes'], (2 + 4 + 3) * 60 / 3, delta=1)
        self.assertEqual((w['requests'], w['still_waiting']), (3, 1))
        JobRequest.objects.filter(pk=second).update(created_at=now - timedelta(days=40))  # another month, still waiting
        months = self.client.get('/api/dashboard/').data['waiting_time']['months']
        month = lambda d: timezone.localtime(now - d).strftime('%Y-%m')  # noqa: E731
        by_month = {m['month']: m for m in months}
        self.assertEqual((len(months), months[-1]['month']), (6, month(timedelta(0))))
        self.assertAlmostEqual(by_month[month(timedelta(days=40))]['minutes'], 40 * 24 * 60, delta=1)
        self.assertEqual(sum(m['requests'] for m in months), 3)
        self.assertEqual((months[0]['requests'], months[0]['minutes']), (0, None))  # an empty month isn't a zero wait
        self.client.force_login(self.tech)
        self.assertNotIn('waiting_time', self.client.get('/api/dashboard/').data)

    def test_waiting_time_without_requests(self):
        from unittest import mock
        with mock.patch('apps.reports.views.JobRequest.objects', JobRequest.objects.none()):
            w = waiting_time()
        self.assertEqual((w['minutes'], w['requests'], w['still_waiting']), (None, 0, 0))

    def test_nav_counts_follow_each_roles_inbox(self):
        for user, n in ((self.admin, 1), (self.desk, 1), (self.tech, 0)):  # a new request waits for assignment
            self.client.force_login(user)
            self.assertEqual(self.client.get('/api/nav-counts/').data, {'requests': n})
        self.to(S.ASSIGNED)
        for user, n in ((self.admin, 0), (self.desk, 0), (self.tech, 1)):
            self.client.force_login(user)
            self.assertEqual(self.client.get('/api/nav-counts/').data, {'requests': n})
        self.client.logout()
        self.assertEqual(self.client.get('/api/nav-counts/').status_code, 403)

    def test_performance_panel(self):
        second = self.create()['id']  # stays open, assigned to tech2
        self.to(S.IN_PROGRESS)
        self.ok(self.desk, 'encode-result', {**RESULT, 'outcome': 'COMPLETED'})
        self.job = second
        self.ok(self.desk, 'assign', {'personnel': [self.tech2.pk]})
        self.client.force_login(self.desk)
        month = self.client.get('/api/dashboard/').data['performance']['month']
        self.assertEqual((month['received'], month['completed'], month['open']), (2, 1, 1))
        rows = {r['name']: r for r in month['personnel']}
        self.assertEqual((rows[self.tech.full_name]['completed'], rows[self.tech.full_name]['open']), (1, 0))
        self.assertEqual((rows[self.tech2.full_name]['completed'], rows[self.tech2.full_name]['open']), (0, 1))
        self.assertEqual(month['personnel'][0]['name'], self.tech.full_name)  # most completed first
        self.assertEqual(month['recent'][0]['personnel'], [self.tech.full_name])
        self.assertEqual(rows[self.tech.full_name]['by_service'], [{'service': self.cat.name, 'completed': 1}])
        self.assertEqual(rows[self.tech2.full_name]['by_service'], [])
        self.client.force_login(self.tech)
        self.assertNotIn('performance', self.client.get('/api/dashboard/').data)  # no ranking of colleagues

    def test_every_cycle_gets_credit_on_dashboard_and_report_alike(self):
        self.to(S.FOR_RECOMMENDATION)  # tech worked cycle 1; tech2 finishes cycle 2
        self.ok(self.desk, 'resume', {'personnel': [self.tech2.pk], 'part_available_at': timezone.localdate().isoformat()})
        self.ok(self.desk, 'start')
        self.ok(self.desk, 'encode-result', {**RESULT, 'outcome': 'COMPLETED'})
        self.client.force_login(self.admin)
        rows = {p['name']: p for p in self.client.get('/api/dashboard/').data['performance']['month']['personnel']}
        self.assertEqual((rows[self.tech.full_name]['completed'], rows[self.tech2.full_name]['completed']), (1, 1))
        report = self.client.get('/api/reports/', {'group_by': 'personnel'}).data
        self.assertEqual({r['label'] for r in report['rows']}, {self.tech.full_name, self.tech2.full_name})

    def test_it_personnel_see_their_own_performance(self):
        second = self.create()['id']
        self.ok(self.desk, 'assign', {'personnel': [self.tech.pk]})
        self.ok(self.desk, 'start')
        self.ok(self.desk, 'encode-result', {**RESULT, 'outcome': 'COMPLETED'})
        h = {x.to_status: x for x in RequestStatusHistory.objects.filter(job_request=self.job)}
        done = h[S.COMPLETED].changed_at  # waited 2 h for assignment, finished 3 h after it
        for status, hours_before in ((S.FOR_ASSIGNMENT, 5), (S.ASSIGNED, 3), (S.IN_PROGRESS, 3)):
            RequestStatusHistory.objects.filter(pk=h[status].pk).update(changed_at=done - timedelta(hours=hours_before))
        self.job = second  # started by tech, then handed to tech2, who finished it: not tech's
        self.to(S.IN_PROGRESS)
        self.ok(self.desk, 'set-personnel', {'personnel': [self.tech2.pk]})
        self.ok(self.desk, 'encode-result', {**RESULT, 'outcome': 'COMPLETED'})
        self.client.force_login(self.tech)
        mine = self.client.get('/api/dashboard/').data['mine']
        month = mine['periods']['month']
        self.assertEqual((month['completed'], len(month['jobs'])), (1, 1))
        self.assertAlmostEqual(month['avg_wait'], 120)
        self.assertAlmostEqual(month['avg_work'], 180)
        self.assertAlmostEqual(month['avg_total'], 300)
        self.assertEqual(month['services'], [{'label': self.cat.name, 'total': 1}])
        self.assertEqual([m['total'] for m in mine['months']], [0, 0, 0, 0, 0, 1])
        self.client.force_login(self.tech2)
        self.assertEqual([j['id'] for j in self.client.get('/api/dashboard/').data['mine']['periods']['year']['jobs']], [second])
        self.client.force_login(self.desk)
        self.assertNotIn('mine', self.client.get('/api/dashboard/').data)

    def test_period_bounds(self):
        from datetime import date
        self.assertEqual(period_bounds(date(2026, 12, 9), 1), (date(2026, 12, 1), date(2027, 1, 1)))
        self.assertEqual(period_bounds(date(2026, 12, 9), 3), (date(2026, 10, 1), date(2027, 1, 1)))
        self.assertEqual(period_bounds(date(2026, 5, 31), 3), (date(2026, 4, 1), date(2026, 7, 1)))
        self.assertEqual(period_bounds(date(2026, 5, 31), 12), (date(2026, 1, 1), date(2027, 1, 1)))


class ReportTests(WorkflowBase):
    def complete(self):
        self.to(S.IN_PROGRESS)
        self.ok(self.desk, 'encode-result', {**RESULT, 'outcome': 'COMPLETED'})
        # Pretend assigning took 2h and the whole job 5h, so averages are checkable.
        h = {x.to_status: x for x in RequestStatusHistory.objects.filter(job_request=self.job)}
        base = h[S.FOR_ASSIGNMENT].changed_at
        RequestStatusHistory.objects.filter(pk=h[S.ASSIGNED].pk).update(changed_at=base + timedelta(hours=2))
        RequestStatusHistory.objects.filter(pk=h[S.COMPLETED].pk).update(changed_at=base + timedelta(hours=5))

    def test_report_groups_and_averages(self):
        self.complete()
        self.create()  # still waiting for assignment
        self.client.force_login(self.admin)
        r = self.client.get('/api/reports/?group_by=status').data
        self.assertEqual(r['totals']['total'], 2)
        self.assertEqual({row['label']: row['total'] for row in r['rows']}, {'Completed': 1, 'For assignment': 1})
        self.assertEqual(r['totals']['avg_assignment_wait_hours'], 2.0)
        self.assertEqual(r['totals']['avg_active_hours'], 5.0)
        r = self.client.get('/api/reports/?group_by=personnel').data
        self.assertEqual({row['label'] for row in r['rows']}, {'Tech', 'Not assigned'})
        for group in ('department', 'category', 'day', 'week', 'month'):
            self.assertEqual(self.client.get(f'/api/reports/?group_by={group}').data['totals']['total'], 2, group)

    def test_report_validation_and_permission(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get('/api/reports/?group_by=color').status_code, 400)
        self.assertEqual(self.client.get('/api/reports/?date_from=2026-13-01').status_code, 400)
        self.assertEqual(self.client.get('/api/reports/?date_from=2026-12-02&date_to=2026-12-01').status_code, 400)
        self.assertEqual(self.client.get('/api/reports/?date_from=2000-01-01&date_to=2000-01-31').data['totals']['total'], 0)
        self.client.force_login(self.desk)  # the front desk sees and exports reports too
        self.assertEqual(self.client.get('/api/reports/').status_code, 200)
        self.assertEqual(self.client.get('/api/reports/export/').status_code, 200)
        self.client.force_login(self.tech)
        for url in ('/api/reports/', '/api/reports/document/', '/api/reports/export/'):
            self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_excel_export(self):
        JobRequest.objects.filter(pk=self.job).update(client_name='=HYPERLINK("http://evil","x")',
                                                         description='pasted\x0bfrom Word')
        self.complete()
        self.client.force_login(self.admin)
        r = self.client.get('/api/reports/export/?group_by=department')
        self.assertIn('spreadsheetml', r['Content-Type'])
        wb = load_workbook(io.BytesIO(r.content))
        self.assertEqual(wb.sheetnames, ['Summary', 'Requests'])
        self.assertEqual(wb['Summary']['A2'].value, 'Job Request Report')
        import zipfile
        media = [n for n in zipfile.ZipFile(io.BytesIO(r.content)).namelist() if n.startswith('xl/media/')]
        self.assertEqual(len(media), 2)  # the MPSU header banner on each sheet
        self.assertEqual((wb['Summary']['A8'].value, wb['Summary']['A9'].value), ('Registrar', 'All requests'))
        req = wb['Requests']
        self.assertEqual((req['A7'].value, req['J8'].value, req['M8'].value), ('Control no.', 'Completed', 5.0))
        self.assertEqual(req['I8'].value, 'Tech')  # IT personnel
        self.assertEqual((req['C8'].data_type, req['C8'].value), ('s', '=HYPERLINK("http://evil","x")'))
        self.assertEqual(req['G8'].value, 'pasted from Word')  # Excel can't store the control character
        # The preview document holds the same rows as the workbook.
        doc = self.client.get('/api/reports/document/?group_by=department').data
        self.assertEqual([s['name'] for s in doc['sheets']], ['Summary', 'Requests'])
        self.assertEqual(doc['sheets'][1]['rows'][0][9], 'Completed')
        self.assertEqual(doc['sheets'][0]['total'][1], 1)


class ActivityLogTests(WorkflowBase):
    def test_admin_can_browse_and_filter(self):
        self.to(S.ASSIGNED)
        self.client.force_login(self.admin)
        r = self.client.get('/api/activity/?action=STATUS_CHANGED').data
        self.assertEqual(r['count'], 1)
        tracking = r['results'][0]['details']['tracking_no']
        self.assertGreaterEqual(self.client.get(f'/api/activity/?search={tracking}').data['count'], 2)
        actions = self.client.get('/api/activity/actions/').data
        self.assertIn('REQUEST_CREATED', actions)
        self.assertEqual(actions, sorted(set(actions)))  # no duplicates
        self.assertEqual(self.client.get('/api/activity/?date_from=bad').status_code, 400)
        self.client.force_login(self.desk)
        self.assertEqual(self.client.get('/api/activity/').status_code, 403)


class AccomplishmentReportTests(WorkflowBase):
    def test_daily_accomplishments_name_and_position_for_it_personnel_only(self):
        from datetime import date
        self.tech.position = 'Computer Technician'
        self.tech.save()
        job = JobRequest.objects.get(pk=self.job)
        other, _ = RequestCategory.objects.get_or_create(name='Other')
        job.categories.add(other)
        JobRequest.objects.filter(pk=self.job).update(other_service='Projector setup')
        self.to(S.IN_PROGRESS)
        self.ok(self.desk, 'encode-result', {**RESULT, 'outcome': 'COMPLETED'})
        today = date.today()
        url = f'/api/reports/accomplishment/?month={today:%Y-%m}'
        self.client.force_login(self.tech)
        r = self.client.get(url).data
        line = 'Other: Projector setup, PC Repair: Juan Dela Cruz, Registrar. Replaced fuser'  # same wording as Excel
        self.assertEqual((r['first_name'], r['position'], r['days']),
                         (self.tech.first_name, 'Computer Technician', [{'day': today.day, 'lines': [line]}]))
        self.assertEqual(self.client.get('/api/reports/accomplishment/?month=2026-13').status_code, 400)
        self.client.force_login(self.tech2)  # not on the job: nothing to report
        self.assertEqual(self.client.get(url).data['days'], [])
        self.client.force_login(self.desk)
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_edits_are_kept_per_person_across_sign_out(self):
        url = '/api/reports/accomplishment/?month=2026-12'
        self.client.force_login(self.tech)
        self.assertIsNone(self.client.get(url).data['draft'])
        for rate in ('1', '2'):  # saved again: replaced, not doubled
            self.assertEqual(self.client.put(url, {'form': {'rate': rate}}).status_code, 204)
        self.client.logout()
        self.client.force_login(self.tech2)
        self.assertIsNone(self.client.get(url).data['draft'])  # never a colleague's
        self.client.put(url, {'form': {'rate': '9'}})
        self.client.delete(url)
        self.client.force_login(self.tech)
        self.assertEqual(self.client.get(url).data['draft'], {'rate': '2'})
        self.assertIsNone(self.client.get('/api/reports/accomplishment/?month=2026-11').data['draft'])
        for bad in ({'form': 'x'}, {}, {'form': {'a': 'x' * 200_001}}):
            self.assertEqual(self.client.put(url, bad).status_code, 400)
        self.client.delete(url)
        self.assertIsNone(self.client.get(url).data['draft'])
        self.client.force_login(self.desk)
        self.assertEqual(self.client.put(url, {'form': {}}).status_code, 403)
