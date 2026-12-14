import uuid

from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField, RangeBoundary, RangeOperators
from django.db import models
from django.db.models import Func, Q

from core.models import TenantModel


class TsTzRange(Func):
    function = "TSTZRANGE"
    output_field = DateTimeRangeField()


class Appointment(TenantModel):
    SOURCES = [("online", "Online booking"), ("admin", "Created by staff"), ("walk_in", "Walk-in")]
    STATUSES = [
        ("pending_payment", "Pending payment"), ("provisional", "Provisionally reserved"),
        ("confirmed", "Confirmed"), ("checked_in", "Checked in"), ("in_progress", "In progress"),
        ("completed", "Completed"), ("cancelled", "Cancelled"), ("no_show", "No-show"),
        ("expired", "Expired (unpaid hold released)"),
    ]
    public_ref = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    client = models.ForeignKey("clients.Client", on_delete=models.PROTECT, related_name="appointments")
    employee = models.ForeignKey("businesses.Employee", null=True, blank=True, on_delete=models.PROTECT,
                                 related_name="appointments")
    source = models.CharField(max_length=10, choices=SOURCES)
    status = models.CharField(max_length=20, choices=STATUSES)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    hold_expires_at = models.DateTimeField(null=True, blank=True)
    total_price = models.DecimalField(max_digits=12, decimal_places=2)          # snapshot of line prices
    booking_fee_required = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    checked_in_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    payment_flagged_at = models.DateTimeField(null=True, blank=True)   # staff asked the cashier/owner to collect
    notes = models.TextField(blank=True)
    cancel_reason = models.CharField(max_length=200, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["starts_at"]
        constraints = [
            models.CheckConstraint(condition=Q(ends_at__gt=models.F("starts_at")), name="appt_end_after_start"),
            models.CheckConstraint(condition=Q(total_price__gte=0), name="appt_price_nonneg"),
            # Database-level double-booking protection for each employee.
            ExclusionConstraint(
                name="no_employee_double_booking",
                expressions=[
                    ("employee", RangeOperators.EQUAL),
                    (TsTzRange("starts_at", "ends_at", RangeBoundary()), RangeOperators.OVERLAPS),
                ],
                condition=Q(employee__isnull=False) & ~Q(status__in=["cancelled", "no_show", "expired"]),
            ),
        ]
        indexes = [
            models.Index(fields=["business", "starts_at"]),
            models.Index(fields=["business", "status"]),
            models.Index(fields=["business", "completed_at"]),
        ]


class AppointmentService(models.Model):
    appointment = models.ForeignKey(Appointment, on_delete=models.CASCADE, related_name="lines")
    service = models.ForeignKey("catalog.Service", on_delete=models.PROTECT, related_name="+")
    service_name = models.CharField(max_length=120)                       # snapshot
    price_at_booking = models.DecimalField(max_digits=12, decimal_places=2)   # snapshot
    duration_minutes = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(price_at_booking__gte=0), name="line_price_nonneg")]
