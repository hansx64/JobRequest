"""Every write to a job request goes through here, so status rules, history and the activity log stay together.

Each action locks the request row, checks the current status and the user's role against RULES, then writes the
status, a request_status_history row and an activity log entry in one transaction. Views never set `status`.
"""
from datetime import datetime, time

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError

from apps.accounts.models import Role, User
from apps.audit.services import field_changes, log_activity

from .models import (OPEN_STATUSES, AssignmentPersonnel, Decision, JobRequest, JobResult, Outcome, PrintLog,
                     RequestApproval, RequestAssignment, RequestStatusHistory, Status,
                     TrackingCounter)

S = Status
ADMIN, DESK = {Role.ADMIN}, {Role.FRONT_DESK}
EDITORS = ADMIN | DESK
ASSIGNED_ONCE = {S.ASSIGNED, S.IN_PROGRESS, S.FOR_RECOMMENDATION, S.COMPLETED, S.CLOSED_UNRESOLVED}  # has a cycle

# action: (statuses it can start from, roles allowed). The design doc's T1-T10 table, plus non-status actions.
RULES = {
    'disapprove': ({S.FOR_ASSIGNMENT}, ADMIN),                         # T3
    'disapprove_job': ({S.IN_PROGRESS}, DESK),                         # T3b: same as T3, for a started job
    'assign': ({S.FOR_ASSIGNMENT}, DESK),                              # T4
    'start': ({S.ASSIGNED}, DESK),                                     # T5
    'encode_result': ({S.IN_PROGRESS}, DESK),                          # T6, T7
    'resume': ({S.FOR_RECOMMENDATION}, DESK),                          # T8
    'close_unresolved': ({S.FOR_RECOMMENDATION}, ADMIN),               # T9
    'finish': ({S.FOR_RECOMMENDATION}, DESK),                          # T10
    'set_personnel': ({S.ASSIGNED, S.IN_PROGRESS}, DESK),              # no status change
    'edit': (OPEN_STATUSES, EDITORS),                                  # no status change
    'print_job_order': (ASSIGNED_ONCE, DESK),                          # IT Solutions Form, once personnel are assigned; logged
}


class Conflict(APIException):
    status_code = 409
    default_detail = 'This request has moved on. Reload it to see its current status.'


def available_actions(job, user):
    """What the screen may offer this user; every action still checks itself."""
    return [a for a, (states, roles) in RULES.items() if job.status in states and user.role in roles]


def visible_requests(user):
    qs = JobRequest.objects.select_related('department', 'created_by').prefetch_related('categories')
    if user.role == Role.IT_PERSONNEL:  # view only: jobs they are on (not removed from) in any cycle
        qs = qs.filter(assignments__personnel__personnel=user, assignments__personnel__removed_at=None).distinct()
    return qs


def on_open_cycle(user):
    """Q: the user is on the cycle still being worked (no returned form yet), not only on an earlier cycle.
    For IT personnel's assigned and in-progress jobs: a resumed job may have gone to someone else."""
    return Q(assignments__personnel__personnel=user, assignments__personnel__removed_at=None,
             assignments__result__isnull=True)


def next_tracking_no(year=None):
    """ICTYY-NNNN (e.g. ICT26-0001) from the year's locked counter; the number restarts every year.
    Skips numbers already typed in from old paper forms (add_past_request). Must run inside the caller's transaction."""
    year = year or timezone.localdate().year
    counter, _ = TrackingCounter.objects.select_for_update().get_or_create(year=year)
    while True:
        counter.last_number += 1
        number = f'ICT{year % 100:02d}-{counter.last_number:04d}'
        if not JobRequest.objects.filter(tracking_no=number).exists():
            break
    counter.save(update_fields=['last_number'])
    return number


