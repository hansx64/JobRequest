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
