from datetime import date, timedelta

from apps.audit.models import ActivityLog

from .models import OPEN_STATUSES, AssignmentPersonnel, JobRequest, Status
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
            (S.APPROVED, self.admin, 'approve', {}),
            (S.ASSIGNED, self.desk, 'assign', {'personnel': [self.tech.pk]}),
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
        self.ok(self.admin, 'approve', {'remarks': 'Go'})
        self.ok(self.desk, 'assign', {'personnel': [self.tech.pk, self.tech2.pk, self.tech.pk]})
        self.ok(self.desk, 'encode-result', {**RESULT, 'outcome': 'FOR_RECOMMENDATION', 'recommendation': 'New fuser'})
        data = self.ok(self.desk, 'resume', {'personnel': [self.tech2.pk], 'part_available_at': TODAY})
        self.assertEqual([a['cycle_no'] for a in data['assignments']], [1, 2])
        self.assertEqual(len(data['assignments'][0]['personnel']), 2)  # duplicate dropped
        self.assertEqual(data['assignments'][1]['part_available_at'], TODAY)
        data = self.ok(self.desk, 'encode-result', {**RESULT, 'outcome': 'COMPLETED'})
        self.assertEqual(data['status'], S.COMPLETED)
        self.assertIsNotNone(data['closed_at'])
        self.assertEqual(data['approval']['decision'], 'APPROVED')
        self.assertEqual(data['assignments'][1]['result']['outcome'], 'COMPLETED')
        self.assertEqual([h['to_status'] for h in data['history']], [
            S.PENDING_APPROVAL, S.APPROVED, S.ASSIGNED, S.FOR_RECOMMENDATION, S.ASSIGNED, S.COMPLETED])
        self.assertEqual(ActivityLog.objects.filter(action='STATUS_CHANGED').count(), 5)
        self.assertEqual(data['actions'], ['print_job_order', 'upload_attachment'])  # final: no status actions

    def test_disapprove_requires_reason_and_is_final(self):
        self.assertIn('reason', self.post(self.admin, 'disapprove', {'reason': '  '}).data)
        data = self.ok(self.admin, 'disapprove', {'reason': 'Not ICT work'})
        self.assertEqual((data['status'], data['approval']['remarks']), (S.DISAPPROVED, 'Not ICT work'))
        self.assertEqual(self.post(self.admin, 'approve').status_code, 409)

    def test_close_unresolved(self):
        self.to(S.FOR_RECOMMENDATION)
        self.assertIn('reason', self.post(self.admin, 'close-unresolved', {'reason': ''}).data)
        data = self.ok(self.admin, 'close-unresolved', {'reason': 'Part denied'})
        self.assertEqual((data['status'], data['history'][-1]['remarks']), (S.CLOSED_UNRESOLVED, 'Part denied'))

    def test_cancel_from_every_open_status(self):
        for status in [S.PENDING_APPROVAL, S.APPROVED, S.ASSIGNED, S.FOR_RECOMMENDATION]:
            self.job = self.create()['id']
            self.to(status)
            self.assertIn('reason', self.post(self.admin, 'cancel', {}).data)
            self.assertEqual(self.ok(self.admin, 'cancel', {'reason': 'Client withdrew'})['status'], S.CANCELLED)


class RuleTests(WorkflowBase):
    ACTIONS = {  # url, user, valid input
        'approve': ('approve', 'admin', {}),
        'disapprove': ('disapprove', 'admin', {'reason': 'x'}),
        'assign': ('assign', 'desk', {'personnel': ['tech']}),
        'encode_result': ('encode-result', 'desk', {**RESULT, 'outcome': 'COMPLETED'}),
        'resume': ('resume', 'desk', {'personnel': ['tech'], 'part_available_at': TODAY}),
        'close_unresolved': ('close-unresolved', 'admin', {'reason': 'x'}),
        'cancel': ('cancel', 'admin', {'reason': 'x'}),
        'set_personnel': ('set-personnel', 'desk', {'personnel': ['tech']}),
    }

    def data_for(self, data):
        return {k: [self.tech.pk] if v == ['tech'] else v for k, v in data.items()}

    def test_every_action_is_refused_from_every_other_status(self):
        reachable = [S.PENDING_APPROVAL, S.APPROVED, S.ASSIGNED, S.FOR_RECOMMENDATION]
        for status in reachable + [S.CANCELLED]:
            self.job = self.create()['id']
            self.to(status if status != S.CANCELLED else S.PENDING_APPROVAL)
            if status == S.CANCELLED:
                self.ok(self.admin, 'cancel', {'reason': 'x'})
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
        self.assertEqual(self.status(), S.PENDING_APPROVAL)

    def test_rules_match_design_table(self):
        self.assertEqual(RULES['cancel'][0], OPEN_STATUSES)
        self.assertEqual({a for a, (_, roles) in RULES.items() if roles == {Role.ADMIN}},
                         {'approve', 'disapprove', 'close_unresolved', 'cancel'})


class ValidationTests(WorkflowBase):
    def test_assign_needs_active_it_personnel(self):
        self.to(S.APPROVED)
        self.assertIn('personnel', self.post(self.desk, 'assign', {'personnel': []}).data)
        self.assertIn('personnel', self.post(self.desk, 'assign', {'personnel': [self.desk.pk]}).data)
        self.tech.is_active = False
        self.tech.save()
        self.assertIn('personnel', self.post(self.desk, 'assign', {'personnel': [self.tech.pk]}).data)
        self.assertEqual(self.status(), S.APPROVED)

    def test_result_validation(self):
        self.to(S.ASSIGNED)
        r = self.post(self.desk, 'encode-result', {**RESULT, 'outcome': 'FOR_RECOMMENDATION'})
        self.assertIn('recommendation', r.data)
        future = (date.today() + timedelta(days=1)).isoformat()
        self.assertIn('date_performed', self.post(self.desk, 'encode-result',
                                                  {**RESULT, 'outcome': 'COMPLETED', 'date_performed': future}).data)
        earlier = (date.today() - timedelta(days=2)).isoformat()
        r = self.post(self.desk, 'encode-result', {**RESULT, 'outcome': 'COMPLETED', 'date_returned': earlier})
        self.assertIn('date_returned', r.data)
        self.assertIn('work_performed', self.post(self.desk, 'encode-result', {'outcome': 'COMPLETED'}).data)
        self.assertEqual(self.status(), S.ASSIGNED)

    def test_older_in_progress_request_can_still_be_updated(self):
        self.to(S.ASSIGNED)
        JobRequest.objects.filter(pk=self.job).update(status=S.IN_PROGRESS)  # released before T5 was dropped
        self.assertEqual(self.ok(self.desk, 'encode-result', {**RESULT, 'outcome': 'COMPLETED'})['status'], S.COMPLETED)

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

    def test_personnel_picker(self):
        self.client.force_login(self.desk)
        self.assertEqual([p['full_name'] for p in self.client.get('/api/personnel/').data], ['Tech', 'Tech2'])
        self.client.force_login(self.tech)
        self.assertEqual(self.client.get('/api/personnel/').status_code, 403)
