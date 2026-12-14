"""Public (no login) booking portal used by clients via the business's booking link."""
import re
from datetime import timedelta

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from businesses.models import Business, Employee
from catalog.models import Service
from clients.models import Client
from clients.utils import normalize_phone
from core.dates import parse_date, tz
from core.exceptions import DomainError
from payments import services as pay
from payments.models import Payment
from payments.selectors import with_paid

from . import services as svc
from .models import Appointment
from .views import parse_dt, pick_services


class PublicThrottle(AnonRateThrottle):
    scope = "public"


class BookingThrottle(AnonRateThrottle):
    scope = "booking"


class PublicBase(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [PublicThrottle]

    def biz(self, slug):
        return get_object_or_404(Business.objects.select_related("settings"), slug=slug, is_active=True)


def public_booking(appt):
    appt = with_paid(Appointment.objects.filter(pk=appt.pk)).prefetch_related("lines").select_related("employee").get()
    secs = 0
    if appt.status == "pending_payment" and appt.hold_expires_at:
        secs = max(int((appt.hold_expires_at - timezone.now()).total_seconds()), 0)
    awaiting = Payment.objects.filter(allocations__appointment=appt, status="pending").exists()
    return {
        "ref": str(appt.public_ref), "status": appt.status, "status_label": appt.get_status_display(),
        "starts_at": appt.starts_at, "employee": appt.employee.name if appt.employee else None,
        "services": [{"name": l.service_name, "price": l.price_at_booking} for l in appt.lines.all()],
        "total_price": appt.total_price, "booking_fee_required": appt.booking_fee_required,
        "paid": appt.net_paid, "balance_after_fee": appt.total_price - max(appt.booking_fee_required, appt.net_paid),
        "hold_seconds_left": secs, "payment_awaiting_verification": awaiting,
    }


class PublicBusinessView(PublicBase):
    def get(self, request, slug):
        b = self.biz(slug)
        s = b.settings
        return Response({
            "name": b.name, "description": b.description, "location": b.location, "phone": b.phone,
            "logo": request.build_absolute_uri(b.logo.url) if b.logo else None,
            "mpesa_till": s.mpesa_till, "payment_instructions": s.payment_instructions,
            "allow_multiple_services": s.allow_multiple_services, "hold_minutes": s.hold_minutes,
            "cancellation_notice_hours": s.cancellation_notice_hours,
            "early_cancel_refund_percent": s.early_cancel_refund_percent,
            "late_cancel_refund_percent": s.late_cancel_refund_percent,
            "no_show_refund_percent": s.no_show_refund_percent,
            "working_days": s.working_days,
            "services": [{"id": x.id, "name": x.name, "description": x.description, "price": x.price,
                          "duration_minutes": x.duration_minutes, "booking_fee": x.booking_fee(),
                          "category": x.category.name if x.category else "",
                          "employee_ids": list(x.employees.values_list("id", flat=True))}
                         for x in Service.objects.filter(business=b, is_active=True).select_related("category")],
            "employees": [{"id": e.id, "name": e.name} for e in Employee.objects.filter(business=b, is_active=True)],
        })


class PublicSlotsView(PublicBase):
    def get(self, request, slug):
        b = self.biz(slug)
        day = parse_date(request.query_params.get("date"))
        if not day:
            raise DomainError("Choose a date.")
        sv = pick_services(b, request.query_params.get("service_ids", "").split(","))
        slots = svc.available_slots(b, day, sv, request.query_params.get("employee_id") or None)
        return Response([{"start": s["start"], "label": s["label"]} for s in slots])


class PublicBookView(PublicBase):
    throttle_classes = [BookingThrottle]

    def post(self, request, slug):
        b = self.biz(slug)
        d = request.data
        name = (d.get("full_name") or "").strip()
        if not name:
            raise DomainError("Please enter your name.")
        phone = normalize_phone(d.get("phone"))
        sv = pick_services(b, d.get("service_ids"))
        if not b.settings.allow_multiple_services and len(sv) > 1:
            raise DomainError("Please choose one service.")
        start = parse_dt(d.get("starts_at"))
        slots = svc.available_slots(b, start.astimezone(tz()).date(), sv, d.get("employee_id") or None)
        match = next((s for s in slots if parse_dt(s["start"]) == start), None)
        if not match:
            raise DomainError("Sorry, that time was just taken. Please choose another.")
        emp_id = int(d["employee_id"]) if d.get("employee_id") else match["employee_ids"][0]
        client, _ = Client.objects.get_or_create(business=b, phone=phone,
                                                 defaults={"full_name": name, "email": d.get("email", "")})
        employee = Employee.objects.get(pk=emp_id, business=b)
        total = sum(s.price for s in sv)
        needs_fee = svc.fee_for(sv, total) > 0
        appt = svc.create_appointment(business=b, client=client, services_list=sv, employee=employee,
                                      starts_at=start, source="online",
                                      status="pending_payment" if needs_fee else "confirmed", hold=needs_fee)
        return Response(public_booking(appt), status=201)


class PublicBookingView(PublicBase):
    def get(self, request, slug, ref):
        b = self.biz(slug)
        appt = get_object_or_404(Appointment, business=b, public_ref=ref)
        svc.expire_holds()
        return Response(public_booking(appt))


class PublicPayView(PublicBase):
    """Client submits the M-Pesa code. The booking stays unconfirmed until staff verify it."""
    throttle_classes = [BookingThrottle]

    def post(self, request, slug, ref):
        b = self.biz(slug)
        appt = get_object_or_404(Appointment, business=b, public_ref=ref)
        svc.expire_holds()
        appt.refresh_from_db()
        if appt.status != "pending_payment":
            raise DomainError("This booking is not waiting for a payment (it may have expired).")
        code = (request.data.get("reference") or "").strip().upper()
        if not re.fullmatch(r"[A-Z0-9]{10}", code):
            raise DomainError("Enter the 10-character M-Pesa code from your confirmation message.")
        if Payment.objects.filter(allocations__appointment=appt, status__in=("pending", "failed")).count() >= 3:
            raise DomainError("Too many attempts. Please contact the business.")
        if "mpesa" not in b.settings.payment_methods:
            raise DomainError("M-Pesa payments are not enabled for this business.")
        pay.record_payment(business=b, user=None, client=appt.client, amount=appt.booking_fee_required,
                           kind="booking_fee", method="mpesa", reference=code, verified=False,
                           allocations=[(appt, appt.booking_fee_required)])
        return Response(public_booking(appt))
