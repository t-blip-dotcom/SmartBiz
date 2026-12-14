from rest_framework import serializers

from businesses.models import Employee
from core.mixins import TenantPK

from .models import Service, ServiceCategory


class ServiceCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ServiceCategory
        fields = ["id", "name"]


class ServiceSerializer(serializers.ModelSerializer):
    category = TenantPK(queryset=ServiceCategory.objects.all(), required=False, allow_null=True)
    employees = TenantPK(queryset=Employee.objects.all(), many=True, required=False)
    category_name = serializers.CharField(source="category.name", read_only=True, default="")
    booking_fee = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = Service
        fields = ["id", "name", "description", "category", "category_name", "price", "duration_minutes",
                  "is_active", "fee_required", "fee_type", "fee_value", "booking_fee", "employees"]

    def validate(self, a):
        g = lambda k, d=None: a.get(k, getattr(self.instance, k, d))
        if g("price", 0) < 0:
            raise serializers.ValidationError("Price cannot be negative.")
        if g("duration_minutes", 1) < 5:
            raise serializers.ValidationError("Duration must be at least 5 minutes.")
        if g("fee_required"):
            if g("fee_value", 0) <= 0:
                raise serializers.ValidationError("Enter the booking fee amount or percentage.")
            if g("fee_type") == "percent" and g("fee_value") > 100:
                raise serializers.ValidationError("A percentage fee cannot exceed 100.")
        return a
