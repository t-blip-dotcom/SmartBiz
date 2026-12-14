from .models import AuditLog


def audit(business, user, action, obj, changes=None):
    AuditLog.objects.create(
        business=business, user=user if getattr(user, "pk", None) else None, action=action,
        model=obj.__class__.__name__, object_id=str(obj.pk), changes=changes or {},
    )