def _lock(job, user, action):
    """Re-read the request under a row lock and check the action is allowed now, for this user."""
    job = JobRequest.objects.select_for_update().get(pk=job.pk)
    states, roles = RULES[action]
    if user.role not in roles:
        raise PermissionDenied('Your role can’t do this.')
    if job.status not in states:
        raise Conflict(f'This request is {job.get_status_display().lower()}, so this can’t be done now.')
    return job


def _move(request, job, to, remarks='', details=None):
    frm, now = job.status, timezone.now()
    job.status = to
    if to not in OPEN_STATUSES:
        job.closed_at = now
    job.save(update_fields=['status', 'closed_at', 'updated_at'])
    RequestStatusHistory.objects.create(job_request=job, from_status=frm, to_status=to, changed_by=request.user,
                                        changed_at=now, remarks=remarks)
    log_activity(request, 'STATUS_CHANGED', target=job,
                 details={'tracking_no': job.tracking_no, 'from': frm, 'to': to, 'remarks': remarks, **(details or {})})
    return now


def _required(value, field, message):
    value = (value or '').strip()
    if not value:
        raise ValidationError({field: message})
    return value


def _current_cycle(job):
    return job.assignments.order_by('-cycle_no').first()


def busy_personnel(job=None):
    """IT personnel on the open cycle of an Assigned or In progress job (other than `job`):
    they get no other job until that one's form comes back."""
    return (AssignmentPersonnel.objects
            .filter(removed_at=None, assignment__result__isnull=True,
                    assignment__job_request__status__in=[S.ASSIGNED, S.IN_PROGRESS])
            .exclude(assignment__job_request=job).values('personnel'))


def _check_free(job, personnel):
    # Lock the chosen people's rows until this transaction ends, so two assignments can't both see them free.
    list(User.objects.select_for_update().filter(pk__in=[p.pk for p in personnel]).values_list('pk', flat=True))
    busy = set(busy_personnel(job).values_list('personnel', flat=True))
    taken = [p.full_name for p in personnel if p.pk in busy]
    if taken:
        raise ValidationError({'personnel': f'Already on another assigned or in-progress job: {", ".join(taken)}.'})


def _start_cycle(request, job, personnel, part_available_at=None):
    if not personnel:
        raise ValidationError({'personnel': 'Assign at least one IT personnel.'})
    _check_free(job, personnel)
    last = _current_cycle(job)
    cycle = RequestAssignment.objects.create(job_request=job, cycle_no=last.cycle_no + 1 if last else 1,
                                             assigned_by=request.user, assigned_at=timezone.now(),
                                             part_available_at=part_available_at)
    AssignmentPersonnel.objects.bulk_create(
        AssignmentPersonnel(assignment=cycle, personnel=p, added_by=request.user) for p in personnel)
    return cycle


# --- T1 and edits -----------------------------------------------------------------------------------------------

@transaction.atomic
def create_request(request, data):
    """T1: front desk encodes a request; it starts at FOR_ASSIGNMENT (no approval step)."""
    data = dict(data)
    categories = data.pop('categories')
    job = JobRequest.objects.create(**data, tracking_no=next_tracking_no(), created_by=request.user)
    job.categories.set(categories)
    RequestStatusHistory.objects.create(job_request=job, to_status=S.FOR_ASSIGNMENT,
                                        changed_by=request.user, changed_at=job.created_at)
    log_activity(request, 'REQUEST_CREATED', target=job, details={'tracking_no': job.tracking_no})
    return job


