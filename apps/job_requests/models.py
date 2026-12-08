import uuid

from django.conf import settings
from django.db import models

User = settings.AUTH_USER_MODEL


class TimeStamped(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Department(TimeStamped):
    name = models.CharField(max_length=150, unique=True)
    code = models.CharField(max_length=20, unique=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = 'departments'
        ordering = ['name']

    def __str__(self):
        return self.name


class RequestCategory(TimeStamped):
    name = models.CharField(max_length=150, unique=True)
    description = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = 'request_categories'
        ordering = ['name']

    def __str__(self):
        return self.name


class Status(models.TextChoices):
    PENDING_APPROVAL = 'PENDING_APPROVAL', 'Pending approval'
    APPROVED = 'APPROVED', 'Approved'
    DISAPPROVED = 'DISAPPROVED', 'Disapproved'
    ASSIGNED = 'ASSIGNED', 'Assigned'
    IN_PROGRESS = 'IN_PROGRESS', 'In progress'
    COMPLETED = 'COMPLETED', 'Completed'
    FOR_RECOMMENDATION = 'FOR_RECOMMENDATION', 'For recommendation'
    CLOSED_UNRESOLVED = 'CLOSED_UNRESOLVED', 'Closed – unresolved'
    CANCELLED = 'CANCELLED', 'Cancelled'


OPEN_STATUSES = {Status.PENDING_APPROVAL, Status.APPROVED, Status.ASSIGNED, Status.IN_PROGRESS, Status.FOR_RECOMMENDATION}


class Priority(models.TextChoices):
    LOW = 'LOW', 'Low'
    NORMAL = 'NORMAL', 'Normal'
    HIGH = 'HIGH', 'High'
    URGENT = 'URGENT', 'Urgent'


class TrackingCounter(models.Model):
    year = models.PositiveIntegerField(unique=True)
    last_number = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = 'tracking_counters'


class JobRequest(TimeStamped):
    uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    tracking_no = models.CharField(max_length=20, unique=True, editable=False)
    client_name = models.CharField(max_length=150)
    client_position = models.CharField(max_length=150, blank=True)
    client_contact = models.CharField(max_length=100, blank=True)
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name='requests')
    category = models.ForeignKey(RequestCategory, on_delete=models.PROTECT, related_name='requests')
    priority = models.CharField(max_length=10, choices=Priority.choices, default=Priority.NORMAL)
    description = models.TextField()
    equipment_type = models.CharField(max_length=100, blank=True)
    equipment_brand_model = models.CharField(max_length=150, blank=True)
    serial_no = models.CharField(max_length=100, blank=True)
    property_no = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING_APPROVAL, db_index=True,
                              editable=False)  # only services.py changes it
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='+')
    closed_at = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        db_table = 'job_requests'
        ordering = ['-created_at', '-id']

    def __str__(self):
        return self.tracking_no


class RequestStatusHistory(TimeStamped):
    job_request = models.ForeignKey(JobRequest, on_delete=models.PROTECT, related_name='history')
    from_status = models.CharField(max_length=20, choices=Status.choices, blank=True)  # blank = newly encoded
    to_status = models.CharField(max_length=20, choices=Status.choices)
    changed_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='+')
    changed_at = models.DateTimeField()
    remarks = models.TextField(blank=True)

    class Meta:
        db_table = 'request_status_history'
        ordering = ['changed_at', 'id']
