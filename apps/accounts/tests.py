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

    def test_password_change_guesses_are_limited_and_logged(self):
        self.client.force_authenticate(self.user)
        codes = [self.client.post('/api/auth/password/', {'current_password': 'nope', 'new_password': 'An0ther-pass-456'})
                 .status_code for _ in range(11)]
        self.assertEqual(codes, [400] * 10 + [429])
        self.assertEqual(ActivityLog.objects.filter(action='PASSWORD_CHANGE_FAILED').count(), 10)

    def test_oversized_username_is_refused_and_not_logged(self):
        self.assertEqual(self.client.post('/api/auth/login/', {'username': 'x' * 151, 'password': PW}).status_code, 400)
        self.assertFalse(ActivityLog.objects.exists())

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


class BoardLinkRevokeTests(APITestCase):
    def test_link_is_replaced_when_staff_who_knew_it_leave(self):
        from apps.job_requests.models import SystemSetting
        self.client.force_authenticate(make_user('boss', Role.ADMIN))
        desk, tech = make_user('desk', Role.FRONT_DESK), make_user('tech', Role.IT_PERSONNEL)
        SystemSetting.objects.create(key='board_key', value='old')
        key = lambda: SystemSetting.objects.get(key='board_key').value  # noqa: E731
        self.client.patch(f'/api/users/{desk.pk}/', {'position': 'Clerk'})
        self.client.patch(f'/api/users/{tech.pk}/', {'is_active': False})
        self.assertEqual(key(), 'old')
        self.client.patch(f'/api/users/{desk.pk}/', {'is_active': False})
        self.assertNotEqual(key(), 'old')
        self.assertTrue(ActivityLog.objects.filter(action='BOARD_LINK_REPLACED').exists())


class RolesRequiredTests(APITestCase):
    def test_inactive_session_user_is_rejected(self):
        admin = make_user('admin', Role.ADMIN)
        self.client.force_login(admin)
        User.objects.filter(pk=admin.pk).update(is_active=False)
        self.assertEqual(self.client.get('/api/users/').status_code, 403)


