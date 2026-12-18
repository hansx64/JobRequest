from datetime import date
from unittest import mock

from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.models import Role, User
from apps.audit.models import ActivityLog

from .models import Department, JobRequest, RequestCategory, Status, TrackingCounter

PW = 'Str0ng-pass-123'


def make_user(username, role):
    return User.objects.create_user(username=username, password=PW, full_name=username.title(), role=role)


class Base(APITestCase):
    def setUp(self):
        self.admin = make_user('admin', Role.ADMIN)
        self.desk = make_user('desk', Role.FRONT_DESK)
        self.tech = make_user('tech', Role.IT_PERSONNEL)
        self.dept = Department.objects.create(name='Registrar', code='REG')
        self.cat = RequestCategory.objects.get(name='PC Repair')  # seeded by migration

    def payload(self, **kw):
        return {'client_name': 'Juan Dela Cruz', 'client_gender': 'M', 'client_position': 'Clerk', 'department': self.dept.pk,
                'categories': [self.cat.pk], 'description': 'Printer jams', **kw}

    def create(self, **kw):
        self.client.force_login(self.desk)
        r = self.client.post('/api/requests/', self.payload(**kw))
        self.assertEqual(r.status_code, 201, r.data)
        return r.data


class TrackingNumberTests(Base):
    def test_back_to_back_requests_get_unique_sequential_numbers(self):
        numbers = [self.create()['tracking_no'] for _ in range(15)]
        year = date.today().year
        self.assertEqual(numbers, [f'ICT{year % 100:02d}-{n:04d}' for n in range(1, 16)])
        self.assertEqual(TrackingCounter.objects.get(year=year).last_number, 15)

    def test_numbers_restart_each_year_and_are_never_reused(self):
        with mock.patch('django.utils.timezone.localdate', return_value=date(2030, 12, 31)):
            self.assertEqual(self.create()['tracking_no'], 'ICT30-0001')
        with mock.patch('django.utils.timezone.localdate', return_value=date(2031, 1, 1)):
            self.assertEqual(self.create()['tracking_no'], 'ICT31-0001')
        with mock.patch('django.utils.timezone.localdate', return_value=date(2030, 6, 1)):
            self.assertEqual(self.create()['tracking_no'], 'ICT30-0002')


