from django.core.cache import cache
from rest_framework.test import APIClient, APITestCase

from apps.audit.models import ActivityLog

from .models import Role, User

PW = 'Str0ng-pass-123'


def make_user(username, role, **kw):
    return User.objects.create_user(username=username, password=PW, full_name=username.title(), role=role, **kw)


class AuthTests(APITestCase):
    def setUp(self):
        cache.clear()  # login throttle counts live in the cache
        self.user = make_user('desk', Role.FRONT_DESK)

    def test_login_me_logout(self):
        r = self.client.post('/api/auth/login/', {'username': 'desk', 'password': PW})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['role'], Role.FRONT_DESK)
        self.assertNotIn('password', r.data)
        self.assertEqual(self.client.get('/api/auth/me/').data['username'], 'desk')
        self.assertEqual(self.client.post('/api/auth/logout/').status_code, 204)
        self.assertEqual(self.client.get('/api/auth/me/').status_code, 403)
        self.assertEqual(list(ActivityLog.objects.values_list('action', flat=True).order_by('id')), ['LOGIN', 'LOGOUT'])

    def test_wrong_password_rejected_and_logged(self):
        r = self.client.post('/api/auth/login/', {'username': 'desk', 'password': 'nope'})
        self.assertEqual(r.status_code, 400)
        self.assertTrue(ActivityLog.objects.filter(action='LOGIN_FAILED', details__username='desk').exists())

    def test_login_attempts_are_throttled(self):
        for _ in range(10):
            self.client.post('/api/auth/login/', {'username': 'desk', 'password': 'nope'})
        self.assertEqual(self.client.post('/api/auth/login/', {'username': 'desk', 'password': PW}).status_code, 429)

    def test_inactive_user_cannot_login(self):
        self.user.is_active = False
        self.user.save()
        self.assertEqual(self.client.post('/api/auth/login/', {'username': 'desk', 'password': PW}).status_code, 400)

    def test_login_requires_csrf(self):
        client = APIClient(enforce_csrf_checks=True)
        self.assertEqual(client.post('/api/auth/login/', {'username': 'desk', 'password': PW}).status_code, 403)
        client.get('/api/auth/csrf/')
        token = client.cookies['csrftoken'].value
        r = client.post('/api/auth/login/', {'username': 'desk', 'password': PW}, HTTP_X_CSRFTOKEN=token)
        self.assertEqual(r.status_code, 200)

    def test_change_own_password(self):
        self.client.force_login(self.user)
        bad = self.client.post('/api/auth/password/', {'current_password': 'wrong', 'new_password': 'An0ther-pass-456'})
        self.assertEqual(bad.status_code, 400)
        weak = self.client.post('/api/auth/password/', {'current_password': PW, 'new_password': '123'})
        self.assertEqual(weak.status_code, 400)
        ok = self.client.post('/api/auth/password/', {'current_password': PW, 'new_password': 'An0ther-pass-456'})
        self.assertEqual(ok.status_code, 204)
        self.assertEqual(self.client.get('/api/auth/me/').status_code, 200)  # session survives
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('An0ther-pass-456'))

    def test_createsuperuser_is_admin(self):
        self.assertEqual(User.objects.create_superuser('root', password=PW, first_name='Root', last_name='Admin').role, Role.ADMIN)


class UserManagementTests(APITestCase):
    def setUp(self):
        self.admin = make_user('admin', Role.ADMIN)
        self.desk = make_user('desk', Role.FRONT_DESK)
        self.tech = make_user('tech', Role.IT_PERSONNEL)
        self.client.force_login(self.admin)

    def test_only_admin_can_manage_users(self):
        for user in (self.desk, self.tech):
            self.client.force_login(user)
            self.assertEqual(self.client.get('/api/users/').status_code, 403)
            self.assertEqual(self.client.post('/api/users/', {}).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get('/api/users/').status_code, 403)

    def test_create_user(self):
        r = self.client.post('/api/users/', {'username': 'new', 'first_name': 'Ana', 'middle_name': 'B.', 'last_name': 'Cruz', 'role': Role.IT_PERSONNEL,
                                             'password': PW, 'position': 'Technician'})
        self.assertEqual(r.status_code, 201, r.data)
        user = User.objects.get(username='new')
        self.assertTrue(user.check_password(PW))
        self.assertEqual((r.data['full_name'], user.full_name), ('Ana B. Cruz', 'Ana B. Cruz'))  # built from the parts
        r = self.client.patch(f'/api/users/{user.pk}/', {'middle_name': ''})
        self.assertEqual(r.data['full_name'], 'Ana Cruz')
        self.assertTrue(ActivityLog.objects.filter(action='USER_CREATED', actor=self.admin).exists())

    def test_create_validation(self):
        base = {'username': 'new', 'first_name': 'New', 'last_name': 'Person', 'role': Role.FRONT_DESK}
        self.assertIn('password', self.client.post('/api/users/', base).data)
        self.assertIn('password', self.client.post('/api/users/', {**base, 'password': '123'}).data)
        self.assertIn('role', self.client.post('/api/users/', {**base, 'password': PW, 'role': 'BOSS'}).data)
        self.assertEqual({'first_name', 'last_name'} - set(self.client.post('/api/users/', {'username': 'x', 'role': Role.FRONT_DESK, 'password': PW}).data), set())
        self.assertIn('username', self.client.post('/api/users/', {**base, 'username': 'desk', 'password': PW}).data)

    def test_edit_deactivate_and_reset_password(self):
        r = self.client.patch(f'/api/users/{self.desk.pk}/', {'is_active': False, 'password': 'Res3t-pass-789'})
        self.assertEqual(r.status_code, 200, r.data)
        self.desk.refresh_from_db()
        self.assertFalse(self.desk.is_active)
        self.assertTrue(self.desk.check_password('Res3t-pass-789'))
        log = ActivityLog.objects.get(action='USER_UPDATED')
        self.assertEqual(log.details, {'is_active': [True, False], 'password': 'reset'})

    def test_no_delete(self):
        self.assertEqual(self.client.delete(f'/api/users/{self.desk.pk}/').status_code, 405)
        self.assertTrue(User.objects.filter(pk=self.desk.pk).exists())

    def test_admin_cannot_lock_self_out(self):
        url = f'/api/users/{self.admin.pk}/'
        self.assertEqual(self.client.patch(url, {'is_active': False}).status_code, 400)
        self.assertEqual(self.client.patch(url, {'role': Role.FRONT_DESK}).status_code, 400)
        self.assertEqual(self.client.patch(url, {'position': 'Head'}).status_code, 200)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)
        self.assertEqual(self.admin.role, Role.ADMIN)


class RolesRequiredTests(APITestCase):
    def test_inactive_session_user_is_rejected(self):
        admin = make_user('admin', Role.ADMIN)
        self.client.force_login(admin)
        User.objects.filter(pk=admin.pk).update(is_active=False)
        self.assertEqual(self.client.get('/api/users/').status_code, 403)
