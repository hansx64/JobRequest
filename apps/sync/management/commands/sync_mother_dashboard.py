from django.core.management.base import BaseCommand

from apps.sync.client import run_sync


class Command(BaseCommand):
    help = 'Push data to the Mother Dashboard once (run it from a scheduler). Every run is recorded in sync_logs.'

    def handle(self, *args, **options):
        log = run_sync()
        self.stdout.write(f'{log.status}: {log.error or f"HTTP {log.response_code}"} after {log.attempts} attempt(s)')
