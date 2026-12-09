"""Every write to a job request goes through here, so status rules, history and the activity log stay together.

Each action locks the request row, checks the current status and the user's role against RULES, then writes the
status, a request_status_history row and an activity log entry in one transaction. Views never set `status`.
"""
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError

from apps.accounts.models import Role
from apps.audit.services import field_changes, log_activity

from .models import (OPEN_STATUSES, AssignmentPersonnel, Decision, JobRequest, JobResult, Outcome, PrintLog,
                     RequestApproval, RequestAssignment, RequestAttachment, RequestStatusHistory, Status,
                     TrackingCounter)

S = Status
ADMIN, DESK = {Role.ADMIN}, {Role.FRONT_DESK}
EDITORS = ADMIN | DESK
ASSIGNED_ONCE = {S.ASSIGNED, S.IN_PROGRESS, S.FOR_RECOMMENDATION, S.COMPLETED, S.CLOSED_UNRESOLVED}  # has a cycle

# action: (statuses it can start from, roles allowed). The design doc's T1-T10 table, plus non-status actions.
RULES = {
    'approve': ({S.PENDING_APPROVAL}, ADMIN),                          # T2
    'disapprove': ({S.PENDING_APPROVAL}, ADMIN),                       # T3
    'assign': ({S.APPROVED}, DESK),                                    # T4
    'release': ({S.ASSIGNED}, DESK),                                   # T5
    'encode_result': ({S.IN_PROGRESS}, DESK),                          # T6, T7
    'resume': ({S.FOR_RECOMMENDATION}, DESK),                          # T8
    'close_unresolved': ({S.FOR_RECOMMENDATION}, ADMIN),               # T9
    'cancel': (OPEN_STATUSES, ADMIN),                                  # T10
    'set_personnel': ({S.ASSIGNED, S.IN_PROGRESS}, DESK),              # no status change
    'edit': (OPEN_STATUSES, EDITORS),                                  # no status change
    'print_job_order': (set(S), EDITORS),                              # IT Solutions Form, any time; logged
    'upload_attachment': (ASSIGNED_ONCE, EDITORS),                     # e.g. scan of the returned form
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


def next_tracking_no():
    """ICTYY-NNNN (e.g. ICT26-0001) from the year's locked counter; the number restarts every year.
    Must run inside the caller's transaction."""
    year = timezone.localdate().year
    counter, _ = TrackingCounter.objects.select_for_update().get_or_create(year=year)
    counter.last_number += 1
    counter.save(update_fields=['last_number'])
    return f'ICT{year % 100:02d}-{counter.last_number:04d}'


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


def _start_cycle(request, job, personnel, part_available_at=None):
    if not personnel:
        raise ValidationError({'personnel': 'Assign at least one IT personnel.'})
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
    """T1: front desk encodes a request; it starts at PENDING_APPROVAL."""
    data = dict(data)
    categories = data.pop('categories')
    job = JobRequest.objects.create(**data, tracking_no=next_tracking_no(), created_by=request.user)
    job.categories.set(categories)
    RequestStatusHistory.objects.create(job_request=job, to_status=S.PENDING_APPROVAL,
                                        changed_by=request.user, changed_at=job.created_at)
    log_activity(request, 'REQUEST_CREATED', target=job, details={'tracking_no': job.tracking_no})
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
def approve(request, job, remarks=''):
    """T2"""
    job = _lock(job, request.user, 'approve')
    now = _move(request, job, S.APPROVED, remarks)
    RequestApproval.objects.create(job_request=job, decision=Decision.APPROVED, remarks=remarks,
                                   decided_by=request.user, decided_at=now)
    return job


@transaction.atomic
def disapprove(request, job, reason):
    """T3: final; the request can't be resubmitted."""
    reason = _required(reason, 'reason', 'Give the reason for disapproving.')
    job = _lock(job, request.user, 'disapprove')
    now = _move(request, job, S.DISAPPROVED, reason)
    RequestApproval.objects.create(job_request=job, decision=Decision.DISAPPROVED, remarks=reason,
                                   decided_by=request.user, decided_at=now)
    return job


@transaction.atomic
def assign(request, job, personnel):
    """T4: cycle 1 with one or more IT personnel."""
    job = _lock(job, request.user, 'assign')
    _start_cycle(request, job, personnel)
    _move(request, job, S.ASSIGNED, details={'cycle': 1, 'personnel': [p.full_name for p in personnel]})
    return job


@transaction.atomic
def release(request, job):
    """T5: the printed form is handed to the personnel. Printing alone doesn't change the status."""
    job = _lock(job, request.user, 'release')
    cycle = _current_cycle(job)
    cycle.released_at, cycle.released_by = timezone.now(), request.user
    cycle.save(update_fields=['released_at', 'released_by', 'updated_at'])
    _move(request, job, S.IN_PROGRESS, details={'cycle': cycle.cycle_no})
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
    """T8: the part arrived; a new assignment cycle starts without a new approval."""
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
def cancel(request, job, reason):
    """T10: from any open status."""
    reason = _required(reason, 'reason', 'Give the reason for cancelling.')
    job = _lock(job, request.user, 'cancel')
    _move(request, job, S.CANCELLED, reason)
    return job


@transaction.atomic
def set_personnel(request, job, personnel):
    """Change who is on the current cycle (e.g. someone is absent). Removed rows get removed_at, never deleted.
    Returns True when the job order was already printed, so the screen can ask for a reprint."""
    if not personnel:
        raise ValidationError({'personnel': 'Keep at least one IT personnel on the job.'})
    job = _lock(job, request.user, 'set_personnel')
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


# --- Printing and attachments (no status change, always logged) ------------------------------------------------

@transaction.atomic
def log_print(request, job):
    """Record a form print for the current cycle (none yet = printed at encoding). Never changes the status."""
    job = _lock(job, request.user, 'print_job_order')
    cycle = _current_cycle(job)
    reprint = was_printed(job, cycle)
    PrintLog.objects.create(job_request=job, assignment=cycle, document=PrintLog.Document.JOB_ORDER,
                            printed_by=request.user, printed_at=timezone.now())
    log_activity(request, 'JOB_ORDER_REPRINTED' if reprint else 'JOB_ORDER_PRINTED', target=job,
                 details={'tracking_no': job.tracking_no, 'cycle': cycle.cycle_no if cycle else None})


@transaction.atomic
def add_attachment(request, job, file, kind):
    job = _lock(job, request.user, 'upload_attachment')
    attachment = RequestAttachment.objects.create(job_request=job, assignment=_current_cycle(job), file=file,
                                                  kind=kind, uploaded_by=request.user)
    log_activity(request, 'ATTACHMENT_UPLOADED', target=job,
                 details={'tracking_no': job.tracking_no, 'file': attachment.file.name, 'kind': kind})
    return attachment

