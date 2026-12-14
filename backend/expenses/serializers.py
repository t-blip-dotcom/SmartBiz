from datetime import date

from rest_framework import serializers

from .models import Expense, ExpenseCategory, Receipt


class ExpenseCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ExpenseCategory
        fields = ["id", "name"]


class ExpenseSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    verification = serializers.SerializerMethodField()
    receipt_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = Expense
        fields = ["id", "name", "amount", "category", "category_name", "date_incurred", "method", "description",
                  "source", "verification", "receipt_id", "is_void"]
        read_only_fields = ["source", "is_void"]

    def get_verification(self, o):
        return "Verified from receipt" if o.source == "receipt" else "Manual entry"

    def validate_amount(self, v):
        if v <= 0:
            raise serializers.ValidationError("The amount must be greater than zero.")
        return v

    def validate_date_incurred(self, v):
        if v > date.today():
            raise serializers.ValidationError("The date cannot be in the future.")
        return v

    def validate_category(self, c):
        if c.business_id != self.context["request"].business.id:
            raise serializers.ValidationError("Unknown category.")
        return c

    def validate_method(self, m):
        if m not in self.context["request"].business.settings.payment_methods:
            raise serializers.ValidationError("That payment method is not enabled for this business.")
        return m


class ReceiptSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    suggested_category_id = serializers.SerializerMethodField()

    class Meta:
        model = Receipt
        fields = ["id", "original_name", "content_type", "status", "status_label", "extracted",
                  "suggested_category", "suggested_category_id", "error", "created_at"]

    def get_suggested_category_id(self, o):
        c = ExpenseCategory.objects.filter(business=o.business, name__iexact=o.suggested_category).first()
        return c.id if c else None