class OneDeviceTests(APITestCase):
    """One login per account: a second device signs in only if the first one is closed or agrees to hand over."""
    def setUp(self):
        from .views import OPEN_APPS
        cache.clear()
        OPEN_APPS.clear()
        self.open_apps = OPEN_APPS
        self.user = make_user('desk', Role.FRONT_DESK)
        self.a, self.b = APIClient(), APIClient()
        self.assertEqual(self.a.post('/api/auth/login/', {'username': 'desk', 'password': PW}).status_code, 200)

    def actions(self):
        return list(ActivityLog.objects.values_list('action', flat=True).order_by('id'))

    def try_b(self):
        self.open_apps[self.user.pk] = 1  # A has the app open (its live connection)
        r = self.b.post('/api/auth/login/', {'username': 'desk', 'password': PW})
        self.assertEqual(r.status_code, 409)
        self.assertEqual(self.b.post('/api/auth/login/transfer/', {'token': r.data['transfer']}).status_code, 202)
        return r.data['transfer']

    def shown(self):
        return self.a.get('/api/auth/transfer/').data['request']['id']

    def test_answer_only_counts_for_the_request_shown(self):
        self.try_b()
        shown = self.shown()
        token = self.try_b()  # a newer request replaced the one on screen
        r = self.a.post('/api/auth/transfer/', {'approve': True, 'id': shown}, format='json')
        self.assertEqual(r.status_code, 409)
        self.assertEqual(self.b.post('/api/auth/login/transfer/', {'token': token}).status_code, 202)  # still waiting

    def test_cancelled_request_is_gone(self):
        token = self.try_b()
        self.assertEqual(self.b.post('/api/auth/login/transfer/', {'token': token, 'cancel': True}, format='json').status_code, 204)
        self.assertIsNone(self.a.get('/api/auth/transfer/').data['request'])
        self.assertEqual(self.b.post('/api/auth/login/transfer/', {'token': token}).status_code, 410)
        self.assertEqual(self.actions()[-1], 'LOGIN_TRANSFER_CANCELLED')

    def test_password_reset_ends_an_approved_move(self):
        token = self.try_b()
        self.a.post('/api/auth/transfer/', {'approve': True, 'id': self.shown()}, format='json')
        self.client.force_authenticate(make_user('boss', Role.ADMIN))
        self.client.patch(f'/api/users/{self.user.pk}/', {'password': 'An0ther-pass-456'}, format='json')
        self.assertEqual(self.b.post('/api/auth/login/transfer/', {'token': token}).status_code, 410)
        self.assertEqual(self.b.get('/api/auth/me/').status_code, 403)

    def test_still_asks_after_a_password_change(self):
        self.a.post('/api/auth/password/', {'current_password': PW, 'new_password': 'An0ther-pass-456'})
        self.open_apps[self.user.pk] = 1
        r = self.b.post('/api/auth/login/', {'username': 'desk', 'password': 'An0ther-pass-456'})
        self.assertEqual(r.status_code, 409)

    def test_parallel_logins_leave_one(self):
        from unittest import mock
        stale = User.objects.get(pk=self.user.pk)
        stale.session_key = ''  # read before A's sign-in finished
        with mock.patch('apps.accounts.views.authenticate', return_value=stale):
            self.assertEqual(self.b.post('/api/auth/login/', {'username': 'desk', 'password': PW}).status_code, 200)
        self.assertEqual(self.a.get('/api/auth/me/').status_code, 403)
        self.assertEqual(self.b.get('/api/auth/me/').status_code, 200)

    def test_another_account_signs_in_on_the_same_browser(self):
        admin = make_user('boss', Role.ADMIN)
        self.assertEqual(self.a.post('/api/auth/login/', {'username': 'boss', 'password': PW}).status_code, 200)
        self.assertEqual(self.a.get('/api/auth/me/').data['username'], 'boss')
        admin.refresh_from_db()
        self.assertEqual(admin.session_key, self.a.session.session_key)

    def test_app_closed_second_login_ends_first(self):
        self.assertEqual(self.b.post('/api/auth/login/', {'username': 'desk', 'password': PW}).status_code, 200)
        self.assertEqual(self.a.get('/api/auth/me/').status_code, 403)
        self.assertEqual(self.b.get('/api/auth/me/').status_code, 200)
        self.assertTrue(ActivityLog.objects.filter(action='LOGIN').latest('id').details['ended_other_login'])

    def test_first_device_moves_login(self):
        token = self.try_b()
        self.assertIsNotNone(self.a.get('/api/auth/transfer/').data['request']['ip'])
        self.assertEqual(self.a.post('/api/auth/transfer/', {'approve': True, 'id': self.shown()}, format='json').data, {'moved': True})
        self.assertEqual(self.a.get('/api/auth/me/').status_code, 403)
        self.assertEqual(self.b.post('/api/auth/login/transfer/', {'token': token}).status_code, 200)
        self.assertEqual(self.b.get('/api/auth/me/').status_code, 200)
        self.assertEqual(self.b.post('/api/auth/login/transfer/', {'token': token}).status_code, 410)  # used once
        self.assertEqual(self.actions(), ['LOGIN', 'LOGIN_TRANSFER_REQUESTED', 'LOGIN_TRANSFER_APPROVED', 'LOGIN'])
        self.assertTrue(ActivityLog.objects.latest('id').details['transferred_from_other_device'])

    def test_first_device_keeps_login(self):
        token = self.try_b()
        self.assertEqual(self.a.post('/api/auth/transfer/', {'approve': False, 'id': self.shown()}, format='json').status_code, 200)
        self.assertEqual(self.b.post('/api/auth/login/transfer/', {'token': token}).status_code, 403)
        self.assertEqual(self.a.get('/api/auth/me/').status_code, 200)
        self.assertEqual(self.b.get('/api/auth/me/').status_code, 403)
        self.assertEqual(self.actions()[-1], 'LOGIN_TRANSFER_DENIED')

    def test_no_answer_refuses_second_device(self):
        from unittest import mock
        import time
        token = self.try_b()
        with mock.patch('apps.accounts.views.time.time', return_value=time.time() + 61):
            self.assertIsNone(self.a.get('/api/auth/transfer/').data['request'])
            self.assertEqual(self.b.post('/api/auth/login/transfer/', {'token': token}).status_code, 410)
        self.assertEqual(self.a.get('/api/auth/me/').status_code, 200)
        self.assertEqual(self.actions()[-1], 'LOGIN_TRANSFER_EXPIRED')

    def test_password_reset_frees_the_account(self):
        self.open_apps[self.user.pk] = 1
        admin = make_user('boss', Role.ADMIN)
        self.client.force_authenticate(admin)
        self.client.patch(f'/api/users/{self.user.pk}/', {'password': 'An0ther-pass-456'}, format='json')
        self.assertEqual(self.b.post('/api/auth/login/', {'username': 'desk', 'password': 'An0ther-pass-456'}).status_code, 200)
