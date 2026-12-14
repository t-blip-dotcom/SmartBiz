"""Booking rules: availability, creating appointments, status changes, cancellation policy."""
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone

from businesses.models import Employee
from core.audit import audit
from core.dates import local_dt
from core.exceptions import DomainError
from core.permissions import has_perm
from payments import services as pay
from payments.selectors import net_paid

from .models import Appointment, AppointmentService

INACTIVE = ["cancelled", "no_show", "expired"]
Q2 = Decimal("0.01")


def expire_holds():
    """Frees unpaid online slots whose hold ran out (unless a payment is waiting to be verified)."""
    return (Appointment.objects.filter(status="pending_payment", hold_expires_at__lt=timezone.now())
            .exclude(allocations__payment__status="pending").update(status="expired"))


def fee_for(services_list, total):
    fee = sum((s.booking_fee() for s in services_list), Decimal("0.00"))
    return min(fee, total).quantize(Q2, ROUND_HALF_UP)


def eligible_employees(business, services_list, employee_id=None):
    allowed = {s.id: set(s.employees.values_list("id", flat=True)) for s in services_list}
    emps = Employee.objects.filter(business=business, is_active=True)
    if employee_id:
        emps = emps.filter(pk=employee_id)
    return [e for e in emps if all(not allowed[s.id] or e.id in allowed[s.id] for s in services_list)]


def available_slots(business, day, services_list, employee_id=None):
    expire_holds()
    st = business.settings
    if day.weekday() not in st.working_days or not services_list:
        return []
    emps = eligible_employees(business, services_list, employee_id)
    if not emps:
        return []
    dur = timedelta(minutes=sum(s.duration_minutes for s in services_list))
    open_dt, close_dt = local_dt(day, st.opening_time), local_dt(day, st.closing_time)
    busy = {e.id: [] for e in emps}
    for a in (Appointment.objects.filter(business=business, employee__in=emps, starts_at__lt=close_dt,
                                         ends_at__gt=open_dt).exclude(status__in=INACTIVE)):
        busy[a.employee_id].append((a.starts_at, a.ends_at))
    earliest = timezone.now() + timedelta(minutes=st.min_notice_minutes)
    slots, t = [], open_dt
    while t + dur <= close_dt:
        if t >= earliest:
            free = [e.id for e in emps if not any(s < t + dur and en > t for s, en in busy[e.id])]
            if free:
                slots.append({"start": t.isoformat(), "label": t.strftime("%H:%M"), "employee_ids": free})
        t += timedelta(minutes=st.slot_minutes)
    return slots


@transaction.atomic
def create_appointment(*, business, client, services_list, employee, starts_at, source, status,
                       user=None, hold=False, notes="", checked_in=False):
    if not services_list:
        raise DomainError("Choose at least one service.")
    if employee and employee not in eligible_employees(business, services_list, employee.id):
        raise DomainError(f"{employee.name} does not perform the selected service(s).")
    total = sum((Decimal(str(s.price)) for s in services_list), Decimal("0.00"))
    appt = Appointment(
        business=business, client=client, employee=employee, source=source, status=status,
        starts_at=starts_at, ends_at=starts_at + timedelta(minutes=sum(s.duration_minutes for s in services_list)),
        total_price=total, booking_fee_required=fee_for(services_list, total), notes=notes,
        created_by=user if getattr(user, "pk", None) else None,
        hold_expires_at=timezone.now() + timedelta(minutes=business.settings.hold_minutes) if hold else None,
        checked_in_at=timezone.now() if checked_in else None)
    try:
        with transaction.atomic():
            appt.save()
    except IntegrityError:
        raise DomainError("That time is no longer available for the selected employee.")
    AppointmentService.objects.bulk_create([
        AppointmentService(appointment=appt, service=s, service_name=s.name, price_at_booking=s.price,
                           duration_minutes=s.duration_minutes) for s in services_list])
    audit(business, user, "create", appt, {"source": source, "status": status, "total": str(total)})
    return appt


@transaction.atomic
def admin_create(*, business, membership, client, services_list, employee, starts_at, status, fee_payment=None,
                 notes=""):
    """Phone/WhatsApp/in-person booking made by staff. Status can differ from a client-paid booking."""
    if status not in ("pending_payment", "provisional", "confirmed"):
        raise DomainError("Choose pending payment, provisionally reserved or confirmed.")
    if not business.settings.allow_multiple_services and len(services_list) > 1:
        raise DomainError("This business allows one service per appointment.")
    user = membership.user
    appt = create_appointment(business=business, client=client, services_list=services_list, employee=employee,
                              starts_at=starts_at, source="admin", status=status, user=user, notes=notes)
    if fee_payment:
        pay.record_payment(business=business, user=user, client=client, amount=fee_payment["amount"],
                           kind="booking_fee", method=fee_payment["method"], reference=fee_payment.get("reference"),
                           allocations=[(appt, pay.money(fee_payment["amount"]))])
        appt.refresh_from_db()
    if (appt.status == "confirmed" and appt.booking_fee_required > 0 and net_paid(appt) < appt.booking_fee_required
            and not (membership.role == "owner" or business.settings.admin_can_confirm_unpaid)):
        raise DomainError("Your booking policy does not let staff confirm a booking before its fee is paid.")
    return appt


