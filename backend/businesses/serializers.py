from rest_framework import serializers

from .models import Business, BusinessSettings


class BusinessSerializer(serializers.ModelSerializer):
    class Meta:
        model = Business
        fields = ["id", "name", "slug", "description", "location", "phone", "email", "logo"]
        read_only_fields = ["slug"]


class SettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = BusinessSettings
        exclude = ["id", "business"]

    def validate_working_days(self, v):
        if any(d < 0 or d > 6 for d in v):
            raise serializers.ValidationError("Days must be 0 (Monday) to 6 (Sunday).")
        return sorted(set(v))

    def validate(self, a):
        o = a.get("opening_time", getattr(self.instance, "opening_time", None))
        c = a.get("closing_time", getattr(self.instance, "closing_time", None))
        if o and c and c <= o:
            raise serializers.ValidationError("Closing time must be after opening time.")
        for f in ("early_cancel_refund_percent", "late_cancel_refund_percent", "no_show_refund_percent"):
            if f in a and a[f] > 100:
                raise serializers.ValidationError("Refund percentages cannot exceed 100.")
        if a.get("slot_minutes", 30) < 5:
            raise serializers.ValidationError("Slots must be at least 5 minutes.")
        return a
