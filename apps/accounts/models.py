from django.contrib.auth.models import AbstractUser, UserManager as BaseUserManager
from django.db import models


class Role(models.TextChoices):
    ADMIN = 'ADMIN', 'Admin'
    FRONT_DESK = 'FRONT_DESK', 'Front desk'
    IT_PERSONNEL = 'IT_PERSONNEL', 'IT personnel'


class UserManager(BaseUserManager):
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault('role', Role.ADMIN)
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    full_name = models.CharField(max_length=150)
    position = models.CharField(max_length=150, blank=True)
    contact_no = models.CharField(max_length=50, blank=True)
    role = models.CharField(max_length=20, choices=Role.choices)
    updated_at = models.DateTimeField(auto_now=True)  # date_joined serves as created_at

    objects = UserManager()
    REQUIRED_FIELDS = ['full_name']

    class Meta:
        db_table = 'users'
        ordering = ['full_name']

    def __str__(self):
        return self.full_name or self.username
