import glob
import os
import shutil
import sqlite3
import subprocess
import tempfile
from datetime import timedelta

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone

# Windows installers and bundles (MySQL, MariaDB, XAMPP, WAMP, Laragon) don't add their bin folder to PATH.
DUMP_DIRS = [r'C:\Program Files\MySQL\*\bin', r'C:\Program Files\MariaDB*\bin', r'C:\xampp\mysql\bin',
             r'C:\wamp64\bin\mysql\*\bin', r'C:\wamp64\bin\mariadb\*\bin', r'C:\wamp\bin\mysql\*\bin',
             r'C:\laragon\bin\mysql\*\bin']
DUMP_NAMES = ['mysqldump', 'mariadb-dump']  # newer MariaDB may ship only mariadb-dump


def find_mysqldump():
    for name in DUMP_NAMES:
        if found := shutil.which(name):
            return found
    for d in DUMP_DIRS:  # in DUMP_DIRS order: a real MySQL install wins over XAMPP's older MariaDB client
        found = sorted(f for name in DUMP_NAMES for f in glob.glob(rf'{d}\{name}.exe'))
        if found:
            return found[-1]  # sorted: the newest version folder last
    return None


def mysqldump(db, exe, target):
    """Returns mysqldump's error text, or '' on success."""
    # Password in an option file, not on the command line, where other users could see it.
    with tempfile.NamedTemporaryFile('w', suffix='.cnf', delete=False) as cnf:
        pw = str(db.get('PASSWORD') or '').replace('\\', '\\\\').replace('"', '\\"')
        cnf.write(f'[client]\npassword="{pw}"\n')
    try:
        cmd = [exe, f'--defaults-extra-file={cnf.name}', '--single-transaction', '--routines', '--triggers',
               '--default-character-set=utf8mb4', f'--host={db.get("HOST") or "localhost"}', f'--user={db["USER"]}',
               f'--result-file={target}', db['NAME']]
        if db.get('PORT'):
            cmd.insert(-1, f'--port={db["PORT"]}')
        done = subprocess.run(cmd, capture_output=True, text=True)
    finally:
        os.unlink(cnf.name)
    if done.returncode != 0:
        target.unlink(missing_ok=True)
        return done.stderr.strip() or f'exit code {done.returncode}'
    return ''


def json_dump(target):
    """Django's own export, for when mysqldump is missing or fails. Restore: loaddata into a freshly migrated database."""
    if connection.vendor == 'mysql':  # Django uses READ COMMITTED; one snapshot keeps rows across tables consistent
        with connection.cursor() as c:
            c.execute('SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ')
    # Opened here as UTF-8: dumpdata -o would use the Windows code page and break names such as Peñaflor.
    with transaction.atomic(), open(target, 'w', encoding='utf-8') as f:
        call_command('dumpdata', natural_foreign=True, natural_primary=True,
                     exclude=['contenttypes', 'auth.permission', 'sessions'], stdout=f)


class Command(BaseCommand):
    help = ('Back up the database, safe while the app runs (SQLite: its online backup API; MySQL/MariaDB: mysqldump, '
            'or a Django JSON export if mysqldump is missing), and delete backups older than BACKUP_KEEP_DAYS.')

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
        elif db['ENGINE'] in ('django.db.backends.mysql', 'config.mysql_compat'):
            exe = find_mysqldump()
            target = out / f'{stamp}.sql'
            problem = mysqldump(db, exe, target) if exe else 'mysqldump not found'
            if problem:
                self.stderr.write(f'{problem}. Backing up with Django\'s JSON export instead.')
                target = out / f'{stamp}.json'
                try:
                    json_dump(target)
                except Exception:
                    target.unlink(missing_ok=True)
                    raise
        else:
            raise CommandError(f'backup_db does not handle {db["ENGINE"]}.')

        cutoff = timezone.now() - timedelta(days=settings.BACKUP_KEEP_DAYS)
        removed = 0
        for old in [p for ext in ('sqlite3', 'sql', 'json') for p in out.glob(f'db-*.{ext}')]:
            if old != target and old.stat().st_mtime < cutoff.timestamp():
                old.unlink()
                removed += 1
        self.stdout.write(f'Backed up to {target} ({target.stat().st_size // 1024} KB); removed {removed} old backup(s).')
