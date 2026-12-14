from django.conf import settings
from django.db import models


class TenantModel(models.Model):
    """Every business-owned table inherits this, so every row has a business_id."""
    business = models.ForeignKey("businesses.Business", on_delete=models.PROTECT, related_name="+")

    class Meta:
        abstract = True


class AuditLog(TenantModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    action = models.CharField(max_length=60)
    model = models.CharField(max_length=60)
    object_id = models.CharField(max_length=40)
    changes = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["business", "model", "object_id"])]
