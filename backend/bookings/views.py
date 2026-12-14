from datetime import timedelta

from django.db.models import Q
from django.utils.dateparse import parse_datetime
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from businesses.models import Employee
from catalog.models import Service
from clients.models import Client
from clients.utils import normalize_phone
from core.dates import local_dt, parse_date
from core.exceptions import DomainError
from core.permissions import has_perm
from payments.selectors import with_paid

from . import services as svc
from .models import Appointment
from .serializers import AppointmentSerializer


def parse_dt(value):
    dt = parse_datetime(value or "")
    if not dt:
        raise DomainError("Choose a valid date and time.")
    return dt if dt.tzinfo else dt.replace(tzinfo=local_dt(dt.date()).tzinfo)


def pick_services(business, ids):
    ids = [int(i) for i in ids or [] if str(i).isdigit()]
    found = list(Service.objects.filter(business=business, id__in=ids, is_active=True))
    if not ids or len(found) != len(set(ids)):
        raise DomainError("One or more selected services are unavailable.")
    return found


def pick_employee(business, emp_id):
    if not emp_id:
        return None
    e = Employee.objects.filter(business=business, pk=emp_id, is_active=True).first()
    if not e:
        raise DomainError("That employee is not available.")
    return e


def pick_client(business, d):
    """Existing client by id, or create a new one from name + phone."""
    if d.get("client"):
        c = Client.objects.filter(business=business, pk=d["client"]).first()
        if not c:
            raise DomainError("Client not found.")
        return c
    new = d.get("new_client") or {}
    name = (new.get("full_name") or "").strip()
    if not name:
        raise DomainError("Select a client or enter the new client's name and phone number.")
    phone = normalize_phone(new.get("phone"))
    c, _ = Client.objects.get_or_create(business=business, phone=phone,
                                        defaults={"full_name": name, "email": new.get("email", "")})
    return c


class AppointmentViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = AppointmentSerializer
    queryset = Appointment.objects.all()
    required_perms = {
        "list": None, "retrieve": None, "check_in": None, "start": None, "complete": None, "flag_payment": None,
        "walk_in": ("manage_bookings", "register_walkins"), "*": "manage_bookings",
    }

    def get_queryset(self):
        r = self.request
        svc.expire_holds()
        qs = with_paid(Appointment.objects.filter(business=r.business)
                       .select_related("client", "employee").prefetch_related("lines"))
        p = r.query_params
        cashier_view = p.get("payment_flagged") == "1" and has_perm(r.membership, "record_payments")
        if not has_perm(r.membership, "manage_bookings") and not cashier_view:
            qs = qs.filter(employee=r.employee) if r.employee else qs.none()   # employees see only their own
        if p.get("date"):
            d = parse_date(p["date"])
            qs = qs.filter(starts_at__gte=local_dt(d), starts_at__lt=local_dt(d) + timedelta(days=1))
        if p.get("from"):
            qs = qs.filter(starts_at__gte=local_dt(parse_date(p["from"])))
        if p.get("to"):
            qs = qs.filter(starts_at__lt=local_dt(parse_date(p["to"])) + timedelta(days=1))
        if p.get("status"):
            qs = qs.filter(status__in=p["status"].split(","))
        for f in ("employee", "client", "source"):
            if p.get(f):
                qs = qs.filter(**{f: p[f]})
        if p.get("payment_flagged") == "1":
            qs = qs.filter(payment_flagged_at__isnull=False)
        if p.get("search"):
            qs = qs.filter(Q(client__full_name__icontains=p["search"]) | Q(client__phone__contains=p["search"]))
        return qs.order_by("starts_at")

    def _fresh(self, pk):
        return Response(self.get_serializer(self.get_queryset().get(pk=pk)).data)

    @action(detail=False, methods=["get"])
    def slots(self, request):
        day = parse_date(request.query_params.get("date"))
        sv = pick_services(request.business, request.query_params.get("service_ids", "").split(","))
        return Response(svc.available_slots(request.business, day, sv, request.query_params.get("employee_id")))

    def create(self, request):
        d, b = request.data, request.business
        appt = svc.admin_create(
            business=b, membership=request.membership, client=pick_client(b, d),
            services_list=pick_services(b, d.get("service_ids")), employee=pick_employee(b, d.get("employee")),
            starts_at=parse_dt(d.get("starts_at")), status=d.get("status", "provisional"),
            fee_payment=d.get("fee_payment") or None, notes=d.get("notes", ""))
        return self._fresh(appt.pk)

    @action(detail=False, methods=["post"])
    def walk_in(self, request):
        d, b = request.data, request.business
        sv = pick_services(b, d.get("service_ids"))
        if not b.settings.allow_multiple_services and len(sv) > 1:
            raise DomainError("This business allows one service per appointment.")
        appt = svc.walk_in(business=b, user=request.user, client=pick_client(b, d), services_list=sv,
                           employee=pick_employee(b, d.get("employee")))
        return self._fresh(appt.pk)

    @action(detail=True, methods=["post"])
    def check_in(self, request, pk=None):
        return self._fresh(svc.check_in(self.get_object(), request.user).pk)

    @action(detail=True, methods=["post"])
    def start(self, request, pk=None):
        return self._fresh(svc.start(self.get_object(), request.user).pk)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        return self._fresh(svc.complete(self.get_object(), request.user).pk)

    @action(detail=True, methods=["post"])
    def flag_payment(self, request, pk=None):
        from django.utils import timezone
        from core.audit import audit
        a = self.get_object()
        if a.status != "completed":
            raise DomainError("Flag payment as due once the service is completed.")
        a.payment_flagged_at = timezone.now()
        a.save(update_fields=["payment_flagged_at"])
        audit(request.business, request.user, "flag_payment_due", a)
        return self._fresh(a.pk)

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        a = svc.confirm(self.get_object(), request.user, request.membership, bool(request.data.get("override")))
        return self._fresh(a.pk)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        rp = request.data.get("refund_percent")
        a, res = svc.cancel(self.get_object(), request.user, request.data.get("reason", ""),
                            int(rp) if rp not in (None, "") else None)
        r = self._fresh(a.pk)
        r.data["policy_result"] = {k: str(v) for k, v in res.items()}
        return r

    @action(detail=True, methods=["post"])
    def no_show(self, request, pk=None):
        rp = request.data.get("refund_percent")
        a, res = svc.no_show(self.get_object(), request.user, int(rp) if rp not in (None, "") else None)
        r = self._fresh(a.pk)
        r.data["policy_result"] = {k: str(v) for k, v in res.items()}
        return r

    @action(detail=True, methods=["post"])
    def reschedule(self, request, pk=None):
        emp = pick_employee(request.business, request.data.get("employee"))
        a = svc.reschedule(self.get_object(), request.user, parse_dt(request.data.get("starts_at")), emp)
        return self._fresh(a.pk)
