from django.utils import timezone
from rest_framework import serializers

from apps.accounts.models import Role, User
from apps.reports.metrics import hours, timings

from .models import (AssignmentPersonnel, Department, JobRequest, JobResult, PrintLog, RequestApproval,
                     RequestAssignment, RequestCategory, RequestStatusHistory)
from .services import available_actions


class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = ['id', 'name', 'code', 'is_active']


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = RequestCategory
        fields = ['id', 'name', 'description', 'is_active']


class HistorySerializer(serializers.ModelSerializer):
    changed_by_name = serializers.CharField(source='changed_by.full_name', read_only=True)

    class Meta:
        model = RequestStatusHistory
        fields = ['id', 'from_status', 'to_status', 'changed_by_name', 'changed_at', 'remarks']


# --- Approval, assignment cycles, results, and action inputs ----------------------------------------------

class ApprovalSerializer(serializers.ModelSerializer):
    decided_by_name = serializers.CharField(source='decided_by.full_name', read_only=True)

    class Meta:
        model = RequestApproval
        fields = ['decision', 'remarks', 'decided_by_name', 'decided_at']


class PersonnelLinkSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(source='personnel.id', read_only=True)
    full_name = serializers.CharField(source='personnel.full_name', read_only=True)
    position = serializers.CharField(source='personnel.position', read_only=True)

    class Meta:
        model = AssignmentPersonnel
        fields = ['id', 'full_name', 'position', 'removed_at']


class ResultSerializer(serializers.ModelSerializer):
    encoded_by_name = serializers.CharField(source='encoded_by.full_name', read_only=True)

    class Meta:
        model = JobResult
        fields = ['outcome', 'work_performed', 'technical_findings', 'recommendation', 'date_performed',
                  'date_returned', 'remarks', 'encoded_by_name', 'created_at']


class AssignmentSerializer(serializers.ModelSerializer):
    assigned_by_name = serializers.CharField(source='assigned_by.full_name', read_only=True)
    released_by_name = serializers.CharField(source='released_by.full_name', read_only=True, default=None)
    personnel = PersonnelLinkSerializer(many=True, read_only=True)
    result = ResultSerializer(read_only=True, default=None)

    class Meta:
        model = RequestAssignment
        fields = ['id', 'cycle_no', 'assigned_by_name', 'assigned_at', 'released_at', 'released_by_name',
                  'part_available_at', 'personnel', 'result']


def it_personnel():
    return User.objects.filter(role=Role.IT_PERSONNEL, is_active=True)


def not_future(value):
    if value > timezone.localdate():
        raise serializers.ValidationError('This date can’t be in the future.')
    return value


class ReasonInput(serializers.Serializer):
    reason = serializers.CharField(allow_blank=True)  # emptiness checked in services with a clear message


class PersonnelInput(serializers.Serializer):
    personnel = serializers.PrimaryKeyRelatedField(many=True, queryset=it_personnel(), allow_empty=True,
                                                   error_messages={'does_not_exist': 'Pick active IT personnel only.'})

    def validate_personnel(self, value):
        return list(dict.fromkeys(value))  # drop duplicates, keep order


class ResumeInput(PersonnelInput):
    part_available_at = serializers.DateField(validators=[not_future])


class ResultInput(serializers.ModelSerializer):
    class Meta:
        model = JobResult
        fields = ['outcome', 'work_performed', 'technical_findings', 'recommendation', 'date_performed',
                  'date_returned', 'remarks']
        extra_kwargs = {f: {'validators': [not_future], 'error_messages': {'invalid': 'Enter a date.'}}
                        for f in ('date_performed', 'date_returned')}

    def validate(self, attrs):
        if attrs['date_returned'] < attrs['date_performed']:
            raise serializers.ValidationError({'date_returned': 'The form can’t come back before the work was done.'})
        return attrs


class PastInput(ResultInput):
    """What a past job request needs on top of the request's own fields."""
    tracking_no = serializers.CharField(max_length=20, allow_blank=True, default='')  # on the old form; blank = give one
    date_received = serializers.DateField(validators=[not_future], error_messages={'invalid': 'Enter a date.'})
    personnel = serializers.PrimaryKeyRelatedField(  # people who have since left may have done it
        many=True, queryset=User.objects.filter(role=Role.IT_PERSONNEL), allow_empty=False,
        error_messages={'does_not_exist': 'Pick IT personnel only.', 'empty': 'Pick who did the job.', 'required': 'Pick who did the job.'})

    class Meta(ResultInput.Meta):
        fields = ['tracking_no', 'date_received', 'personnel', 'work_performed', 'technical_findings',
                  'date_performed', 'date_returned', 'remarks']
        extra_kwargs = {**ResultInput.Meta.extra_kwargs,  # old forms don't always say
                        **{f: {'required': False, 'allow_blank': True} for f in ('work_performed', 'technical_findings')}}

    def validate_tracking_no(self, value):
        return value.upper()

    def validate_date_received(self, value):
        if value.year < 2000:  # a year typed as 26 arrives as 0026
            raise serializers.ValidationError('Check the year.')
        return value

    def validate_personnel(self, value):
        return list(dict.fromkeys(value))

    def validate(self, attrs):
        if attrs['date_performed'] < attrs['date_received']:
            raise serializers.ValidationError({'date_performed': 'The work can’t be done before the request was received.'})
        return super().validate(attrs)