class CreateRequestTests(Base):
    def test_create_records_history_and_log(self):
        data = self.create(serial_no='SN-1')
        job = JobRequest.objects.get(pk=data['id'])
        self.assertEqual(job.status, Status.FOR_ASSIGNMENT)
        self.assertEqual(job.created_by, self.desk)
        self.assertIsNotNone(job.uuid)
        self.assertEqual(list(job.history.values_list('from_status', 'to_status')), [('', Status.FOR_ASSIGNMENT)])
        self.assertTrue(ActivityLog.objects.filter(action='REQUEST_CREATED', target_id=str(job.pk)).exists())

    def test_form_fields_alone_are_enough(self):
        self.client.force_login(self.desk)  # only what the IT Solutions Form asks for
        r = self.client.post('/api/requests/', {'client_name': 'Ana', 'client_gender': 'F', 'department': self.dept.pk,
                                                'categories': [self.cat.pk], 'description': 'No internet'})
        self.assertEqual(r.status_code, 201, r.data)

    def test_several_services(self):
        self.client.force_login(self.desk)
        web = RequestCategory.objects.get(name='Website Update')
        old = RequestCategory.objects.create(name='Old service', is_active=False)
        self.assertIn('categories', self.client.post('/api/requests/', self.payload(categories=[])).data)
        self.assertIn('categories', self.client.post('/api/requests/', self.payload(categories=[old.pk])).data)
        r = self.client.post('/api/requests/', self.payload(categories=[web.pk, self.cat.pk, web.pk]))
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data['category_names'], ['PC Repair', 'Website Update'])
        self.client.force_login(self.admin)
        get = lambda q: [x['id'] for x in self.client.get(f'/api/requests/?{q}').data['results']]  # noqa: E731
        self.assertEqual(get(f'category={web.pk}'), [r.data['id']])
        self.assertEqual(get(f'category={self.cat.pk}'), [r.data['id']])  # listed once, not once per service
        self.client.patch(f"/api/requests/{r.data['id']}/", {'categories': [web.pk]})
        self.assertEqual(ActivityLog.objects.get(action='REQUEST_UPDATED').details,
                         {'categories': [['PC Repair', 'Website Update'], ['Website Update']]})

    def test_other_service_needs_its_specification(self):
        other = RequestCategory.objects.get(name='Other')
        other.is_active = True
        other.save()
        self.client.force_login(self.desk)
        r = self.client.post('/api/requests/', self.payload(categories=[other.pk], other_service='  '))
        self.assertIn('other_service', r.data)
        job = self.create(categories=[other.pk, self.cat.pk], other_service=' CCTV check ')
        self.assertEqual(job['other_service'], 'CCTV check')
        r = self.client.patch(f"/api/requests/{job['id']}/", {'categories': [self.cat.pk]})  # Other unticked
        self.assertEqual(r.data['other_service'], '')
        self.assertEqual(self.create(other_service='ignored')['other_service'], '')  # no Other ticked

    def test_only_front_desk_can_encode(self):
        for user in (self.admin, self.tech):
            self.client.force_login(user)
            self.assertEqual(self.client.post('/api/requests/', self.payload()).status_code, 403)

    def test_validation(self):
        self.client.force_login(self.desk)
        r = self.client.post('/api/requests/', self.payload(client_name='', description='  ', client_gender=''))
        self.assertEqual(set(r.data), {'client_name', 'description', 'client_gender'})
        payload = self.payload()
        del payload['client_gender']
        self.assertIn('client_gender', self.client.post('/api/requests/', payload).data)
        r = self.client.post('/api/requests/', self.payload(status='COMPLETED', tracking_no='X'))
        self.assertEqual(r.data['status'], Status.FOR_ASSIGNMENT)
        self.assertNotEqual(r.data['tracking_no'], 'X')

    def test_inactive_department_cannot_be_picked_but_stays_on_old_requests(self):
        data = self.create()
        self.dept.is_active = False
        self.dept.save()
        self.assertIn('department', self.client.post('/api/requests/', self.payload()).data)
        r = self.client.patch(f"/api/requests/{data['id']}/", {'description': 'Printer still jams'})
        self.assertEqual(r.status_code, 200, r.data)


