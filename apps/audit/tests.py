import fnmatch
import os
import shutil
import sqlite3
import subprocess
import tempfile
import time
from io import StringIO
from pathlib import Path
from unittest import mock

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

    def test_mysql_backup_runs_mysqldump_without_password_on_command_line(self):
        tmp = Path(tempfile.mkdtemp())
        seen = {}

        def fake_run(cmd, **kwargs):
            seen['cmd'] = cmd
            cnf = next(a for a in cmd if a.startswith('--defaults-extra-file=')).split('=', 1)[1]
            seen['cnf'] = Path(cnf).read_text()
            Path(next(a for a in cmd if a.startswith('--result-file=')).split('=', 1)[1]).write_text('-- dump')
            return subprocess.CompletedProcess(cmd, 0, '', '')

        dbs = {'default': {'ENGINE': 'django.db.backends.mysql', 'NAME': 'ict_jobs', 'USER': 'ictjobs',
                           'PASSWORD': 's"ecret', 'HOST': '127.0.0.1', 'PORT': 3306}}
        try:
            with override_settings(DATABASES=dbs, BACKUP_DIR=tmp, BACKUP_KEEP_DAYS=30), \
                 mock.patch('apps.audit.management.commands.backup_db.find_mysqldump', return_value='mysqldump'), \
                 mock.patch('subprocess.run', fake_run):
                call_command('backup_db', stdout=StringIO())
            self.assertNotIn('s"ecret', ' '.join(seen['cmd']))
            self.assertIn('password="s\\"ecret"', seen['cnf'])
            self.assertEqual(seen['cmd'][-2:], ['--port=3306', 'ict_jobs'])
            self.assertEqual(len(list(tmp.glob('db-*.sql'))), 1)
            self.assertFalse(Path(next(a for a in seen['cmd'] if a.startswith('--defaults-extra-file=')).split('=', 1)[1]).exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_mysql_backup_falls_back_to_json_when_mysqldump_is_missing_or_fails(self):
        User.objects.create_user(username='peñaflor', password='x', role=Role.FRONT_DESK)
        dbs = {'default': {'ENGINE': 'django.db.backends.mysql', 'NAME': 'ict_jobs', 'USER': 'u', 'PASSWORD': 'p'}}
        failing = lambda cmd, **kw: subprocess.CompletedProcess(cmd, 2, '', 'Unknown table COLUMN_STATISTICS')  # noqa: E731
        for exe, run in ((None, subprocess.run), ('mysqldump', failing)):
            with self.subTest(exe=exe):
                tmp = Path(tempfile.mkdtemp())
                err = StringIO()
                try:
                    with override_settings(DATABASES=dbs, BACKUP_DIR=tmp, BACKUP_KEEP_DAYS=30), \
                         mock.patch('apps.audit.management.commands.backup_db.find_mysqldump', return_value=exe), \
                         mock.patch('subprocess.run', run):
                        call_command('backup_db', stdout=StringIO(), stderr=err)
                    self.assertIn('JSON export instead', err.getvalue())
                    self.assertEqual(list(tmp.glob('db-*.sql')), [])
                    [backup] = tmp.glob('db-*.json')
                    self.assertIn('peñaflor', backup.read_text(encoding='utf-8'))
                finally:
                    shutil.rmtree(tmp, ignore_errors=True)


class FindMysqldumpTests(TestCase):
    def test_real_mysql_wins_over_xampp(self):
        from apps.audit.management.commands.backup_db import find_mysqldump
        files = {r'C:\xampp\mysql\bin\mysqldump.exe',
                 r'C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqldump.exe',
                 r'C:\Program Files\MySQL\MySQL Server 8.4\bin\mysqldump.exe'}
        fake_glob = lambda pattern: sorted(f for f in files if fnmatch.fnmatch(f, pattern))  # noqa: E731
        with mock.patch('shutil.which', return_value=None), mock.patch('glob.glob', fake_glob):
            self.assertEqual(find_mysqldump(), r'C:\Program Files\MySQL\MySQL Server 8.4\bin\mysqldump.exe')
        with mock.patch('shutil.which', return_value=None), mock.patch('glob.glob', lambda p: []):
            self.assertIsNone(find_mysqldump())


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
        user = await User.objects.acreate_user(username='desk', password='x', role=Role.FRONT_DESK)
        await self.async_client.aforce_login(user)
        self.assertEqual((await self.async_client.get('/api/live/?key=old')).status_code, 403)  # login doesn't rescue it

    async def test_counts_pcs_with_the_board_open(self):
        import asyncio
        from contextlib import suppress
        from apps.job_requests.models import SystemSetting
        from apps.job_requests.views import board_pcs
        await SystemSetting.objects.acreate(key='board_key', value='k1')
        streams = [aiter((await self.async_client.get('/api/live/?key=k1')).streaming_content) for _ in range(2)]
        for s in streams:
            await anext(s)  # streaming: counted
        self.assertEqual(board_pcs('k1'), 1)  # two tabs on one PC (same address) are one PC
        for s in streams:  # the screens disconnect: the server cancels each stream
            task = asyncio.ensure_future(anext(s))
            await asyncio.sleep(0)
            task.cancel()
            with suppress(asyncio.CancelledError, StopAsyncIteration):
                await task
        self.assertEqual(board_pcs('k1'), 0)

    async def test_open_stream_ends_when_the_board_link_is_replaced(self):
        import asyncio
        from unittest import mock
        from apps.job_requests.models import SystemSetting
        await SystemSetting.objects.acreate(key='board_key', value='old')
        r = await self.async_client.get('/api/live/?key=old')
        stream = aiter(r.streaming_content)
        await anext(stream)
        await SystemSetting.objects.filter(key='board_key').aupdate(value='new')
        with mock.patch('apps.audit.views.asyncio.sleep', mock.AsyncMock()):  # skip the 15 s wait
            async def drain():
                return [chunk async for chunk in stream]
            rest = await asyncio.wait_for(drain(), 5)  # ends by itself; a hang fails here
        self.assertNotIn(b'data:', b''.join(rest))
        from apps.job_requests.views import board_pcs
        self.assertEqual(board_pcs('old'), 0)  # the cut-off screen no longer counts

    async def test_open_stream_ends_when_the_login_ends(self):
        import asyncio
        from unittest import mock
        from django.contrib.sessions.models import Session
        user = await User.objects.acreate_user(username='desk', password='x', role=Role.FRONT_DESK)
        for end in (Session.objects.all().adelete, lambda: User.objects.filter(pk=user.pk).aupdate(is_active=False)):
            await self.async_client.aforce_login(user)
            stream = aiter((await self.async_client.get('/api/live/')).streaming_content)
            await anext(stream)
            await end()
            with mock.patch('apps.audit.views.asyncio.sleep', mock.AsyncMock()):  # skip the 15 s wait
                async def drain():
                    return [chunk async for chunk in stream]
                await asyncio.wait_for(drain(), 5)  # ends by itself; a hang fails here

    def test_wsgi_servers_get_no_endless_stream(self):
        self.client.force_login(User.objects.create_user(username='desk', password='x', role=Role.FRONT_DESK))
        self.assertEqual(self.client.get('/api/live/').status_code, 204)
