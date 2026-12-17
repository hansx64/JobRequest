from datetime import date, timedelta

from apps.audit.models import ActivityLog

from .models import AssignmentPersonnel, Decision, JobRequest, RequestApproval, Status
from .services import RULES
from .tests import Base, make_user, Role

S = Status
TODAY = date.today().isoformat()
RESULT = {'work_performed': 'Replaced fuser', 'technical_findings': 'Worn fuser', 'date_performed': TODAY,
          'date_returned': TODAY}


class WorkflowBase(Base):
    def setUp(self):
        super().setUp()
        self.tech2 = make_user('tech2', Role.IT_PERSONNEL)
        self.job = self.create()['id']

    def post(self, user, action, data=None):
        self.client.force_login(user)
        return self.client.post(f'/api/requests/{self.job}/{action}/', data or {})

    def ok(self, user, action, data=None):
        r = self.post(user, action, data)
        self.assertEqual(r.status_code, 200, r.data)
        return r.data

    def to(self, status):
        """Walk the request along the happy path until it reaches `status`."""
        path = [
            (S.ASSIGNED, self.desk, 'assign', {'personnel': [self.tech.pk]}),
            (S.IN_PROGRESS, self.desk, 'start', {}),
            (S.FOR_RECOMMENDATION, self.desk, 'encode-result',
             {**RESULT, 'outcome': 'FOR_RECOMMENDATION', 'recommendation': 'Request new fuser'}),
        ]
        for target, user, action, data in path:
            if JobRequest.objects.get(pk=self.job).status == status:
                return
            self.ok(user, action, data)
            if target == status:
                return

    def status(self):
        return JobRequest.objects.get(pk=self.job).status


