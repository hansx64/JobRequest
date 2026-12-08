"""Every write to a job request goes through here, so status rules, history and the activity log stay together."""
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.models import Role
from apps.audit.services import field_changes, log_activity

from .models import OPEN_STATUSES, JobRequest, RequestStatusHistory, Status, TrackingCounter

EDITORS = {Role.ADMIN, Role.FRONT_DESK}


def visible_requests(user):
    qs = JobRequest.objects.select_related('department', 'category', 'created_by')
    if user.role == Role.IT_PERSONNEL:
        return qs.none()
    return qs


def next_tracking_no():
    """ICT-YYYY-NNNN from the year's locked counter. Must run inside the caller's transaction."""
    year = timezone.localdate().year
    counter, _ = TrackingCounter.objects.select_for_update().get_or_create(year=year)
    counter.last_number += 1
    counter.save(update_fields=['last_number'])
    return f'ICT-{year}-{counter.last_number:04d}'


@transaction.atomic
def create_request(request, data):
    """T1: front desk encodes a request; it starts at PENDING_APPROVAL."""
    job = JobRequest.objects.create(**data, tracking_no=next_tracking_no(), created_by=request.user)
    RequestStatusHistory.objects.create(job_request=job, to_status=Status.PENDING_APPROVAL,
                                        changed_by=request.user, changed_at=job.created_at)
    log_activity(request, 'REQUEST_CREATED', target=job, details={'tracking_no': job.tracking_no})
    return job


@transaction.atomic
def update_request(request, job, data):
    """Fix mistakes in request details while the request is open. Status never changes here."""
    job = JobRequest.objects.select_for_update().get(pk=job.pk)
    if job.status not in OPEN_STATUSES:
        raise ValidationError({'detail': 'This request is closed and can no longer be edited.'})
    changes = field_changes(job, data)
    for field, value in data.items():
        setattr(job, field, value)
    job.save()
    if changes:
        log_activity(request, 'REQUEST_UPDATED', target=job, details=changes)
    return job


def available_actions(job, user):
    """What the screen may offer this user; the API still checks every action itself."""
    actions = []
    if user.role in EDITORS and job.status in OPEN_STATUSES:
        actions.append('edit')
    return actions
