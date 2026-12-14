from django.conf import settings
from django.db import models
from django.db.models import Q

from core.models import TenantModel


class Payment(TenantModel):
    KINDS = [("booking_fee", "Booking fee"), ("service_payment", "Service payment"),
             ("debt_repayment", "Debt repayment"), ("refund", "Refund")]
    STATUSES = [("pending", "Pending"), ("verified", "Paid"), ("failed", "Failed"),
                ("refunded", "Refunded"), ("partially_refunded", "Partially refunded")]
    client = models.ForeignKey("clients.Client", on_delete=models.PROTECT, related_name="payments")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    kind = models.CharField(max_length=20, choices=KINDS)
    method = models.CharField(max_length=30)
    reference = models.CharField(max_length=60, null=True, blank=True)    # e.g. M-Pesa code
    status = models.CharField(max_length=20, choices=STATUSES)
    refund_of = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="refunds")
    note = models.CharField(max_length=200, blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="+")
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="+")
    paid_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-paid_at", "-id"]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="payment_amount_positive"),
            # One M-Pesa code can only be used once per business.
            models.UniqueConstraint(fields=["business", "reference"], name="uniq_payment_reference",
                                    condition=Q(reference__isnull=False)),
        ]
        indexes = [models.Index(fields=["business", "paid_at"]), models.Index(fields=["business", "status"])]


class PaymentAllocation(models.Model):
    """Which appointment a payment (or refund) is for. One payment can pay several appointments."""
    payment = models.ForeignKey(Payment, on_delete=models.CASCADE, related_name="allocations")
    appointment = models.ForeignKey("bookings.Appointment", on_delete=models.PROTECT, related_name="allocations")
    amount = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name="allocation_amount_positive")]
