from apps.audit.models import ActivityLog

from .models import PrintLog, Status
from .test_workflow import WorkflowBase

S = Status


class PrintingTests(WorkflowBase):
    def test_print_is_logged_and_start_job_starts_it(self):
        self.assertEqual(self.post(self.desk, 'print').status_code, 409)  # no IT personnel yet
        self.ok(self.desk, 'assign', {'personnel': [self.tech.pk]})
        data = self.ok(self.desk, 'print')
        self.assertEqual(data['status'], S.ASSIGNED)  # printing alone doesn't start it
        self.assertIsNone(data['assignments'][0]['released_at'])
        self.assertIn('start', data['actions'])
        data = self.ok(self.desk, 'print')  # reprint: logged, still waiting for the hand-off
        self.assertEqual(data['status'], S.ASSIGNED)
        self.assertEqual(self.post(self.tech, 'start').status_code, 403)
        self.assertEqual(self.post(self.admin, 'start').status_code, 403)
        data = self.ok(self.desk, 'start')
        self.assertEqual(data['status'], S.IN_PROGRESS)
        self.assertIsNotNone(data['assignments'][0]['released_at'])
        self.assertEqual(self.post(self.desk, 'start').status_code, 409)  # already started
        self.assertEqual([p['cycle_no'] for p in data['print_logs']], [1, 1])
        self.assertEqual(list(ActivityLog.objects.filter(action__startswith='JOB_ORDER').order_by('id')
                              .values_list('action', flat=True)),
                         ['JOB_ORDER_PRINTED', 'JOB_ORDER_REPRINTED'])
        self.assertEqual(self.post(self.tech, 'print').status_code, 403)
        self.assertEqual(self.post(self.admin, 'print').status_code, 403)

    def test_form_services_are_the_active_categories(self):
        from .models import RequestCategory
        self.assertTrue(RequestCategory.objects.filter(name='PC Repair', is_active=True).exists())
        self.assertFalse(RequestCategory.objects.get(name='Other').is_active)

    def test_personnel_change_after_print_asks_for_reprint(self):
        self.to(S.ASSIGNED)
        self.assertFalse(self.ok(self.desk, 'set-personnel', {'personnel': [self.tech2.pk]})['needs_reprint'])
        self.ok(self.desk, 'print')
        self.assertTrue(self.ok(self.desk, 'set-personnel', {'personnel': [self.tech.pk]})['needs_reprint'])
        self.assertEqual(PrintLog.objects.count(), 1)

class SettingsTests(WorkflowBase):
    def test_settings_read_by_all_written_by_admin(self):
        self.client.force_login(self.tech)
        self.assertEqual(self.client.get('/api/settings/').data['office_name'], 'ICT Office')
        self.assertEqual(self.client.patch('/api/settings/', {'office_name': 'X'}).status_code, 403)
        self.client.force_login(self.admin)
        r = self.client.patch('/api/settings/', {'office_name': ' MIS Office ', 'organization_name': 'State University'})
        self.assertEqual((r.data['office_name'], r.data['organization_name']), ('MIS Office', 'State University'))
        self.assertEqual(ActivityLog.objects.get(action='SETTINGS_UPDATED').details['office_name'], ['ICT Office', 'MIS Office'])
        self.assertEqual(self.client.patch('/api/settings/', {'secret_key': 'x'}).status_code, 400)
        self.assertEqual(self.client.patch('/api/settings/', ['office_name'], format='json').status_code, 400)

    def test_ict_director_defaults_to_the_admin(self):
        self.client.force_login(self.desk)
        self.assertEqual(self.client.get('/api/settings/').data['ict_director_name'], self.admin.full_name)
        self.client.force_login(self.admin)
        self.client.patch('/api/settings/', {'ict_director_name': 'Dr. Ana B. Cruz'})
        self.assertEqual(self.client.get('/api/settings/').data['ict_director_name'], 'Dr. Ana B. Cruz')  # typed name wins
        self.client.patch('/api/settings/', {'ict_director_name': ''})
        self.assertEqual(self.client.get('/api/settings/').data['ict_director_name'], self.admin.full_name)
