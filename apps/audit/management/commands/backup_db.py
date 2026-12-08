import shutil
import sqlite3
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone


class Command(BaseCommand):
    help = ('Back up the SQLite database with SQLite\'s online backup API (safe while the app runs), mirror the '
            'uploaded files, and delete database backups older than BACKUP_KEEP_DAYS.')

    def handle(self, *args, **options):
        db = settings.DATABASES['default']
        if db['ENGINE'] != 'django.db.backends.sqlite3':
            raise CommandError('backup_db only handles SQLite. Use the database server\'s own backup tool.')
        out = settings.BACKUP_DIR
        out.mkdir(parents=True, exist_ok=True)
        target = out / f'db-{timezone.localtime():%Y%m%d-%H%M%S}.sqlite3'

        src, dst = sqlite3.connect(db['NAME']), sqlite3.connect(target)
        try:
            src.backup(dst)
            if dst.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                raise CommandError(f'Integrity check failed for {target}.')
        finally:
            dst.close()
            src.close()

        # Uploaded files are never edited or deleted by the app, so a mirror copy is enough.
        if settings.MEDIA_ROOT.exists():
            shutil.copytree(settings.MEDIA_ROOT, out / 'media', dirs_exist_ok=True)

        cutoff = timezone.now() - timedelta(days=settings.BACKUP_KEEP_DAYS)
        removed = 0
        for old in out.glob('db-*.sqlite3'):
            if old != target and old.stat().st_mtime < cutoff.timestamp():
                old.unlink()
                removed += 1
        self.stdout.write(f'Backed up to {target} ({target.stat().st_size // 1024} KB); removed {removed} old backup(s).')