class HappyPathTests(WorkflowBase):
    def test_full_cycle_with_pause_and_resume(self):
        self.ok(self.desk, 'assign', {'personnel': [self.tech.pk, self.tech2.pk, self.tech.pk]})
        self.ok(self.desk, 'print')
        self.ok(self.desk, 'start')
        self.ok(self.desk, 'encode-result', {**RESULT, 'outcome': 'FOR_RECOMMENDATION', 'recommendation': 'New fuser'})
        data = self.ok(self.desk, 'resume', {'personnel': [self.tech2.pk], 'part_available_at': TODAY})
        self.assertEqual([a['cycle_no'] for a in data['assignments']], [1, 2])
        self.assertEqual(len(data['assignments'][0]['personnel']), 2)  # duplicate dropped
        self.assertEqual(data['assignments'][1]['part_available_at'], TODAY)
        self.ok(self.desk, 'print')
        self.ok(self.desk, 'start')
        data = self.ok(self.desk, 'encode-result', {**RESULT, 'outcome': 'COMPLETED'})
        self.assertEqual(data['status'], S.COMPLETED)
        self.assertIsNotNone(data['closed_at'])
        self.assertIsNone(data['approval'])  # no approval step
        self.assertEqual(data['assignments'][1]['result']['outcome'], 'COMPLETED')
        self.assertEqual([h['to_status'] for h in data['history']], [
            S.FOR_ASSIGNMENT, S.ASSIGNED, S.IN_PROGRESS, S.FOR_RECOMMENDATION,
            S.ASSIGNED, S.IN_PROGRESS, S.COMPLETED])
        self.assertEqual(ActivityLog.objects.filter(action='STATUS_CHANGED').count(), 6)
        self.assertEqual(data['actions'], ['print_job_order'])  # final: no status actions

    def test_disapprove_requires_reason_and_is_final(self):
        self.assertIn('reason', self.post(self.admin, 'disapprove', {'reason': '  '}).data)
        data = self.ok(self.admin, 'disapprove', {'reason': 'Not ICT work'})
        self.assertEqual((data['status'], data['approval']['remarks']), (S.DISAPPROVED, 'Not ICT work'))
        self.assertEqual(self.post(self.desk, 'assign', {'personnel': [self.tech.pk]}).status_code, 409)
        self.assertEqual(self.post(self.admin, 'approve').status_code, 404)  # the approval step is gone

    def test_disapprove_in_progress(self):
        self.to(S.IN_PROGRESS)
        # approved before the approval step was removed: the one approval row becomes the disapproval
        RequestApproval.objects.create(job_request_id=self.job, decision=Decision.APPROVED, decided_by=self.admin,
                                       decided_at=date(2026, 1, 5))
        self.assertEqual(self.post(self.admin, 'disapprove-job', {'reason': 'x'}).status_code, 403)
        self.assertEqual(self.post(self.admin, 'disapprove', {'reason': 'x'}).status_code, 409)  # admin: only before assignment
        self.assertIn('reason', self.post(self.desk, 'disapprove-job', {'reason': ''}).data)
        data = self.ok(self.desk, 'disapprove-job', {'reason': 'Unit is not university property'})
        self.assertEqual((data['status'], data['approval']['decision'], data['approval']['remarks']),
                         (S.DISAPPROVED, Decision.DISAPPROVED, 'Unit is not university property'))
        self.assertEqual(data['actions'], [])  # final; printing needs a status with an open or finished cycle

    def test_close_unresolved(self):
        self.to(S.FOR_RECOMMENDATION)
        self.assertIn('reason', self.post(self.admin, 'close-unresolved', {'reason': ''}).data)
        data = self.ok(self.admin, 'close-unresolved', {'reason': 'Part denied'})
        self.assertEqual((data['status'], data['history'][-1]['remarks']), (S.CLOSED_UNRESOLVED, 'Part denied'))

    def test_finish_from_for_recommendation(self):
        self.to(S.FOR_RECOMMENDATION)
        self.assertIn('reason', self.post(self.desk, 'finish', {'reason': ' '}).data)
        data = self.ok(self.desk, 'finish', {'reason': 'Supplier installed the new fuser'})
        self.assertEqual((data['status'], data['history'][-1]['remarks']), (S.COMPLETED, 'Supplier installed the new fuser'))
        self.assertIsNotNone(data['closed_at'])

    def test_start_job_without_printing(self):
        self.to(S.ASSIGNED)
        self.assertEqual(self.ok(self.desk, 'start')['status'], S.IN_PROGRESS)

    def test_cancel_was_removed(self):  # the office uses Disapprove instead
        self.assertEqual(self.post(self.admin, 'cancel', {'reason': 'x'}).status_code, 404)
        self.assertEqual(self.status(), S.FOR_ASSIGNMENT)


class RuleTests(WorkflowBase):
    ACTIONS = {  # url, user, valid input
        'disapprove': ('disapprove', 'admin', {'reason': 'x'}),
        'disapprove_job': ('disapprove-job', 'desk', {'reason': 'x'}),
        'assign': ('assign', 'desk', {'personnel': ['tech']}),
        'start': ('start', 'desk', {}),
        'encode_result': ('encode-result', 'desk', {**RESULT, 'outcome': 'COMPLETED'}),
        'resume': ('resume', 'desk', {'personnel': ['tech'], 'part_available_at': TODAY}),
        'close_unresolved': ('close-unresolved', 'admin', {'reason': 'x'}),
        'finish': ('finish', 'desk', {'reason': 'x'}),
        'set_personnel': ('set-personnel', 'desk', {'personnel': ['tech']}),
    }

    def data_for(self, data):
        return {k: [self.tech.pk] if v == ['tech'] else v for k, v in data.items()}

    def test_every_action_is_refused_from_every_other_status(self):
        reachable = [S.FOR_ASSIGNMENT, S.ASSIGNED, S.IN_PROGRESS, S.FOR_RECOMMENDATION]
        for status in reachable + [S.DISAPPROVED]:
            self.job = self.create()['id']
            self.tech = make_user(f'tech-{status}', Role.IT_PERSONNEL)  # one busy technician per job
            self.to(status if status != S.DISAPPROVED else S.FOR_ASSIGNMENT)
            if status == S.DISAPPROVED:
                self.ok(self.admin, 'disapprove', {'reason': 'x'})
            for name, (url, who, data) in self.ACTIONS.items():
                if status in RULES[name][0]:
                    continue
                r = self.post(getattr(self, who), url, self.data_for(data))
                self.assertEqual(r.status_code, 409, f'{name} from {status}: {r.status_code} {r.data}')
                self.assertEqual(self.status(), status)

    def test_wrong_role_is_refused(self):
        for name, (url, who, data) in self.ACTIONS.items():
            others = [u for u in (self.admin, self.desk, self.tech) if u != getattr(self, who)]
            for user in others:
                r = self.post(user, url, self.data_for(data))
                self.assertIn(r.status_code, (403, 404), f'{name} as {user.role}')  # 404: IT can't see it
        self.assertEqual(self.status(), S.FOR_ASSIGNMENT)

    def test_rules_match_design_table(self):
        self.assertEqual({a for a, (_, roles) in RULES.items() if roles == {Role.ADMIN}},
                         {'disapprove', 'close_unresolved'})


