from rest_framework import serializers

from .models import Department, JobRequest, RequestCategory, RequestStatusHistory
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


class JobRequestListSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source='department.name', read_only=True)
    category_name = serializers.CharField(source='category.name', read_only=True)

    class Meta:
        model = JobRequest
        fields = ['id', 'tracking_no', 'client_name', 'department_name', 'category_name', 'priority', 'status',
                  'created_at']


class JobRequestSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source='department.name', read_only=True)
    category_name = serializers.CharField(source='category.name', read_only=True)
    created_by_name = serializers.CharField(source='created_by.full_name', read_only=True)
    history = HistorySerializer(many=True, read_only=True)
    actions = serializers.SerializerMethodField()

    class Meta:
        model = JobRequest
        fields = ['id', 'uuid', 'tracking_no', 'status', 'client_name', 'client_position', 'client_contact',
                  'department', 'department_name', 'category', 'category_name', 'priority', 'description',
                  'equipment_type', 'equipment_brand_model', 'serial_no', 'property_no',
                  'created_by_name', 'created_at', 'updated_at', 'closed_at', 'history', 'actions']
        read_only_fields = ['uuid', 'tracking_no', 'status', 'closed_at']

    def get_actions(self, job):
        return available_actions(job, self.context['request'].user)

    def _check_active(self, value, field):
        # Inactive choices are fine on old requests, but can't be newly picked.
        current = getattr(self.instance, field, None)
        if not value.is_active and value != current:
            raise serializers.ValidationError(f'{value} is no longer active. Pick another.')
        return value

    def validate_department(self, value):
        return self._check_active(value, 'department')

    def validate_category(self, value):
        return self._check_active(value, 'category')

    def validate_description(self, value):
        if not value.strip():
            raise serializers.ValidationError('Describe the problem or request.')
        return value.strip()