@transaction.atomic
def walk_in(*, business, user, client, services_list, employee):
    now = timezone.now().replace(second=0, microsecond=0)
    if employee is None:
        dur = timedelta(minutes=sum(s.duration_minutes for s in services_list))
        for e in eligible_employees(business, services_list):
            clash = Appointment.objects.filter(employee=e, starts_at__lt=now + dur, ends_at__gt=now) \
                .exclude(status__in=INACTIVE).exists()
            if not clash:
                employee = e
                break
    return create_appointment(business=business, client=client, services_list=services_list, employee=employee,
                              starts_at=now, source="walk_in", status="checked_in", user=user, checked_in=True)


def _move(appt, allowed, to, user, **fields):
    with transaction.atomic():
        a = Appointment.objects.select_for_update().get(pk=appt.pk)
        if a.status not in allowed:
            raise DomainError(f"This appointment is {a.get_status_display().lower()}; that action is not possible.")
        old = a.status
        a.status = to
        for k, v in fields.items():
            setattr(a, k, v)
        a.save()
        audit(a.business, user, f"status_{to}", a, {"from": old})
        return a


def check_in(appt, user):
    return _move(appt, ("provisional", "confirmed"), "checked_in", user, checked_in_at=timezone.now())


def start(appt, user):
    return _move(appt, ("checked_in",), "in_progress", user, started_at=timezone.now())


def complete(appt, user):
    now = timezone.now()
    a = Appointment.objects.get(pk=appt.pk)
    fields = {"completed_at": now}
    if now < a.ends_at:   # finished early: free the employee's remaining time for the next client
        fields["ends_at"] = max(now, a.starts_at + timedelta(minutes=1))
    return _move(appt, ("in_progress",), "completed", user, **fields)


def confirm(appt, user, membership, override=False):
    a = Appointment.objects.get(pk=appt.pk)
    if a.status not in ("pending_payment", "provisional"):
        raise DomainError("Only pending or provisional bookings can be confirmed.")
    if a.booking_fee_required > 0 and net_paid(a) < a.booking_fee_required:
        s = a.business.settings
        if not override:
            raise DomainError("The booking fee has not been paid and verified yet.")
        if not (membership.role == "owner" or s.admin_can_confirm_unpaid):
            raise DomainError("Your booking policy does not allow confirming without the fee.")
    return _move(appt, ("pending_payment", "provisional"), "confirmed", user, hold_expires_at=None)


def _apply_policy(appt, outcome, user, refund_percent=None):
    """Refund per the business's cancellation policy. Whatever is not refunded is kept (forfeited)."""
    paid = net_paid(appt)
    result = {"paid": paid, "refunded": Decimal("0.00"), "kept": paid}
    if paid <= 0:
        return result
    s = appt.business.settings
    if refund_percent is None:
        if outcome == "no_show":
            refund_percent = s.no_show_refund_percent
        else:
            hours = (appt.starts_at - timezone.now()).total_seconds() / 3600
            refund_percent = s.early_cancel_refund_percent if hours >= s.cancellation_notice_hours \
                else s.late_cancel_refund_percent
    refund = (paid * Decimal(refund_percent) / 100).quantize(Q2, ROUND_HALF_UP)
    if refund > 0:
        pay.create_refund(appointment=appt, amount=refund, user=user,
                          reason=f"Refund under cancellation policy ({refund_percent}%)")
    result.update(refunded=refund, kept=paid - refund, percent=refund_percent)
    return result


@transaction.atomic
def cancel(appt, user, reason="", refund_percent=None):
    a = _move(appt, ("pending_payment", "provisional", "confirmed"), "cancelled", user, cancel_reason=reason[:200])
    return a, _apply_policy(a, "cancelled", user, refund_percent)


@transaction.atomic
def no_show(appt, user, refund_percent=None):
    a = _move(appt, ("provisional", "confirmed"), "no_show", user)
    return a, _apply_policy(a, "no_show", user, refund_percent)


@transaction.atomic
def reschedule(appt, user, starts_at, employee=None):
    a = Appointment.objects.select_for_update().get(pk=appt.pk)
    if a.status not in ("pending_payment", "provisional", "confirmed"):
        raise DomainError("Only appointments that have not started can be rescheduled.")
    dur = a.ends_at - a.starts_at
    old = a.starts_at
    a.starts_at, a.ends_at = starts_at, starts_at + dur
    if employee:
        a.employee = employee
    try:
        with transaction.atomic():
            a.save()
    except IntegrityError:
        raise DomainError("That time is not available for this employee.")
    audit(a.business, user, "reschedule", a, {"from": old.isoformat(), "to": starts_at.isoformat()})
    return a
