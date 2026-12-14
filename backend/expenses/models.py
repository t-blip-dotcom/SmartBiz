from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.db import models
from django.db.models import Q

from core.models import TenantModel

private_storage = FileSystemStorage(location=settings.PRIVATE_MEDIA_ROOT)


class ExpenseCategory(TenantModel):
    name = models.CharField(max_length=80)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "expense categories"
        constraints = [models.UniqueConstraint(fields=["business", "name"], name="uniq_expense_category")]

    def __str__(self):
        return self.name


class Receipt(TenantModel):
    STATUSES = [("processing", "Processing"), ("awaiting_verification", "Awaiting verification"),
                ("failed", "Extraction failed"), ("confirmed", "Confirmed"), ("discarded", "Discarded")]
    file = models.FileField(storage=private_storage, upload_to="receipts/")
    original_name = models.CharField(max_length=200)
    content_type = models.CharField(max_length=60)
    status = models.CharField(max_length=24, choices=STATUSES, default="processing")
    extracted = models.JSONField(default=dict, blank=True)     # OCR output; only a suggestion
    suggested_category = models.CharField(max_length=80, blank=True)
    error = models.CharField(max_length=300, blank=True)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class Expense(TenantModel):
    SOURCES = [("manual", "Entered manually"), ("receipt", "Confirmed from receipt")]
    name = models.CharField(max_length=150)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    category = models.ForeignKey(ExpenseCategory, on_delete=models.PROTECT, related_name="expenses")
    date_incurred = models.DateField()
    method = models.CharField(max_length=30)
    description = models.TextField(blank=True)
    source = models.CharField(max_length=10, choices=SOURCES, default="manual")
    receipt = models.OneToOneField(Receipt, null=True, blank=True, on_delete=models.PROTECT, related_name="expense")
    is_void = models.BooleanField(default=False)     # expenses are voided, never deleted
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date_incurred", "-id"]
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name="expense_amount_positive")]
        indexes = [models.Index(fields=["business", "date_incurred"])]
