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
    def test_backup_copies_database_and_media_and_prunes_old_copies(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            db = tmp / 'live.sqlite3'
            con = sqlite3.connect(db)
            con.execute('create table t (x)')
            con.execute('insert into t values (42)')
            con.commit()
            (tmp / 'media' / 'attachments').mkdir(parents=True)
            (tmp / 'media' / 'attachments' / 'scan.pdf').write_bytes(b'pdf')
            out = tmp / 'backups'
            out.mkdir()
            old = out / 'db-20000101-000000.sqlite3'
            old.write_bytes(b'')
            os.utime(old, (time.time() - 40 * 86400,) * 2)

            dbs = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': str(db)}}
            with override_settings(DATABASES=dbs, BACKUP_DIR=out, BACKUP_KEEP_DAYS=30, MEDIA_ROOT=tmp / 'media'):
                call_command('backup_db', stdout=StringIO())
            con.close()

            backups = list(out.glob('db-*.sqlite3'))
            self.assertEqual(len(backups), 1)  # the 40-day-old one was pruned
            copy = sqlite3.connect(backups[0])
            self.assertEqual(copy.execute('select x from t').fetchone(), (42,))
            copy.close()
            self.assertEqual((out / 'media' / 'attachments' / 'scan.pdf').read_bytes(), b'pdf')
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

    def test_wsgi_servers_get_no_endless_stream(self):
        self.client.force_login(User.objects.create_user(username='desk', password='x', role=Role.FRONT_DESK))
        self.assertEqual(self.client.get('/api/live/').status_code, 204)
