from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import Role, User


class UserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, trim_whitespace=False)

    class Meta:
        model = User
        fields = ['id', 'username', 'first_name', 'middle_name', 'last_name', 'full_name', 'position', 'contact_no', 'role', 'is_active',
                  'password', 'last_login', 'date_joined']
        read_only_fields = ['full_name', 'last_login', 'date_joined']
        extra_kwargs = {'role': {'required': True}, 'first_name': {'required': True, 'allow_blank': False},
                        'last_name': {'required': True, 'allow_blank': False}}

    def validate(self, attrs):
        request = self.context['request']
        if self.instance is None and not attrs.get('password'):
            raise serializers.ValidationError({'password': 'Password is required.'})
        if attrs.get('password'):
            try:
                validate_password(attrs['password'], user=self.instance)
            except DjangoValidationError as e:
                raise serializers.ValidationError({'password': e.messages})
        # The one admin must not lock themselves out.
        if self.instance is not None and self.instance.pk == request.user.pk:
            if attrs.get('is_active') is False:
                raise serializers.ValidationError({'is_active': 'You cannot deactivate your own account.'})
            if attrs.get('role', Role.ADMIN) != Role.ADMIN:
                raise serializers.ValidationError({'role': 'You cannot remove your own admin role.'})
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        instance = super().update(instance, validated_data)
        if password:
            instance.set_password(password)
            instance.save(update_fields=['password'])
        return instance


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)  # like the model: a failed sign-in is logged with what was typed
    password = serializers.CharField(trim_whitespace=False)


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(trim_whitespace=False)
    new_password = serializers.CharField(trim_whitespace=False)

    def validate_current_password(self, value):
        if not self.context['request'].user.check_password(value):
            raise serializers.ValidationError('Current password is incorrect.')
        return value

    def validate_new_password(self, value):
        validate_password(value, user=self.context['request'].user)
        return value
