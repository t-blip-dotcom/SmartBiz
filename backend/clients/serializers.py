from rest_framework import serializers

from .models import Client
from .utils import normalize_phone


class ClientSerializer(serializers.ModelSerializer):
    total_spent = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True, default=0)
    outstanding = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True, default=0)
    visits = serializers.IntegerField(read_only=True, default=0)
    cancellations = serializers.IntegerField(read_only=True, default=0)
    no_shows = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Client
        fields = ["id", "full_name", "phone", "email", "notes", "created_at",
                  "total_spent", "outstanding", "visits", "cancellations", "no_shows"]
        read_only_fields = ["created_at"]
        validators = []   # uniqueness is checked below with a friendlier message

    def validate_phone(self, v):
        return normalize_phone(v)

    def validate(self, a):
        biz = self.context["request"].business
        phone = a.get("phone")
        if phone:
            q = Client.objects.filter(business=biz, phone=phone)
            if self.instance:
                q = q.exclude(pk=self.instance.pk)
            if q.exists():
                raise serializers.ValidationError("A client with this phone number already exists.")
        return a