class PastRequestTests(Base):
    """A job finished on paper before the system, added straight as Completed."""
    def past(self, **kw):
        return self.payload(**{'tracking_no': 'ict25-0042', 'date_received': '2025-03-03', 'date_performed': '2025-03-04',
                               'date_returned': '2025-03-05', 'personnel': [self.tech.pk], 'work_performed': 'Replaced fuser',
                               'technical_findings': 'Worn fuser', **kw})

    def add(self, status=201, **kw):
        self.client.force_login(self.desk)
        r = self.client.post('/api/requests/past/', self.past(**kw))
        self.assertEqual(r.status_code, status, r.data)
        return r.data

    def test_saved_as_completed_under_its_own_number_and_dates(self):
        data = self.add()
        self.assertEqual((data['tracking_no'], data['status'], data['actions']), ('ICT25-0042', 'COMPLETED', ['print_job_order']))
        job = JobRequest.objects.get(pk=data['id'])
        local = lambda dt: timezone.localtime(dt).strftime('%Y-%m-%d %H:%M')  # noqa: E731
        self.assertEqual((local(job.created_at), local(job.closed_at)), ('2025-03-03 00:00', '2025-03-05 00:00'))
        self.assertEqual(list(job.history.values_list('from_status', 'to_status')), [('', 'COMPLETED')])
        self.assertEqual(data['assignments'][0]['personnel'][0]['full_name'], 'Tech')
        self.assertEqual(data['assignments'][0]['result']['work_performed'], 'Replaced fuser')
        self.assertIsNone(data['turnaround_hours'])
        self.assertTrue(ActivityLog.objects.filter(action='PAST_REQUEST_ADDED', target_id=str(job.pk)).exists())

    def test_numbers_are_never_given_twice(self):
        year = date.today().year % 100
        self.add(tracking_no=f'ICT{year}-0001')
        self.assertEqual(self.create()['tracking_no'], f'ICT{year}-0002')  # skips the typed one
        self.assertIn('tracking_no', self.add(400, tracking_no=f' ict{year}-0002 '))
        self.assertEqual(self.add(tracking_no='')['tracking_no'], 'ICT25-0001')  # blank: next of the year received

    def test_only_front_desk(self):
        for user in (self.admin, self.tech):
            self.client.force_login(user)
            self.assertEqual(self.client.post('/api/requests/past/', self.past()).status_code, 403)

    def test_every_mistake_shows_at_once_and_nothing_is_saved(self):
        errors = self.add(400, client_name='', date_received='', personnel=[])
        self.assertEqual(set(errors), {'client_name', 'date_received', 'personnel'})
        self.assertIn('date_received', self.add(400, date_received='0025-03-03'))
        self.assertIn('date_performed', self.add(400, date_performed='2025-03-01'))
        self.assertIn('date_returned', self.add(400, date_returned='2025-03-03'))
        self.assertIn('date_returned', self.add(400, date_returned='2999-01-01'))
        self.assertIn('personnel', self.add(400, personnel=[self.desk.pk]))
        self.assertFalse(JobRequest.objects.exists())

    def test_work_performed_and_findings_are_optional(self):
        result = self.add(work_performed='', technical_findings='')['assignments'][0]['result']
        self.assertEqual((result['work_performed'], result['technical_findings']), ('', ''))
        self.client.force_login(self.tech)
        days = self.client.get('/api/reports/accomplishment/?month=2025-03').data['days']
        self.assertEqual(days, [{'day': 4, 'lines': ['PC Repair: Juan Dela Cruz, Registrar.']}])

    def test_busy_or_former_personnel_can_be_picked(self):
        gone = make_user('gone', Role.IT_PERSONNEL)
        gone.is_active = False
        gone.save()
        self.client.force_login(self.desk)
        ids = lambda q: {p['id'] for p in self.client.get(f'/api/personnel/{q}').data}  # noqa: E731
        self.assertEqual((ids('?past=1'), ids('')), ({self.tech.pk, gone.pk}, {self.tech.pk}))
        self.add(personnel=[gone.pk])

    def test_counts_in_totals_but_not_in_average_times(self):
        today = timezone.localdate().isoformat()
        self.add(date_received=today, date_performed=today, date_returned=today)
        self.client.force_login(self.admin)
        r = self.client.get('/api/dashboard/').data
        self.assertEqual((r['waiting_time']['requests'], r['waiting_time']['minutes']), (0, None))
        self.assertEqual(r['funnel']['month'], {'encoded': 1, 'assigned': 1, 'in_progress': 1, 'completed': 1})
        self.assertEqual((r['completed_this_month'], r['performance']['month']['avg_hours']), (1, None))
        totals = self.client.get('/api/reports/').data['totals']
        self.assertEqual((totals['completed'], totals['avg_active_hours'], totals['avg_assignment_wait_hours']), (1, None, None))
        self.assertEqual(self.client.get('/api/reports/export/').status_code, 200)
        self.client.force_login(self.tech)
        mine = self.client.get('/api/dashboard/').data['mine']['periods']['month']
        self.assertEqual((mine['completed'], mine['avg_total'], mine['jobs']), (1, None, []))
        days = self.client.get(f'/api/reports/accomplishment/?month={today[:7]}').data['days']
        self.assertIn('Replaced fuser', days[0]['lines'][0])


