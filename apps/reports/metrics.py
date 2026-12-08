from datetime import timedelta

from django.utils import timezone

from apps.job_requests.models import OPEN_STATUSES, Status


def timings(history):
    """From a request's status history (oldest first):
    approval_wait = encoded -> approved; active = approved -> COMPLETED minus every FOR_RECOMMENDATION period.
    Either is None when the request hasn't reached that point."""
    encoded = history[0].changed_at if history else None
    approved = completed = pause_start = None
    paused = timedelta(0)
    for h in history:
        if pause_start is not None:  # any change out of FOR_RECOMMENDATION ends the pause
            paused += h.changed_at - pause_start
            pause_start = None
        if h.to_status == Status.APPROVED and approved is None:
            approved = h.changed_at
        elif h.to_status == Status.FOR_RECOMMENDATION:
            pause_start = h.changed_at
        elif h.to_status == Status.COMPLETED:
            completed = h.changed_at
    return {
        'approval_wait': approved - encoded if approved else None,
        'active': completed - approved - paused if completed and approved else None,
    }


def hours(delta):
    return round(delta.total_seconds() / 3600, 1) if delta is not None else None


def local_date(dt):
    return timezone.localtime(dt).date()


def _personnel(job):
    names = {link.personnel.full_name for a in job.assignments.all() for link in a.personnel.all()
             if link.removed_at is None}
    return sorted(names) or ['Not assigned']


GROUPS = {  # group_by: (label, job -> list of group keys). A job with several personnel counts once for each.
    'department': ('Department', lambda j: [j.department.name]),
    'category': ('Category', lambda j: [j.category.name]),
    'status': ('Status', lambda j: [j.get_status_display()]),
    'priority': ('Priority', lambda j: [j.get_priority_display()]),
    'personnel': ('IT personnel', _personnel),
    'day': ('Day', lambda j: [local_date(j.created_at).isoformat()]),
    'week': ('Week starting', lambda j: [(local_date(j.created_at) - timedelta(days=local_date(j.created_at).weekday())).isoformat()]),
    'month': ('Month', lambda j: [local_date(j.created_at).strftime('%Y-%m')]),
}
TIME_GROUPS = {'day', 'week', 'month'}
CLOSED_OTHER = {Status.DISAPPROVED, Status.CANCELLED, Status.CLOSED_UNRESOLVED}


def summarize(jobs):
    """One row of counts and average times for a list of jobs (each with `_t` timings attached)."""
    waits = [j._t['approval_wait'] for j in jobs if j._t['approval_wait'] is not None]
    actives = [j._t['active'] for j in jobs if j._t['active'] is not None]
    avg = lambda xs: hours(sum(xs, timedelta(0)) / len(xs)) if xs else None  # noqa: E731
    return {
        'total': len(jobs),
        'open': sum(j.status in OPEN_STATUSES for j in jobs),
        'completed': sum(j.status == Status.COMPLETED for j in jobs),
        'closed_other': sum(j.status in CLOSED_OTHER for j in jobs),
        'avg_approval_wait_hours': avg(waits),
        'avg_active_hours': avg(actives),
    }


def build_report(jobs, group_by):
    for j in jobs:
        j._t = timings(list(j.history.all()))
    buckets = {}
    for j in jobs:
        for key in GROUPS[group_by][1](j):
            buckets.setdefault(key, []).append(j)
    rows = [{'label': k, **summarize(v)} for k, v in buckets.items()]
    rows.sort(key=(lambda r: r['label']) if group_by in TIME_GROUPS else (lambda r: (-r['total'], r['label'])))
    return {'group_label': GROUPS[group_by][0], 'rows': rows, 'totals': summarize(jobs)}
