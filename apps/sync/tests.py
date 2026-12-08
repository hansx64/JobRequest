import urllib.error
from unittest import mock

from django.test import TestCase, override_settings

from .client import run_sync
from .models import SyncLog

URL, KEY = 'https://mother.example/api/ingest', 'k'
no_sleep = lambda s: None  # noqa: E731


class SyncTests(TestCase):
    def test_not_configured_or_no_payload_is_skipped_and_logged(self):
        log = run_sync(no_sleep)
        self.assertEqual((log.status, log.attempts), ('SKIPPED', 0))
        self.assertIn('not set', log.error)
        with override_settings(MOTHER_DASHBOARD_URL='http://plain.example', MOTHER_DASHBOARD_API_KEY=KEY):
            self.assertIn('https', run_sync(no_sleep).error)
        with override_settings(MOTHER_DASHBOARD_URL=URL, MOTHER_DASHBOARD_API_KEY=KEY):
            self.assertIn('not been decided', run_sync(no_sleep).error)
        self.assertEqual(SyncLog.objects.count(), 3)

    @override_settings(MOTHER_DASHBOARD_URL=URL, MOTHER_DASHBOARD_API_KEY=KEY)
    @mock.patch('apps.sync.client.build_payload', return_value={'x': 1})
    def test_retries_server_errors_then_succeeds(self, _):
        err = urllib.error.HTTPError(URL, 503, 'Busy', {}, None)
        with mock.patch('apps.sync.client.post_json', side_effect=[err, urllib.error.URLError('down'), 200]) as post:
            log = run_sync(no_sleep)
        self.assertEqual((log.status, log.attempts, log.response_code, log.error), ('SUCCESS', 3, 200, ''))
        self.assertEqual(post.call_args.args, (URL, KEY, {'x': 1}))

    @override_settings(MOTHER_DASHBOARD_URL=URL, MOTHER_DASHBOARD_API_KEY=KEY)
    @mock.patch('apps.sync.client.build_payload', return_value={})
    def test_client_errors_stop_and_failures_are_logged(self, _):
        with mock.patch('apps.sync.client.post_json', side_effect=urllib.error.HTTPError(URL, 401, 'Bad key', {}, None)):
            log = run_sync(no_sleep)
        self.assertEqual((log.status, log.attempts, log.response_code), ('FAILED', 1, 401))
        with mock.patch('apps.sync.client.post_json', side_effect=urllib.error.URLError('down')):
            log = run_sync(no_sleep)
        self.assertEqual((log.status, log.attempts), ('FAILED', 4))