class PrintLogSerializer(serializers.ModelSerializer):
    printed_by_name = serializers.CharField(source='printed_by.full_name', read_only=True)
    cycle_no = serializers.IntegerField(source='assignment.cycle_no', read_only=True, default=None)

    class Meta:
        model = PrintLog
        fields = ['id', 'document', 'cycle_no', 'printed_by_name', 'printed_at']


class JobRequestListSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source='department.name', read_only=True)
    category_names = serializers.SlugRelatedField(source='categories', slug_field='name', many=True, read_only=True)
    latest = serializers.SerializerMethodField()

    class Meta:
        model = JobRequest
        fields = ['id', 'tracking_no', 'client_name', 'department_name', 'category_names', 'status', 'description',
                  'created_at', 'closed_at', 'latest']

    def get_latest(self, job):
        """The current cycle, for the list cards: who has the job and when it was assigned, started or paused."""
        cycle = max(job.assignments.all(), key=lambda a: a.cycle_no, default=None)  # prefetched by the list view
        if cycle is None:
            return None
        result = getattr(cycle, 'result', None)
        return {'personnel': [p.personnel.full_name for p in cycle.personnel.all() if p.removed_at is None],
                'assigned_at': cycle.assigned_at, 'released_at': cycle.released_at,
                'recommendation': result.recommendation if result else '', 'paused_at': result.created_at if result else None}


class JobRequestSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source='department.name', read_only=True)
    categories = serializers.PrimaryKeyRelatedField(
        many=True, queryset=RequestCategory.objects.all(), allow_empty=False,
        error_messages={'empty': 'Pick at least one service.', 'required': 'Pick at least one service.'})
    category_names = serializers.SlugRelatedField(source='categories', slug_field='name', many=True, read_only=True)
    created_by_name = serializers.CharField(source='created_by.full_name', read_only=True)
    history = HistorySerializer(many=True, read_only=True)
    approval = ApprovalSerializer(read_only=True, default=None)
    assignments = AssignmentSerializer(many=True, read_only=True)
    print_logs = PrintLogSerializer(many=True, read_only=True)
    actions = serializers.SerializerMethodField()
    turnaround_hours = serializers.SerializerMethodField()

    class Meta:
        model = JobRequest
        fields = ['id', 'uuid', 'tracking_no', 'status', 'client_name', 'client_gender', 'client_position',
                  'client_contact', 'department', 'department_name', 'categories', 'category_names', 'other_service',
                  'description', 'time_to_accomplish', 'equipment_type', 'equipment_brand_model', 'serial_no',
                  'property_no', 'created_by_name', 'created_at', 'updated_at', 'closed_at', 'turnaround_hours',
                  'history', 'approval', 'assignments', 'print_logs', 'actions']
        read_only_fields = ['uuid', 'tracking_no', 'status', 'closed_at']
        extra_kwargs = {'client_gender': {'required': True, 'allow_blank': False}}

    def get_actions(self, job):
        return available_actions(job, self.context['request'].user)

    def get_turnaround_hours(self, job):
        # Same rule as the reports' completion time: encoded to COMPLETED, minus FOR_RECOMMENDATION pauses.
        return hours(timings(list(job.history.all()))['active'])

    def _check_active(self, value, field):
        # Inactive choices are fine on old requests, but can't be newly picked.
        current = getattr(self.instance, field, None)
        if not value.is_active and value != current:
            raise serializers.ValidationError(f'{value} is no longer active. Pick another.')
        return value

    def validate_department(self, value):
        return self._check_active(value, 'department')

    def validate_categories(self, value):
        current = set(self.instance.categories.all()) if self.instance else set()
        for c in value:
            if not c.is_active and c not in current:
                raise serializers.ValidationError(f'{c} is no longer active. Pick another.')
        return list(dict.fromkeys(value))  # drop repeats, keep order

    def validate(self, attrs):
        # "Other" needs its specification (as on the paper form); without "Other" none is kept.
        cats = attrs.get('categories', self.instance.categories.all() if self.instance else [])
        has_other = any(c.name.strip().lower() == 'other' for c in cats)
        spec = attrs.get('other_service', self.instance.other_service if self.instance else '').strip()
        if has_other and not spec:
            raise serializers.ValidationError({'other_service': 'Say what the other service is.'})
        attrs['other_service'] = spec if has_other else ''
        return attrs

    def validate_description(self, value):
        if not value.strip():
            raise serializers.ValidationError('Describe the problem or request.')
        return value.strip()

