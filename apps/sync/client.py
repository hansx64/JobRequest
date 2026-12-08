"""Outbound-only push to the Mother Dashboard. Nothing from outside connects in."""
import json
import time
import urllib.error
import urllib.request

from django.conf import settings
from django.utils import timezone

from .models import SyncLog

RETRY_DELAYS = [5, 30, 120]  # seconds between attempts; 4 attempts in all


def build_payload():
    """What the Mother Dashboard receives. Not decided yet (CLAUDE.md: ask before building it)."""
    raise NotImplementedError('The Mother Dashboard payload has not been decided yet.')


def post_json(url, api_key, payload, timeout=30):
    req = urllib.request.Request(url, data=json.dumps(payload, default=str).encode(), method='POST', headers={
        'Content-Type': 'application/json', 'Authorization': f'Bearer {api_key}', 'User-Agent': 'ict-job-requests-sync',
    })
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status


def run_sync(sleep=time.sleep):
    """One sync run, always recorded in sync_logs. Retries network errors and 5xx; a 4xx won't fix itself."""
    log = SyncLog(started_at=timezone.now(), status=SyncLog.Result.SKIPPED)
    url, key = settings.MOTHER_DASHBOARD_URL, settings.MOTHER_DASHBOARD_API_KEY
    try:
        if not url or not key:
            raise RuntimeError('MOTHER_DASHBOARD_URL and MOTHER_DASHBOARD_API_KEY are not set in .env.')
        if not url.startswith('https://'):
            raise RuntimeError('MOTHER_DASHBOARD_URL must start with https://.')
        payload = build_payload()
    except (RuntimeError, NotImplementedError) as e:
        log.error = str(e)
    else:
        log.status = SyncLog.Result.FAILED
        for attempt, delay in enumerate([0] + RETRY_DELAYS, start=1):
            sleep(delay)
            log.attempts = attempt
            try:
                log.response_code = post_json(url, key, payload)
                log.status, log.error = SyncLog.Result.SUCCESS, ''
                break
            except urllib.error.HTTPError as e:
                log.response_code, log.error = e.code, f'HTTP {e.code}: {e.reason}'
                if e.code < 500:
                    break
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                log.response_code, log.error = None, f'Network error: {e}'
    log.finished_at = timezone.now()
    log.save()
    return log
