from django.db import models

from .models import ActivityLog


def client_ip(request):
    # Nginx sets X-Real-IP (see deploy/nginx.conf); without it, REMOTE_ADDR is the direct client.
    return request.META.get('HTTP_X_REAL_IP') or request.META.get('REMOTE_ADDR') or None


def log_activity(request, action, target=None, details=None, actor=None):
    if actor is None and request.user.is_authenticated:
        actor = request.user
    return ActivityLog.objects.create(
        actor=actor,
        action=action,
        target_type=target._meta.model_name if target is not None else '',
        target_id=str(target.pk) if target is not None else '',
        details=details or {},
        ip_address=client_ip(request),
    )


def field_changes(instance, data, skip=()):
    """{field: [old, new]} for each value in `data` that differs from `instance`. Call before saving."""
    plain = lambda v: str(v) if isinstance(v, models.Model) else v  # noqa: E731
    return {f: [plain(getattr(instance, f)), plain(v)] for f, v in data.items()
            if f not in skip and getattr(instance, f) != v}
