from datetime import timedelta
from decimal import Decimal

from django.db.models import Q
from django.utils import timezone
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from bookings.models import Appointment
from clients.models import Client
from core.dates import local_dt, parse_date
from core.exceptions import DomainError

from . import services as svc
from .models import Payment
from .selectors import outstanding_qs, with_paid
from .serializers import PaymentSerializer

FIN = ("view_finances", "record_payments")


class PaymentViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Payments are never edited or deleted: mistakes are fixed with a refund or a corrected verification."""
    serializer_class = PaymentSerializer
    queryset = Payment.objects.all()
    required_perms = {"list": FIN, "retrieve": FIN, "*": "record_payments"}

    def get_queryset(self):
        qs = (Payment.objects.filter(business=self.request.business).select_related("client", "recorded_by")
              .prefetch_related("allocations"))
        p = self.request.query_params
        if p.get("from"):
            qs = qs.filter(paid_at__gte=local_dt(parse_date(p["from"])))
        if p.get("to"):
            qs = qs.filter(paid_at__lt=local_dt(parse_date(p["to"])) + timedelta(days=1))
        for f in ("method", "status", "kind", "client"):
            if p.get(f):
                qs = qs.filter(**{f: p[f]})
        if p.get("appointment"):
            qs = qs.filter(allocations__appointment=p["appointment"])
        if p.get("search"):
            qs = qs.filter(Q(client__full_name__icontains=p["search"]) | Q(reference__icontains=p["search"]))
        return qs

    def create(self, request):
        d, b = request.data, request.business
        appt = Appointment.objects.filter(business=b, pk=d.get("appointment")).select_related("client").first()
        if not appt:
            raise DomainError("Choose the appointment this payment is for.")
        kind = d.get("kind") or ("debt_repayment" if appt.status == "completed" else "service_payment")
        p = svc.record_payment(
            business=b, user=request.user, client=appt.client, amount=d.get("amount"), kind=kind,
            method=d.get("method", ""), reference=d.get("reference"), note=d.get("note", ""),
            verified=d.get("verified", True) is not False, allocations=[(appt, svc.money(d.get("amount")))])
        return Response(PaymentSerializer(p).data, status=201)

    @action(detail=True, methods=["post"])
    def verify(self, request, pk=None):
        p = svc.verify_payment(self.get_object(), request.user, request.data.get("amount"))
        return Response(PaymentSerializer(p).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        p = svc.fail_payment(self.get_object(), request.user, request.data.get("reason", ""))
        return Response(PaymentSerializer(p).data)

    @action(detail=False, methods=["post"])
    def refund(self, request):
        appt = Appointment.objects.filter(business=request.business, pk=request.data.get("appointment")).first()
        if not appt:
            raise DomainError("Appointment not found.")
        r = svc.create_refund(appointment=appt, amount=request.data.get("amount"), user=request.user,
                              reason=request.data.get("reason", ""))
        return Response(PaymentSerializer(r).data, status=201)


class DebtListView(APIView):
    required_perms = {"*": FIN}

    def get(self, request):
        b = request.business
        cutoff = timezone.now() - timedelta(days=b.settings.debt_due_days)
        rows = {}
        for cid, name, phone, due, done in outstanding_qs(b).values_list(
                "client_id", "client__full_name", "client__phone", "amount_due", "completed_at"):
            r = rows.setdefault(cid, {"client": cid, "name": name, "phone": phone, "outstanding": Decimal("0"),
                                      "overdue": Decimal("0"), "services": 0, "oldest": done})
            r["outstanding"] += due
            r["services"] += 1
            r["oldest"] = min(r["oldest"], done)
            if done < cutoff:
                r["overdue"] += due
        out = sorted(rows.values(), key=lambda r: -r["outstanding"])
        return Response({"total_outstanding": sum((r["outstanding"] for r in out), Decimal("0")),
                         "total_overdue": sum((r["overdue"] for r in out), Decimal("0")), "clients": out})


class StatementView(APIView):
    required_perms = {"*": FIN}

    def get(self, request, client_id):
        c = Client.objects.filter(business=request.business, pk=client_id).first()
        if not c:
            return Response(status=404)
        appts = with_paid(Appointment.objects.filter(business=request.business, client=c)
                          .exclude(status__in=("expired",)).prefetch_related("lines")).order_by("-starts_at")
        lines = [{"id": a.id, "date": a.starts_at, "status": a.status,
                  "services": ", ".join(l.service_name for l in a.lines.all()),
                  "price": a.total_price, "paid": a.net_paid, "balance": a.total_price - a.net_paid}
                 for a in appts]
        owed = sum((l["balance"] for l in lines if l["status"] == "completed" and l["balance"] > 0), Decimal("0"))
        pays = Payment.objects.filter(business=request.business, client=c).prefetch_related("allocations")
        return Response({"client": {"id": c.id, "name": c.full_name, "phone": c.phone}, "outstanding": owed,
                         "appointments": lines, "payments": PaymentSerializer(pays, many=True).data})


class RepayView(APIView):
    required_perms = {"*": "record_payments"}

    def post(self, request):
        d, b = request.data, request.business
        c = Client.objects.filter(business=b, pk=d.get("client")).first()
        if not c:
            raise DomainError("Client not found.")
        appt = Appointment.objects.filter(business=b, pk=d.get("appointment")).first() if d.get("appointment") else None
        p = svc.repay_debt(business=b, user=request.user, client=c, amount=d.get("amount"),
                           method=d.get("method", ""), reference=d.get("reference"), appointment=appt,
                           note=d.get("note", ""))
        return Response(PaymentSerializer(p).data, status=201)