class EditRequestTests(Base):
    def test_edit_logs_changes(self):
        data = self.create()
        self.client.force_login(self.admin)
        r = self.client.patch(f"/api/requests/{data['id']}/", {'client_name': 'Juan D. Cruz', 'status': 'COMPLETED'})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['status'], Status.FOR_ASSIGNMENT)
        self.assertEqual(ActivityLog.objects.get(action='REQUEST_UPDATED').details, {'client_name': ['Juan Dela Cruz', 'Juan D. Cruz']})

    def test_closed_request_cannot_be_edited(self):
        data = self.create()
        JobRequest.objects.filter(pk=data['id']).update(status=Status.CANCELLED)
        self.assertEqual(self.client.patch(f"/api/requests/{data['id']}/", {'client_name': 'X'}).status_code, 409)

    def test_it_personnel_cannot_edit(self):
        data = self.create()
        self.client.force_login(self.tech)
        self.assertEqual(self.client.patch(f"/api/requests/{data['id']}/", {'client_name': 'X'}).status_code, 403)


class QueueSectionTests(Base):
    def test_disapproved_requests_are_not_finished(self):
        job = self.create()['id']
        JobRequest.objects.filter(pk=job).update(status=Status.DISAPPROVED, closed_at=timezone.now())
        self.client.force_login(self.admin)
        r = self.client.get('/api/requests/?section=finished').data
        self.assertEqual((r['results'], r['sections']['finished'], r['sections']['all']), ([], 0, 1))

    def test_sections_are_first_come_first_served_and_finished_requests_move_out(self):
        first, second, third, fourth = (self.create(client_name=n)['id'] for n in ('First', 'Second', 'Third', 'Fourth'))
        JobRequest.objects.filter(pk=second).update(status=Status.CANCELLED, closed_at=timezone.now())
        JobRequest.objects.filter(pk=third).update(status=Status.ASSIGNED)
        JobRequest.objects.filter(pk=fourth).update(status=Status.IN_PROGRESS)
        self.client.force_login(self.admin)
        ids = lambda section: [x['id'] for x in self.client.get(f'/api/requests/?section={section}').data['results']]  # noqa: E731
        self.assertEqual(ids('assignment'), [first])
        self.assertEqual(ids('assigned'), [third])
        self.assertEqual(ids('in_progress'), [fourth])
        self.assertEqual(ids('finished'), [second])
        self.assertEqual(ids('all'), [fourth, third, second, first])
        r = self.client.get('/api/requests/?section=assigned').data
        self.assertEqual(r['sections'], {'all': 4, 'assignment': 1, 'assigned': 1, 'in_progress': 1, 'recommendation': 0, 'finished': 1})
        self.assertEqual(self.client.get('/api/requests/?section=assigned&search=Third').data['sections'],
                         {'all': 1, 'assignment': 0, 'assigned': 1, 'in_progress': 0, 'recommendation': 0, 'finished': 0})
        r = self.client.get('/api/requests/?section=all&status=ASSIGNED,IN_PROGRESS').data
        self.assertEqual([x['id'] for x in r['results']], [fourth, third])
        self.assertEqual(r['sections']['all'], 4)  # status narrows the list, not the counts


class ListRequestTests(Base):
    def test_search_and_filters(self):
        self.create(client_name='Maria Santos', serial_no='ABC-123')
        other = Department.objects.create(name='Library', code='LIB')
        self.create(department=other.pk)
        self.client.force_login(self.admin)
        get = lambda q: [r['client_name'] for r in self.client.get(f'/api/requests/?{q}').data['results']]  # noqa: E731
        self.assertEqual(get('search=abc-1'), ['Maria Santos'])
        self.assertEqual(get('search=ICT'), ['Juan Dela Cruz', 'Maria Santos'])
        self.assertEqual(get(f'department={other.pk}'), ['Juan Dela Cruz'])
        self.assertEqual(get(f'department={self.dept.pk}'), ['Maria Santos'])
        self.assertEqual(get('status=FOR_ASSIGNMENT,ASSIGNED'), ['Juan Dela Cruz', 'Maria Santos'])
        self.assertEqual(get('status=COMPLETED'), [])
        today = date.today().isoformat()
        self.assertEqual(len(get(f'date_from={today}&date_to={today}')), 2)
        self.assertEqual(self.client.get('/api/requests/?department=abc').status_code, 400)
        self.assertEqual(self.client.get('/api/requests/?date_from=nope').status_code, 400)

    def test_it_personnel_see_no_unassigned_requests(self):
        self.create()
        self.client.force_login(self.tech)
        self.assertEqual(self.client.get('/api/requests/').data['count'], 0)