class ValidationTests(WorkflowBase):
    def test_assign_needs_active_it_personnel(self):
        self.assertIn('personnel', self.post(self.desk, 'assign', {'personnel': []}).data)
        self.assertIn('personnel', self.post(self.desk, 'assign', {'personnel': [self.desk.pk]}).data)
        self.tech.is_active = False
        self.tech.save()
        self.assertIn('personnel', self.post(self.desk, 'assign', {'personnel': [self.tech.pk]}).data)
        self.assertEqual(self.status(), S.FOR_ASSIGNMENT)

    def test_result_validation(self):
        self.to(S.IN_PROGRESS)
        r = self.post(self.desk, 'encode-result', {**RESULT, 'outcome': 'FOR_RECOMMENDATION'})
        self.assertIn('recommendation', r.data)
        future = (date.today() + timedelta(days=1)).isoformat()
        self.assertIn('date_performed', self.post(self.desk, 'encode-result',
                                                  {**RESULT, 'outcome': 'COMPLETED', 'date_performed': future}).data)
        earlier = (date.today() - timedelta(days=2)).isoformat()
        r = self.post(self.desk, 'encode-result', {**RESULT, 'outcome': 'COMPLETED', 'date_returned': earlier})
        self.assertIn('date_returned', r.data)
        self.assertIn('work_performed', self.post(self.desk, 'encode-result', {'outcome': 'COMPLETED'}).data)
        self.assertEqual(self.status(), S.IN_PROGRESS)

    def test_resume_needs_part_date(self):
        self.to(S.FOR_RECOMMENDATION)
        self.assertIn('part_available_at', self.post(self.desk, 'resume', {'personnel': [self.tech.pk]}).data)


