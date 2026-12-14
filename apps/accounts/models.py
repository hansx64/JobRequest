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
    # first_name and last_name come from AbstractUser; full_name is built from the parts on save, for display.
    middle_name = models.CharField(max_length=150, blank=True)
    full_name = models.CharField(max_length=150)
    position = models.CharField(max_length=150, blank=True)
    contact_no = models.CharField(max_length=50, blank=True)
    role = models.CharField(max_length=20, choices=Role.choices)
    updated_at = models.DateTimeField(auto_now=True)  # date_joined serves as created_at
    session_key = models.CharField(max_length=40, blank=True)  # the one current login (one device per account)

    objects = UserManager()
    REQUIRED_FIELDS = ['first_name', 'last_name']

    class Meta:
        db_table = 'users'
        ordering = ['full_name']

    def save(self, *args, **kwargs):
        if self.first_name or self.last_name:
            self.full_name = ' '.join(p for p in (self.first_name, self.middle_name, self.last_name) if p)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.full_name or self.username
