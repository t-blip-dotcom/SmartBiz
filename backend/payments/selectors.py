"""Read-only money calculations. All 'how much has been paid' questions are answered here."""
from decimal import Decimal

from django.db.models import Case, DecimalField, F, Q, Sum, Value, When
from django.db.models.functions import Coalesce

from bookings.models import Appointment

COUNTED = ["verified", "partially_refunded", "refunded"]   # statuses that represent real money
ZERO = Value(Decimal("0.00"), output_field=DecimalField(max_digits=12, decimal_places=2))
_signed = Case(When(allocations__payment__kind="refund", then=-F("allocations__amount")),
               default=F("allocations__amount"), output_field=DecimalField(max_digits=12, decimal_places=2))


def with_paid(qs):
    """Adds net_paid (payments minus refunds) and amount_due to an appointment queryset."""
    return qs.annotate(
        net_paid=Coalesce(Sum(_signed, filter=Q(allocations__payment__status__in=COUNTED)), ZERO)
    ).annotate(amount_due=F("total_price") - F("net_paid"))


def net_paid(appointment):
    return with_paid(Appointment.objects.filter(pk=appointment.pk)).values_list("net_paid", flat=True).get()


def outstanding_qs(business, client=None):
    qs = Appointment.objects.filter(business=business, status="completed")
    if client:
        qs = qs.filter(client=client)
    return with_paid(qs).filter(amount_due__gt=0)


def client_financials(business, client_ids):
    rows = with_paid(Appointment.objects.filter(business=business, client_id__in=client_ids, status="completed")
                     ).values_list("client_id", "net_paid", "total_price")
    out = {}
    for cid, paid, total in rows:
        f = out.setdefault(cid, {"spent": Decimal("0"), "outstanding": Decimal("0")})
        f["spent"] += paid
        f["outstanding"] += max(total - paid, Decimal("0"))
    return out