class PersonnelTests(WorkflowBase):
    def test_change_personnel_keeps_rows_and_logs(self):
        self.to(S.ASSIGNED)
        r = self.ok(self.desk, 'set-personnel', {'personnel': [self.tech2.pk]})
        self.assertFalse(r['needs_reprint'])
        people = {p['full_name']: p['removed_at'] for p in r['assignments'][0]['personnel']}
        self.assertIsNotNone(people['Tech'])
        self.assertIsNone(people['Tech2'])
        self.assertEqual(self.status(), S.ASSIGNED)
        self.ok(self.desk, 'print')
        r = self.ok(self.desk, 'set-personnel', {'personnel': [self.tech.pk, self.tech2.pk]})  # add back
        self.assertTrue(r['needs_reprint'])
        self.assertEqual(AssignmentPersonnel.objects.count(), 2)
        self.assertTrue(all(p['removed_at'] is None for p in r['assignments'][0]['personnel']))
        log = ActivityLog.objects.filter(action='PERSONNEL_CHANGED').order_by('id').last()
        self.assertEqual((log.details['added'], log.details['removed']), (['Tech'], []))
        self.assertIn('personnel', self.post(self.desk, 'set-personnel', {'personnel': []}).data)

    def test_it_personnel_see_only_their_jobs_read_only(self):
        other = self.create()['id']
        self.to(S.ASSIGNED)
        self.client.force_login(self.tech)
        r = self.client.get('/api/requests/')
        self.assertEqual([x['id'] for x in r.data['results']], [self.job])
        self.assertEqual(self.client.get(f'/api/requests/{other}/').status_code, 404)
        self.assertEqual(self.client.get(f'/api/requests/{self.job}/').data['actions'], [])
        self.assertEqual(self.client.patch(f'/api/requests/{self.job}/', {'client_name': 'X'}).status_code, 403)
        self.client.force_login(self.desk)
        self.client.post(f'/api/requests/{self.job}/set-personnel/', {'personnel': [self.tech2.pk]})
        self.client.force_login(self.tech)
        self.assertEqual(self.client.get('/api/requests/').data['count'], 0)  # removed: no longer theirs

    def test_reassigned_job_leaves_the_earlier_technicians_queue(self):
        self.to(S.FOR_RECOMMENDATION)  # cycle 1: tech
        self.ok(self.desk, 'resume', {'personnel': [self.tech2.pk], 'part_available_at': TODAY})  # cycle 2: tech2
        for user, expected in ((self.tech, 0), (self.tech2, 1)):
            self.client.force_login(user)
            self.assertEqual(self.client.get('/api/nav-counts/').data['requests'], expected, user)
            queue = self.client.get('/api/dashboard/').data['queues'][0]  # "Assigned to you"
            self.assertEqual((queue['count'], len(queue['items'])), (expected, expected), user)
            r = self.client.get('/api/requests/?section=assigned').data
            self.assertEqual((len(r['results']), r['sections']['assigned']), (expected, expected), user)
            self.assertEqual(r['sections']['all'], 1)  # still under All: they worked on it

    def test_list_shows_current_cycle(self):
        self.to(S.FOR_RECOMMENDATION)
        self.client.force_login(self.desk)
        self.create(client_name='Other')  # no assignment yet
        with self.assertNumQueries(10):  # a fixed number, not one per row (no N+1)
            rows = self.client.get('/api/requests/?section=all').data['results']
        latest = {r['client_name']: r['latest'] for r in rows}
        self.assertIsNone(latest['Other'])
        self.assertEqual(latest['Juan Dela Cruz']['personnel'], [self.tech.full_name])
        self.assertEqual(latest['Juan Dela Cruz']['recommendation'], 'Request new fuser')
        self.assertIsNotNone(latest['Juan Dela Cruz']['released_at'])

    def test_personnel_picker(self):
        self.client.force_login(self.desk)
        self.assertEqual([p['full_name'] for p in self.client.get('/api/personnel/').data], ['Tech', 'Tech2'])
        self.client.force_login(self.tech)
        self.assertEqual(self.client.get('/api/personnel/').status_code, 403)

    def test_busy_personnel_are_not_offered_or_accepted(self):
        names = lambda q='': [p['full_name'] for p in self.client.get(f'/api/personnel/{q}').data]
        first, self.job = self.job, self.create()['id']
        self.ok(self.desk, 'assign', {'personnel': [self.tech2.pk]})  # second job keeps tech2 busy
        self.job = first
        self.to(S.ASSIGNED)  # tech on the first job
        self.assertEqual(names(), [])
        self.assertEqual(names(f'?job={first}'), ['Tech'])  # changing this job's own people
        r = self.post(self.desk, 'set-personnel', {'personnel': [self.tech.pk, self.tech2.pk]})
        self.assertEqual(r.status_code, 400)
        self.assertIn('Tech2', str(r.data['personnel']))
        self.ok(self.desk, 'start')
        self.assertEqual(names(), [])  # in progress: still busy
        self.ok(self.desk, 'encode-result', {**RESULT, 'outcome': 'FOR_RECOMMENDATION', 'recommendation': 'Part'})
        self.assertEqual(names(), ['Tech'])  # form returned: free again
        r = self.post(self.desk, 'resume', {'personnel': [self.tech2.pk], 'part_available_at': TODAY})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.status(), S.FOR_RECOMMENDATION)
