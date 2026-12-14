from django.db import models

from core.models import TenantModel


class Client(TenantModel):
    full_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=15)          # normalised: 2547XXXXXXXX
    email = models.EmailField(blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["full_name"]
        constraints = [models.UniqueConstraint(fields=["business", "phone"], name="uniq_client_phone")]
        indexes = [models.Index(fields=["business", "full_name"])]

    def __str__(self):
        return f"{self.full_name} ({self.phone})"
