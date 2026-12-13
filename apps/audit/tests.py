import os
import shutil
import sqlite3
import tempfile
import time
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase, TransactionTestCase, override_settings

from apps.accounts.models import Role, User

from .models import ActivityLog


class BackupTests(TransactionTestCase):
    def test_backup_copies_database_and_prunes_old_copies(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            db = tmp / 'live.sqlite3'
            con = sqlite3.connect(db)
            con.execute('create table t (x)')
            con.execute('insert into t values (42)')
            con.commit()
            out = tmp / 'backups'
            out.mkdir()
            old = out / 'db-20000101-000000.sqlite3'
            old.write_bytes(b'')
            os.utime(old, (time.time() - 40 * 86400,) * 2)

            dbs = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': str(db)}}
            with override_settings(DATABASES=dbs, BACKUP_DIR=out, BACKUP_KEEP_DAYS=30):
                call_command('backup_db', stdout=StringIO())
            con.close()

            backups = list(out.glob('db-*.sqlite3'))
            self.assertEqual(len(backups), 1)  # the 40-day-old one was pruned
            copy = sqlite3.connect(backups[0])
            self.assertEqual(copy.execute('select x from t').fetchone(), (42,))
            copy.close()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class LiveUpdateTests(TestCase):
    async def test_stream_sends_the_latest_change_and_needs_login(self):
        self.assertEqual((await self.async_client.get('/api/live/')).status_code, 403)
        user = await User.objects.acreate_user(username='desk', password='x', role=Role.FRONT_DESK)
        log = await ActivityLog.objects.acreate(action='TEST')
        await self.async_client.aforce_login(user)
        r = await self.async_client.get('/api/live/')
        self.assertEqual(r['Content-Type'], 'text/event-stream')
        stream = aiter(r.streaming_content)
        self.assertEqual(await anext(stream), f'data: {log.id}\n\n'.encode())
        await stream.aclose()

    async def test_board_link_opens_the_stream_without_login(self):
        from apps.job_requests.models import SystemSetting
        await SystemSetting.objects.acreate(key='board_key', value='k' * 32)
        self.assertEqual((await self.async_client.get('/api/live/?key=wrong')).status_code, 403)
        r = await self.async_client.get(f'/api/live/?key={"k" * 32}')
        self.assertEqual(r['Content-Type'], 'text/event-stream')
        await aiter(r.streaming_content).aclose()

    def test_wsgi_servers_get_no_endless_stream(self):
        self.client.force_login(User.objects.create_user(username='desk', password='x', role=Role.FRONT_DESK))
        self.assertEqual(self.client.get('/api/live/').status_code, 204)
