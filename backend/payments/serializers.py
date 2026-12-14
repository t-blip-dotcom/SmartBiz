from rest_framework import serializers

from .models import Payment


class PaymentSerializer(serializers.ModelSerializer):
    client_name = serializers.CharField(source="client.full_name", read_only=True)
    appointments = serializers.SerializerMethodField()
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    recorded_by_name = serializers.CharField(source="recorded_by.full_name", read_only=True, default="Client (online)")

    class Meta:
        model = Payment
        fields = ["id", "client", "client_name", "amount", "kind", "kind_label", "method", "reference", "status",
                  "status_label", "note", "paid_at", "recorded_by_name", "appointments", "refund_of"]

    def get_appointments(self, o):
        return [{"id": a.appointment_id, "amount": str(a.amount)} for a in o.allocations.all()]
