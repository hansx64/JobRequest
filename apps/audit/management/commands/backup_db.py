import glob
import os
import shutil
import sqlite3
import subprocess
import tempfile
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone


def find_mysqldump():
    # The MySQL/MariaDB Windows installers don't add their bin folder to PATH.
    found = shutil.which('mysqldump') or sorted(glob.glob(r'C:\Program Files\M*\*\bin\mysqldump.exe'))
    if not found:
        raise CommandError('mysqldump not found. Add the MySQL/MariaDB bin folder to PATH.')
    return found if isinstance(found, str) else found[-1]


class Command(BaseCommand):
    help = ('Back up the database (SQLite: its online backup API; MySQL/MariaDB: mysqldump), both safe while the app '
            'runs, and delete backups older than BACKUP_KEEP_DAYS.')

    def handle(self, *args, **options):
        db = settings.DATABASES['default']
        out = settings.BACKUP_DIR
        out.mkdir(parents=True, exist_ok=True)
        stamp = f'db-{timezone.localtime():%Y%m%d-%H%M%S}'

        if db['ENGINE'] == 'django.db.backends.sqlite3':
            target = out / f'{stamp}.sqlite3'
            src, dst = sqlite3.connect(db['NAME']), sqlite3.connect(target)
            try:
                src.backup(dst)
                if dst.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                    raise CommandError(f'Integrity check failed for {target}.')
            finally:
                dst.close()
                src.close()
        elif db['ENGINE'] == 'django.db.backends.mysql':
            target = out / f'{stamp}.sql'
            # Password in an option file, not on the command line, where other users could see it.
            with tempfile.NamedTemporaryFile('w', suffix='.cnf', delete=False) as cnf:
                pw = str(db.get('PASSWORD') or '').replace('\\', '\\\\').replace('"', '\\"')
                cnf.write(f'[client]\npassword="{pw}"\n')
            try:
                cmd = [find_mysqldump(), f'--defaults-extra-file={cnf.name}', '--single-transaction', '--routines',
                       '--triggers', '--default-character-set=utf8mb4', f'--host={db.get("HOST") or "localhost"}',
                       f'--user={db["USER"]}', f'--result-file={target}', db['NAME']]
                if db.get('PORT'):
                    cmd.insert(-1, f'--port={db["PORT"]}')
                done = subprocess.run(cmd, capture_output=True, text=True)
            finally:
                os.unlink(cnf.name)
            if done.returncode != 0:
                target.unlink(missing_ok=True)
                raise CommandError(f'mysqldump failed: {done.stderr.strip()}')
        else:
            raise CommandError(f'backup_db does not handle {db["ENGINE"]}.')

        cutoff = timezone.now() - timedelta(days=settings.BACKUP_KEEP_DAYS)
        removed = 0
        for old in [*out.glob('db-*.sqlite3'), *out.glob('db-*.sql')]:
            if old != target and old.stat().st_mtime < cutoff.timestamp():
                old.unlink()
                removed += 1
        self.stdout.write(f'Backed up to {target} ({target.stat().st_size // 1024} KB); removed {removed} old backup(s).')
