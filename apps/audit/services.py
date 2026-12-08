from .models import ActivityLog


def log_activity(request, action, target=None, details=None, actor=None):
    if actor is None and request.user.is_authenticated:
        actor = request.user
    return ActivityLog.objects.create(
        actor=actor,
        action=action,
        target_type=target._meta.model_name if target is not None else '',
        target_id=str(target.pk) if target is not None else '',
        details=details or {},
        # shortcut: REMOTE_ADDR is Nginx's address behind the proxy; read X-Real-IP when deploying (Phase 7).
        ip_address=request.META.get('REMOTE_ADDR') or None,
    )
