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
    FOR_ASSIGNMENT = 'FOR_ASSIGNMENT', 'For assignment'  # old history rows may still say PENDING_APPROVAL or APPROVED
    DISAPPROVED = 'DISAPPROVED', 'Disapproved'
    ASSIGNED = 'ASSIGNED', 'Assigned'
    IN_PROGRESS = 'IN_PROGRESS', 'In progress'
    COMPLETED = 'COMPLETED', 'Completed'
    FOR_RECOMMENDATION = 'FOR_RECOMMENDATION', 'For recommendation'
    CLOSED_UNRESOLVED = 'CLOSED_UNRESOLVED', 'Closed – unresolved'
    CANCELLED = 'CANCELLED', 'Cancelled'


OPEN_STATUSES = {Status.FOR_ASSIGNMENT, Status.ASSIGNED, Status.IN_PROGRESS, Status.FOR_RECOMMENDATION}


class Priority(models.TextChoices):
    LOW = 'LOW', 'Low'
    NORMAL = 'NORMAL', 'Normal'
    HIGH = 'HIGH', 'High'
    URGENT = 'URGENT', 'Urgent'


class Gender(models.TextChoices):  # as on the IT Solutions Form
    FEMALE = 'F', 'F'
    MALE = 'M', 'M'
    LGBTQ = 'LGBTQ', 'LGBTQ'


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
    client_gender = models.CharField(max_length=5, choices=Gender.choices, blank=True)  # blank only on old requests
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name='requests')
    # The services asked for (one or more). Categories are deactivated, never deleted, so the link rows stay.
    categories = models.ManyToManyField(RequestCategory, related_name='job_requests')
    other_service = models.CharField(max_length=150, blank=True)  # what "Other" means, when that service is ticked
    # Unused: jobs are served first come, first served. Kept so old requests keep their stored value.
    priority = models.CharField(max_length=10, choices=Priority.choices, default=Priority.NORMAL)
    description = models.TextField()
    time_to_accomplish = models.CharField(max_length=50, blank=True)  # "Required period of time to accomplish"
    equipment_type = models.CharField(max_length=100, blank=True)
    equipment_brand_model = models.CharField(max_length=150, blank=True)
    serial_no = models.CharField(max_length=100, blank=True)
    property_no = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.FOR_ASSIGNMENT, db_index=True,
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


class Decision(models.TextChoices):
    APPROVED = 'APPROVED', 'Approved'
    DISAPPROVED = 'DISAPPROVED', 'Disapproved'


class RequestApproval(TimeStamped):
    job_request = models.OneToOneField(JobRequest, on_delete=models.PROTECT, related_name='approval')
    decision = models.CharField(max_length=12, choices=Decision.choices)
    remarks = models.TextField(blank=True)  # required when disapproved (services.py)
    decided_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='+')
    decided_at = models.DateTimeField()

    class Meta:
        db_table = 'request_approvals'


class RequestAssignment(TimeStamped):
    """One assignment cycle. Cycle 1 comes from the first assignment; cycles 2+ start when a paused job resumes."""
    job_request = models.ForeignKey(JobRequest, on_delete=models.PROTECT, related_name='assignments')
    cycle_no = models.PositiveSmallIntegerField()
    assigned_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='+')
    assigned_at = models.DateTimeField()
    released_at = models.DateTimeField(null=True, blank=True)
    released_by = models.ForeignKey(User, on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    part_available_at = models.DateField(null=True, blank=True)

    class Meta:
        db_table = 'request_assignments'
        ordering = ['cycle_no']
        constraints = [models.UniqueConstraint(fields=['job_request', 'cycle_no'], name='unique_cycle_per_request')]


class AssignmentPersonnel(TimeStamped):
    assignment = models.ForeignKey(RequestAssignment, on_delete=models.PROTECT, related_name='personnel')
    personnel = models.ForeignKey(User, on_delete=models.PROTECT, related_name='assignment_links')
    added_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='+')
    removed_at = models.DateTimeField(null=True, blank=True)  # set instead of deleting

    class Meta:
        db_table = 'assignment_personnel'
        ordering = ['id']
        constraints = [models.UniqueConstraint(fields=['assignment', 'personnel'], name='unique_personnel_per_cycle')]


class Outcome(models.TextChoices):
    COMPLETED = 'COMPLETED', 'Completed'
    FOR_RECOMMENDATION = 'FOR_RECOMMENDATION', 'For recommendation'


class JobResult(TimeStamped):
    assignment = models.OneToOneField(RequestAssignment, on_delete=models.PROTECT, related_name='result')
    outcome = models.CharField(max_length=20, choices=Outcome.choices)
    work_performed = models.TextField()
    technical_findings = models.TextField()
    recommendation = models.TextField(blank=True)  # required for FOR_RECOMMENDATION (services.py)
    date_performed = models.DateField()
    date_returned = models.DateField()
    remarks = models.TextField(blank=True)
    encoded_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='+')

    class Meta:
        db_table = 'job_results'


class PrintLog(TimeStamped):
    class Document(models.TextChoices):
        JOB_ORDER = 'JOB_ORDER', 'Job order'
        RECEIPT = 'RECEIPT', 'Acknowledgment receipt'

    job_request = models.ForeignKey(JobRequest, on_delete=models.PROTECT, related_name='print_logs')
    assignment = models.ForeignKey(RequestAssignment, on_delete=models.PROTECT, null=True, blank=True,
                                   related_name='print_logs')
    document = models.CharField(max_length=10, choices=Document.choices)
    printed_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='+')
    printed_at = models.DateTimeField()

    class Meta:
        db_table = 'print_logs'
        ordering = ['printed_at', 'id']


def attachment_path(instance, filename):
    return f'attachments/{instance.job_request.tracking_no}/{filename}'


class RequestAttachment(TimeStamped):
    class Kind(models.TextChoices):
        SCANNED_FORM = 'SCANNED_FORM', 'Scanned form'
        OTHER = 'OTHER', 'Other'

    job_request = models.ForeignKey(JobRequest, on_delete=models.PROTECT, related_name='attachments')
    assignment = models.ForeignKey(RequestAssignment, on_delete=models.PROTECT, null=True, blank=True,
                                   related_name='attachments')
    file = models.FileField(upload_to=attachment_path)  # unused: uploads were removed; the table stays
    kind = models.CharField(max_length=12, choices=Kind.choices, default=Kind.SCANNED_FORM)
    uploaded_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='+')

    class Meta:
        db_table = 'request_attachments'
        ordering = ['created_at', 'id']


class SystemSetting(TimeStamped):
    key = models.CharField(max_length=50, unique=True)
    value = models.TextField(blank=True)

    class Meta:
        db_table = 'system_settings'