@transaction.atomic
def add_past_request(request, data, past):
    """A job finished on paper before it was in the system: saved as COMPLETED under its original dates.
    Its history is one row, straight to COMPLETED: the real steps and times are unknown, so the reports leave it out
    of the average times (they need an ASSIGNED row). Who added it, and when, is in the activity log."""
    data, past = dict(data), dict(past)
    categories, personnel = data.pop('categories'), past.pop('personnel')
    received, number = past.pop('date_received'), past.pop('tracking_no')
    # Lock the counters even for a typed number, so it can't also be given to a new request at the same moment.
    list(TrackingCounter.objects.select_for_update())
    if number and JobRequest.objects.filter(tracking_no=number).exists():
        raise ValidationError({'tracking_no': f'{number} is already in the system.'})
    midnight = lambda day: timezone.make_aware(datetime.combine(day, time.min))  # noqa: E731  00:00 = time not known
    began, ended = midnight(received), midnight(past['date_returned'])
    job = JobRequest.objects.create(**data, tracking_no=number or next_tracking_no(received.year),
                                    created_by=request.user, status=S.COMPLETED, closed_at=ended)
    JobRequest.objects.filter(pk=job.pk).update(created_at=began)  # auto_now_add ignores a value given to create()
    job.categories.set(categories)
    cycle = RequestAssignment.objects.create(job_request=job, cycle_no=1, assigned_by=request.user, assigned_at=began)
    AssignmentPersonnel.objects.bulk_create(
        AssignmentPersonnel(assignment=cycle, personnel=p, added_by=request.user) for p in personnel)
    JobResult.objects.create(assignment=cycle, outcome=Outcome.COMPLETED, encoded_by=request.user, **past)
    RequestStatusHistory.objects.create(job_request=job, to_status=S.COMPLETED, changed_by=request.user, changed_at=ended)
    log_activity(request, 'PAST_REQUEST_ADDED', target=job,
                 details={'tracking_no': job.tracking_no, 'date_received': received.isoformat(),
                          'personnel': [p.full_name for p in personnel]})
    return job


@transaction.atomic
def update_request(request, job, data):
    """Fix mistakes in request details while the request is open. Status never changes here."""
    job = _lock(job, request.user, 'edit')
    data = dict(data)
    categories = data.pop('categories', None)
    changes = field_changes(job, data)
    old = sorted(c.name for c in job.categories.all())
    if categories is not None and old != sorted(c.name for c in categories):
        changes['categories'] = [old, sorted(c.name for c in categories)]
        job.categories.set(categories)
    for field, value in data.items():
        setattr(job, field, value)
    job.save()
    if changes:
        log_activity(request, 'REQUEST_UPDATED', target=job, details=changes)
    return job


# --- Status changes ---------------------------------------------------------------------------------------------

@transaction.atomic
def disapprove(request, job, reason, action='disapprove'):
    """T3: the admin rejects a request waiting for assignment; T3b (action 'disapprove_job'): the front desk rejects
    one in progress. Final, it can't be resubmitted."""
    reason = _required(reason, 'reason', 'Give the reason for disapproving.')
    job = _lock(job, request.user, action)
    now = _move(request, job, S.DISAPPROVED, reason)
    # Requests approved before the approval step was removed already have a row (one per request): it becomes
    # the disapproval; the earlier approval stays in the status history.
    RequestApproval.objects.update_or_create(job_request=job, defaults={
        'decision': Decision.DISAPPROVED, 'remarks': reason, 'decided_by': request.user, 'decided_at': now})
    return job


@transaction.atomic
def assign(request, job, personnel):
    """T4: cycle 1 with one or more IT personnel."""
    job = _lock(job, request.user, 'assign')
    _start_cycle(request, job, personnel)
    _move(request, job, S.ASSIGNED, details={'cycle': 1, 'personnel': [p.full_name for p in personnel]})
    return job


@transaction.atomic
def encode_result(request, job, data):
    """T6 / T7: the returned form is encoded as soon as it comes back."""
    if data['outcome'] == Outcome.FOR_RECOMMENDATION:
        data['recommendation'] = _required(data.get('recommendation'), 'recommendation',
                                           'Say what part or action is needed.')
    job = _lock(job, request.user, 'encode_result')
    cycle = _current_cycle(job)
    JobResult.objects.create(assignment=cycle, encoded_by=request.user, **data)
    _move(request, job, data['outcome'], data.get('recommendation', ''), details={'cycle': cycle.cycle_no})
    return job


