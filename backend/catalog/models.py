from decimal import ROUND_HALF_UP, Decimal

from django.db import models

from core.models import TenantModel


class ServiceCategory(TenantModel):
    name = models.CharField(max_length=80)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["business", "name"], name="uniq_service_category")]
        ordering = ["name"]

    def __str__(self):
        return self.name


class Service(TenantModel):
    FEE_TYPES = [("fixed", "Fixed amount"), ("percent", "Percentage of price")]
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    category = models.ForeignKey(ServiceCategory, null=True, blank=True, on_delete=models.SET_NULL)
    price = models.DecimalField(max_digits=12, decimal_places=2)
    duration_minutes = models.PositiveSmallIntegerField(default=60)
    is_active = models.BooleanField(default=True)
    fee_required = models.BooleanField(default=False)
    fee_type = models.CharField(max_length=10, choices=FEE_TYPES, default="fixed")
    fee_value = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    # Empty = any employee can do it. Otherwise only the listed employees.
    employees = models.ManyToManyField("businesses.Employee", blank=True, related_name="services")

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def booking_fee(self):
        if not self.fee_required:
            return Decimal("0.00")
        price, value = Decimal(str(self.price)), Decimal(str(self.fee_value))
        fee = value if self.fee_type == "fixed" else price * value / 100
        return min(fee, price).quantize(Decimal("0.01"), ROUND_HALF_UP)
