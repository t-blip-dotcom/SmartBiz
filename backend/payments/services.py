"""All writes to money records. Views never touch balances directly."""
from decimal import ROUND_HALF_UP, Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone

from bookings.models import Appointment
from core.audit import audit
from core.exceptions import DomainError

from .models import Payment, PaymentAllocation
from .selectors import net_paid, outstanding_qs

Q2 = Decimal("0.01")


def money(v):
    try:
        d = Decimal(str(v)).quantize(Q2, ROUND_HALF_UP)
    except Exception:
        raise DomainError("Enter a valid amount.")
    if d <= 0:
        raise DomainError("The amount must be greater than zero.")
    return d


def _check_room(appt, amount, exclude_payment=None):
    paid = net_paid(appt)
    if exclude_payment is not None:   # a pending payment being verified is not yet counted
        pass
    room = appt.total_price - paid
    if amount > room:
        raise DomainError(f"KSh {amount:,.2f} is more than the KSh {max(room, 0):,.2f} still owed on this appointment.")


def _clean_reference(ref, method):
    ref = (ref or "").strip().upper() or None
    return ref


@transaction.atomic
def record_payment(*, business, user, client, amount, kind, method, allocations, reference=None,
                   verified=True, paid_at=None, note=""):
    """allocations: list of (appointment, amount). Their total must equal the payment."""
    amount = money(amount)
    if kind not in ("booking_fee", "service_payment", "debt_repayment"):
        raise DomainError("Unknown payment type.")
    if method not in business.settings.payment_methods:
        raise DomainError("That payment method is not enabled for this business.")
    if sum(a for _, a in allocations) != amount:
        raise DomainError("The payment must be fully allocated to appointments.")
    appts = {}
    for appt, a in allocations:
        locked = Appointment.objects.select_for_update().get(pk=appt.pk, business=business)
        if locked.client_id != client.id:
            raise DomainError("That appointment belongs to a different client.")
        if kind == "debt_repayment" and locked.status != "completed":
            raise DomainError("Only completed services can be repaid as debt.")
        if locked.status in ("cancelled", "no_show", "expired") and kind != "booking_fee":
            raise DomainError("This appointment is not active.")
        if verified:
            _check_room(locked, a)
        appts[locked.pk] = locked
    try:
        with transaction.atomic():
            p = Payment.objects.create(
                business=business, client=client, amount=amount, kind=kind, method=method,
                reference=_clean_reference(reference, method), status="verified" if verified else "pending",
                recorded_by=user if getattr(user, "pk", None) else None,
                verified_by=user if verified and getattr(user, "pk", None) else None,
                paid_at=paid_at or timezone.now(), note=note[:200])
    except IntegrityError:
        raise DomainError("This payment reference has already been recorded.")
    PaymentAllocation.objects.bulk_create(
        [PaymentAllocation(payment=p, appointment=appts[a.pk], amount=amt) for a, amt in allocations])
    audit(business, user, "record_payment", p, {"amount": str(amount), "kind": kind, "verified": verified})
    if verified:
        _after_verified(p, user)
    return p


def _after_verified(payment, user):
    for al in payment.allocations.select_related("appointment"):
        a = Appointment.objects.select_for_update().get(pk=al.appointment_id)
        paid = net_paid(a)
        changed = []
        if a.status in ("pending_payment", "provisional") and a.booking_fee_required > 0 \
                and paid >= a.booking_fee_required:
            a.status, a.hold_expires_at = "confirmed", None
            changed += ["status", "hold_expires_at"]
        if a.payment_flagged_at and paid >= a.total_price:
            a.payment_flagged_at = None
            changed.append("payment_flagged_at")
        if changed:
            a.save(update_fields=changed)
            audit(a.business, user, "payment_updated_status", a, {"status": a.status})


@transaction.atomic
def verify_payment(payment, user, amount=None):
    payment = Payment.objects.select_for_update().get(pk=payment.pk)
    if payment.status != "pending":
        raise DomainError("Only pending payments can be verified.")
    allocs = list(payment.allocations.select_related("appointment"))
    if amount is not None and money(amount) != payment.amount:
        # Staff compared with the M-Pesa statement and the amount differs: correct it (audited).
        new = money(amount)
        if len(allocs) != 1:
            raise DomainError("Only single-appointment payments can have their amount corrected.")
        audit(payment.business, user, "correct_amount", payment, {"from": str(payment.amount), "to": str(new)})
        payment.amount = new
        allocs[0].amount = new
        allocs[0].save(update_fields=["amount"])
    for al in allocs:
        _check_room(al.appointment, al.amount)
    payment.status, payment.verified_by = "verified", user
    payment.save(update_fields=["status", "verified_by", "amount"])
    audit(payment.business, user, "verify_payment", payment)
    _after_verified(payment, user)
    return payment


@transaction.atomic
def fail_payment(payment, user, reason=""):
    payment = Payment.objects.select_for_update().get(pk=payment.pk)
    if payment.status != "pending":
        raise DomainError("Only pending payments can be rejected.")
    payment.status, payment.note = "failed", (reason or payment.note)[:200]
    payment.save(update_fields=["status", "note"])
    audit(payment.business, user, "reject_payment", payment, {"reason": reason})
    return payment


@transaction.atomic
def create_refund(*, appointment, amount, user, reason=""):
    """Money returned to the client. Recorded as its own row so history is never edited."""
    appt = Appointment.objects.select_for_update().get(pk=appointment.pk)
    amount = money(amount)
    if amount > net_paid(appt):
        raise DomainError("You cannot refund more than the client has paid for this appointment.")
    original = (Payment.objects.filter(allocations__appointment=appt, status__in=("verified", "partially_refunded"))
                .exclude(kind="refund").order_by("-amount").first())
    if not original:
        raise DomainError("There is no verified payment to refund.")
    r = Payment.objects.create(
        business=appt.business, client=appt.client, amount=amount, kind="refund", method=original.method,
        status="verified", refund_of=original, note=reason[:200], recorded_by=user if getattr(user, "pk", None) else None,
        verified_by=user if getattr(user, "pk", None) else None, paid_at=timezone.now())
    PaymentAllocation.objects.create(payment=r, appointment=appt, amount=amount)
    refunded = sum(x.amount for x in original.refunds.filter(status="verified"))
    original.status = "refunded" if refunded >= original.amount else "partially_refunded"
    original.save(update_fields=["status"])
    audit(appt.business, user, "refund", r, {"amount": str(amount), "appointment": appt.pk})
    return r


@transaction.atomic
def repay_debt(*, business, user, client, amount, method, reference=None, appointment=None, note=""):
    """Allocates a repayment to the client's oldest unpaid completed services first (never counted as revenue)."""
    amount = money(amount)
    qs = outstanding_qs(business, client)
    if appointment:
        qs = qs.filter(pk=appointment.pk)
    qs = qs.order_by("completed_at", "id")
    left, allocs = amount, []
    for a in qs:
        if left <= 0:
            break
        part = min(left, a.amount_due)
        allocs.append((a, part))
        left -= part
    if left > 0:
        owed = sum(a.amount_due for a in qs)
        raise DomainError(f"The client only owes KSh {owed:,.2f}.")
    return record_payment(business=business, user=user, client=client, amount=amount, kind="debt_repayment",
                          method=method, reference=reference, allocations=allocs, note=note)
