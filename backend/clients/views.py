from django.db.models import Count, Q
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from core.audit import audit
from core.mixins import TenantMixin
from payments.selectors import client_financials

from .models import Client
from .serializers import ClientSerializer


class ClientViewSet(TenantMixin, viewsets.ModelViewSet):
    queryset = Client.objects.all()
    serializer_class = ClientSerializer
    required_perms = {"*": ("manage_clients", "manage_bookings", "register_walkins", "record_payments")}
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        qs = super().get_queryset().annotate(
            visits=Count("appointments", filter=Q(appointments__status="completed"), distinct=True),
            cancellations=Count("appointments", filter=Q(appointments__status="cancelled"), distinct=True),
            no_shows=Count("appointments", filter=Q(appointments__status="no_show"), distinct=True),
        )
        qs = qs.order_by("full_name", "id")
        q = (self.request.query_params.get("search") or "").strip()
        if q:
            digits = "".join(c for c in q if c.isdigit())
            cond = Q(full_name__icontains=q)
            if digits:
                cond |= Q(phone__contains=digits.lstrip("0"))
            qs = qs.filter(cond)
        return qs

    def _attach_money(self, clients):
        fin = client_financials(self.request.business, [c.id for c in clients])
        for c in clients:
            f = fin.get(c.id, {})
            c.total_spent = f.get("spent", 0)
            c.outstanding = f.get("outstanding", 0)
        return clients

    def list(self, request, *args, **kwargs):
        page = self.paginate_queryset(self.filter_queryset(self.get_queryset()))
        self._attach_money(page)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    def retrieve(self, request, *args, **kwargs):
        obj = self.get_object()
        self._attach_money([obj])
        return Response(self.get_serializer(obj).data)

    def perform_create(self, serializer):
        obj = serializer.save(business=self.request.business)
        audit(self.request.business, self.request.user, "create", obj)

    def perform_update(self, serializer):
        obj = serializer.save()
        audit(self.request.business, self.request.user, "update", obj)