@transaction.atomic
def resume(request, job, personnel, part_available_at):
    """T8: the part arrived; a new assignment cycle starts."""
    job = _lock(job, request.user, 'resume')
    cycle = _start_cycle(request, job, personnel, part_available_at)
    _move(request, job, S.ASSIGNED, f'Part available on {part_available_at:%b %d, %Y}.',
          details={'cycle': cycle.cycle_no, 'personnel': [p.full_name for p in personnel]})
    return job


@transaction.atomic
def close_unresolved(request, job, reason):
    """T9"""
    reason = _required(reason, 'reason', 'Give the reason for closing this request.')
    job = _lock(job, request.user, 'close_unresolved')
    _move(request, job, S.CLOSED_UNRESOLVED, reason)
    return job


@transaction.atomic
def finish(request, job, reason):
    """T10: the recommendation was carried out without another assignment cycle; the job is completed."""
    reason = _required(reason, 'reason', 'Say how the job was finished.')
    job = _lock(job, request.user, 'finish')
    _move(request, job, S.COMPLETED, reason)
    return job


@transaction.atomic
def set_personnel(request, job, personnel):
    """Change who is on the current cycle (e.g. someone is absent). Removed rows get removed_at, never deleted.
    Returns True when the job order was already printed, so the screen can ask for a reprint."""
    if not personnel:
        raise ValidationError({'personnel': 'Keep at least one IT personnel on the job.'})
    job = _lock(job, request.user, 'set_personnel')
    _check_free(job, personnel)
    cycle, now = _current_cycle(job), timezone.now()
    wanted = {p.pk for p in personnel}
    links = {link.personnel_id: link for link in cycle.personnel.all()}
    added, removed = [], []
    for link in links.values():
        if link.removed_at is None and link.personnel_id not in wanted:
            link.removed_at = now
            link.save(update_fields=['removed_at', 'updated_at'])
            removed.append(link.personnel.full_name)
    for p in personnel:
        link = links.get(p.pk)
        if link is None:
            AssignmentPersonnel.objects.create(assignment=cycle, personnel=p, added_by=request.user)
        elif link.removed_at is not None:  # added back after being removed
            link.removed_at, link.added_by = None, request.user
            link.save(update_fields=['removed_at', 'added_by', 'updated_at'])
        else:
            continue
        added.append(p.full_name)
    if added or removed:
        log_activity(request, 'PERSONNEL_CHANGED', target=job,
                     details={'tracking_no': job.tracking_no, 'cycle': cycle.cycle_no, 'added': added, 'removed': removed})
    return was_printed(job, cycle) and bool(added or removed)


def was_printed(job, cycle):
    """Has the form been printed for this cycle (cycle None = before assignment)?"""
    return PrintLog.objects.filter(job_request=job, assignment=cycle, document=PrintLog.Document.JOB_ORDER).exists()


# --- Printing (always logged) ---------------------------------------------------------------------------------

@transaction.atomic
def log_print(request, job):
    """Record a form print for the current cycle. Printing never changes the status: see start_job."""
    job = _lock(job, request.user, 'print_job_order')
    cycle = _current_cycle(job)
    reprint = was_printed(job, cycle)
    PrintLog.objects.create(job_request=job, assignment=cycle, document=PrintLog.Document.JOB_ORDER,
                            printed_by=request.user, printed_at=timezone.now())
    log_activity(request, 'JOB_ORDER_REPRINTED' if reprint else 'JOB_ORDER_PRINTED', target=job,
                 details={'tracking_no': job.tracking_no, 'cycle': cycle.cycle_no if cycle else None})


@transaction.atomic
def start_job(request, job):
    """T5: the front desk starts the job, printed or not (date released)."""
    job = _lock(job, request.user, 'start')
    cycle = _current_cycle(job)
    cycle.released_at, cycle.released_by = timezone.now(), request.user
    cycle.save(update_fields=['released_at', 'released_by', 'updated_at'])
    _move(request, job, S.IN_PROGRESS, details={'cycle': cycle.cycle_no})

