from decimal import Decimal

from rest_framework import serializers

from .models import Appointment, AppointmentService


class LineSerializer(serializers.ModelSerializer):
    class Meta:
        model = AppointmentService
        fields = ["service", "service_name", "price_at_booking", "duration_minutes"]


class AppointmentSerializer(serializers.ModelSerializer):
    client_name = serializers.CharField(source="client.full_name", read_only=True)
    client_phone = serializers.CharField(source="client.phone", read_only=True)
    employee_name = serializers.CharField(source="employee.name", read_only=True, default="")
    services = LineSerializer(source="lines", many=True, read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    paid = serializers.SerializerMethodField()
    balance = serializers.SerializerMethodField()
    fee_outstanding = serializers.SerializerMethodField()

    class Meta:
        model = Appointment
        fields = ["id", "public_ref", "client", "client_name", "client_phone", "employee", "employee_name",
                  "source", "status", "status_label", "starts_at", "ends_at", "hold_expires_at", "total_price",
                  "booking_fee_required", "paid", "balance", "fee_outstanding", "checked_in_at", "started_at",
                  "completed_at", "payment_flagged_at", "notes", "cancel_reason", "services"]

    def _paid(self, o):
        return getattr(o, "net_paid", Decimal("0.00"))

    def get_paid(self, o):
        return str(self._paid(o))

    def get_balance(self, o):
        return str(o.total_price - self._paid(o))

    def get_fee_outstanding(self, o):
        return str(max(o.booking_fee_required - self._paid(o), Decimal("0.00")))