class LookupTests(Base):
    def test_everyone_reads_admin_writes_no_delete(self):
        self.client.force_login(self.tech)
        self.assertEqual(self.client.get('/api/departments/').status_code, 200)
        self.assertEqual(self.client.post('/api/departments/', {'name': 'X', 'code': 'X'}).status_code, 403)
        self.client.force_login(self.admin)
        r = self.client.post('/api/departments/', {'name': 'Accounting', 'code': 'ACC'})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(self.client.delete(f"/api/departments/{r.data['id']}/").status_code, 405)
        self.client.patch(f"/api/departments/{r.data['id']}/", {'is_active': False})
        names = [d['name'] for d in self.client.get('/api/departments/?active=1').data]
        self.assertNotIn('Accounting', names)
        self.assertEqual(ActivityLog.objects.get(action='DEPARTMENT_UPDATED').details, {'is_active': [True, False]})
        self.assertIn('name', self.client.post('/api/categories/', {'name': 'PC Repair'}).data)  # unique


class BoardTests(Base):
    def test_link_lists_this_servers_network_addresses(self):
        # A link copied on the server itself (localhost) needs the address other PCs use.
        self.client.force_login(self.desk)
        ips = ('PC', [], ['127.0.0.1', '169.254.3.4', '192.168.100.174', '10.50.11.70'])
        with mock.patch('apps.job_requests.views.socket.gethostbyname_ex', return_value=ips):
            self.assertEqual(self.client.get('/api/board/link/').data['addresses'], ['192.168.100.174', '10.50.11.70'])
        with mock.patch('apps.job_requests.views.socket.gethostbyname_ex', side_effect=OSError):
            self.assertEqual(self.client.get('/api/board/link/').data['addresses'], [])  # no network: no addresses

    def test_board_needs_staff_login_or_the_current_link(self):
        job = self.create()['id']
        JobRequest.objects.filter(pk=job).update(status=Status.ASSIGNED)
        self.client.logout()
        self.assertEqual(self.client.get('/api/board/').status_code, 403)
        self.assertEqual(self.client.get('/api/board/?key=').status_code, 403)  # no link made yet
        self.client.force_login(self.tech)
        self.assertEqual(self.client.get('/api/board/').status_code, 403)
        self.assertEqual(self.client.get('/api/board/link/').status_code, 403)

        self.client.force_login(self.desk)
        self.assertEqual(self.client.get('/api/board/').data['assigned']['count'], 1)
        key = self.client.get('/api/board/link/').data['key']
        self.assertEqual(self.client.get('/api/board/link/').data['pcs'], 0)  # no screen open yet
        self.assertEqual(self.client.get('/api/board/link/').data['key'], key)  # stays the same

        self.client.logout()
        r = self.client.get(f'/api/board/?key={key}').data
        self.assertEqual((r['assigned']['count'], r['in_progress']['count']), (1, 0))
        self.assertNotIn('description', r['assigned']['results'][0])  # only what the wall shows
        self.assertEqual(self.client.get('/api/board/?key=wrong').status_code, 403)

        self.client.force_login(self.tech)
        self.assertEqual(self.client.post('/api/board/link/').status_code, 403)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.post('/api/board/link/').status_code, 200)
        self.client.force_login(self.desk)
        new = self.client.post('/api/board/link/').data['key']
        self.assertNotEqual(new, key)
        self.assertNotIn(key, str(ActivityLog.objects.values_list('details', flat=True)))  # never logged
        self.client.logout()
        self.assertEqual(self.client.get(f'/api/board/?key={key}').status_code, 403)  # the old link stops working
        self.client.force_login(self.desk)
        self.assertEqual(self.client.get(f'/api/board/?key={key}').status_code, 403)  # even in a logged-in browser
        self.client.logout()
        self.assertEqual(self.client.get(f'/api/board/?key={new}').status_code, 200)
