"""
Deterministic financial calculations. Every figure comes from stored records.

Definitions (also shown to the owner in the app):
  Revenue earned   = total price of services COMPLETED in the period (by completion date).
  Collected        = verified payments received minus refunds paid, in the period (by payment date).
                     Booking fees and debt repayments are payments, never extra revenue.
  Outstanding      = unpaid balance on completed services (as of today).
  Expenses         = confirmed, non-voided expenses (by date incurred).
  Estimated profit = Revenue earned - Expenses. It ignores costs that are not recorded.
  Booking fees kept= money paid for cancelled / no-show appointments that was not refunded.
"""
import calendar
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Count, DecimalField, F, Q, Sum
from django.db.models.functions import Coalesce, TruncDate, TruncMonth, TruncWeek

from bookings.models import Appointment, AppointmentService
from businesses.models import Employee
from catalog.models import Service
from core.dates import local_dt, tz
from expenses.models import Expense
from payments.models import Payment
from payments.selectors import COUNTED, outstanding_qs, with_paid

ZERO = Decimal("0.00")


def fl(v):
    return float(v or 0)


def bounds(f, t):
    return local_dt(f), local_dt(t) + timedelta(days=1)


def month_end(d):
    return d.replace(day=calendar.monthrange(d.year, d.month)[1])


def prev_month_start(d):
    return (d.replace(day=1) - timedelta(days=1)).replace(day=1)


def previous_period(f, t):
    """Fair comparison period: previous month for month-based ranges, else the equal-length range before."""
    if f.day == 1 and t.month == f.month and t.year == f.year:
        pf = prev_month_start(f)
        pe = month_end(pf)
        return pf, pe if t == month_end(t) else pf.replace(day=min(t.day, pe.day))
    n = (t - f).days + 1
    return f - timedelta(days=n), f - timedelta(days=1)


def period_label(f, t):
    if f.day == 1 and t == month_end(f):
        return f.strftime("%B %Y")
    if f == t:
        return f.strftime("%d %b %Y").lstrip("0")
    return f"{f.day} {f.strftime('%b')} – {t.day} {t.strftime('%b %Y')}"


def revenue_total(b, f, t):
    s, e = bounds(f, t)
    return Appointment.objects.filter(business=b, status="completed", completed_at__gte=s, completed_at__lt=e) \
        .aggregate(v=Coalesce(Sum("total_price"), ZERO))["v"]


def collected_total(b, f, t):
    s, e = bounds(f, t)
    q = Payment.objects.filter(business=b, status__in=COUNTED, paid_at__gte=s, paid_at__lt=e)
    got = q.exclude(kind="refund").aggregate(v=Coalesce(Sum("amount"), ZERO))["v"]
    back = q.filter(kind="refund").aggregate(v=Coalesce(Sum("amount"), ZERO))["v"]
    return got - back


def expenses_total(b, f, t):
    return Expense.objects.filter(business=b, is_void=False, date_incurred__gte=f, date_incurred__lte=t) \
        .aggregate(v=Coalesce(Sum("amount"), ZERO))["v"]


def outstanding_total(b):
    return sum((a.amount_due for a in outstanding_qs(b)), ZERO)


def appointment_counts(b, f, t):
    s, e = bounds(f, t)
    c = Appointment.objects.filter(business=b, starts_at__gte=s, starts_at__lt=e).exclude(status="expired") \
        .aggregate(total=Count("id"), cancelled=Count("id", filter=Q(status="cancelled")),
                   no_show=Count("id", filter=Q(status="no_show")))
    c["completed"] = Appointment.objects.filter(business=b, status="completed", completed_at__gte=s,
                                                completed_at__lt=e).count()
    return c


def kept_fees(b, f, t):
    s, e = bounds(f, t)
    qs = with_paid(Appointment.objects.filter(business=b, status__in=("cancelled", "no_show"),
                                              starts_at__gte=s, starts_at__lt=e))
    return sum((a.net_paid for a in qs if a.net_paid > 0), ZERO)


def summary(b, f, t, outstanding=True):
    rev, exp = revenue_total(b, f, t), expenses_total(b, f, t)
    out = {"revenue": rev, "collected": collected_total(b, f, t), "expenses": exp, "profit": rev - exp,
           "kept_booking_fees": kept_fees(b, f, t), **appointment_counts(b, f, t)}
    if outstanding:
        out["outstanding"] = outstanding_total(b)
    return out


# ---- time series ---------------------------------------------------------------------------------
def pick_group(f, t, requested=None):
    if requested in ("day", "week", "month"):
        return requested
    n = (t - f).days + 1
    return "day" if n <= 31 else "week" if n <= 120 else "month"


def bucket_start(d, group):
    return d if group == "day" else d - timedelta(days=d.weekday()) if group == "week" else d.replace(day=1)


def bucket_list(f, t, group):
    out, d = [], bucket_start(f, group)
    while d <= t:
        out.append(d)
        d = d + timedelta(days=1) if group == "day" else d + timedelta(days=7) if group == "week" else \
            (d.replace(day=28) + timedelta(days=4)).replace(day=1)
    return out


def _trunc(field, group):
    return {"day": TruncDate, "week": TruncWeek, "month": TruncMonth}[group](field)


def _as_date(x):
    return x.astimezone(tz()).date() if hasattr(x, "astimezone") else x


def _series(qs, field, group, **agg):
    rows = qs.annotate(_b=_trunc(field, group)).values("_b").annotate(**agg)
    return {_as_date(r["_b"]): r for r in rows}


def time_series(b, f, t, group):
    s, e = bounds(f, t)
    rev = _series(Appointment.objects.filter(business=b, status="completed", completed_at__gte=s, completed_at__lt=e),
                  "completed_at", group, v=Sum("total_price"), n=Count("id"))
    exp = _series(Expense.objects.filter(business=b, is_void=False, date_incurred__gte=f, date_incurred__lte=t),
                  "date_incurred", group, v=Sum("amount"))
    coll = {}
    for kind_is_refund in (False, True):
        q = Payment.objects.filter(business=b, status__in=COUNTED, paid_at__gte=s, paid_at__lt=e)
        q = q.filter(kind="refund") if kind_is_refund else q.exclude(kind="refund")
        for k, r in _series(q, "paid_at", group, v=Sum("amount")).items():
            coll[k] = coll.get(k, ZERO) + (-r["v"] if kind_is_refund else r["v"])
    ap = _series(Appointment.objects.filter(business=b, starts_at__gte=s, starts_at__lt=e).exclude(status="expired"),
                 "starts_at", group, n=Count("id"), cancelled=Count("id", filter=Q(status="cancelled")),
                 no_show=Count("id", filter=Q(status="no_show")))
    out = []
    for d in bucket_list(f, t, group):
        r, x, a = rev.get(d), exp.get(d), ap.get(d)
        rv, ex = (r["v"] if r else ZERO), (x["v"] if x else ZERO)
        out.append({"date": d.isoformat(), "label": d.strftime("%b %Y") if group == "month" else d.strftime("%d %b").lstrip("0"),
                    "revenue": fl(rv), "expenses": fl(ex), "profit": fl(rv - ex), "collected": fl(coll.get(d)),
                    "completed": r["n"] if r else 0, "appointments": a["n"] if a else 0,
                    "cancelled": a["cancelled"] if a else 0, "no_show": a["no_show"] if a else 0})
    return out


def revenue_by_service(b, f, t):
    s, e = bounds(f, t)
    rows = (AppointmentService.objects.filter(appointment__business=b, appointment__status="completed",
                                              appointment__completed_at__gte=s, appointment__completed_at__lt=e)
            .values("service_name").annotate(v=Sum("price_at_booking")).order_by("-v"))
    return [{"name": r["service_name"], "value": fl(r["v"])} for r in rows]


def expenses_by_category(b, f, t):
    rows = (Expense.objects.filter(business=b, is_void=False, date_incurred__gte=f, date_incurred__lte=t)
            .values("category__name").annotate(v=Sum("amount")).order_by("-v"))
    return [{"name": r["category__name"], "value": fl(r["v"])} for r in rows]


def payment_methods(b, f, t):
    s, e = bounds(f, t)
    rows = (Payment.objects.filter(business=b, status__in=COUNTED, paid_at__gte=s, paid_at__lt=e)
            .exclude(kind="refund").values("method").annotate(v=Sum("amount")).order_by("-v"))
    return [{"name": r["method"], "value": fl(r["v"])} for r in rows]


# ---- service / employee performance --------------------------------------------------------------
def service_table(b, f, t, pf=None, pt=None):
    """Bookings/cancellations use the appointment date; completed/revenue use the completion date."""
    s, e = bounds(f, t)
    base = AppointmentService.objects.filter(appointment__business=b)
    booked = {r["service_id"]: r for r in base.filter(appointment__starts_at__gte=s, appointment__starts_at__lt=e)
              .exclude(appointment__status="expired").values("service_id")
              .annotate(bookings=Count("id"), cancelled=Count("id", filter=Q(appointment__status="cancelled")),
                        no_show=Count("id", filter=Q(appointment__status="no_show")))}

    def done_for(a, z):
        return {r["service_id"]: r for r in base.filter(
            appointment__status="completed", appointment__completed_at__gte=a, appointment__completed_at__lt=z)
            .values("service_id").annotate(completed=Count("id"), revenue=Sum("price_at_booking"))}

    done = done_for(s, e)
    prev = done_for(*bounds(pf, pt)) if pf else {}
    names = dict(Service.objects.filter(business=b).values_list("id", "name"))
    rows = []
    for sid in set(booked) | set(done):
        bk, dn = booked.get(sid, {}), done.get(sid, {})
        comp, canc, ns = dn.get("completed", 0), bk.get("cancelled", 0), bk.get("no_show", 0)
        finished = comp + canc + ns
        rev = dn.get("revenue") or ZERO
        pc = prev.get(sid, {}).get("completed", 0)
        trend = "new" if comp and not pc and pf else "flat"
        if pc >= 3 and comp <= pc * 0.8:
            trend = "declining"
        elif pc >= 3 and comp >= pc * 1.2:
            trend = "increasing"
        rows.append({"service_id": sid, "name": names.get(sid, "Unknown"), "bookings": bk.get("bookings", 0),
                     "completed": comp, "cancelled": canc, "no_show": ns, "revenue": fl(rev),
                     "avg_revenue": fl(rev / comp) if comp else 0,
                     "completion_rate": round(100 * comp / finished, 1) if finished else None,
                     "cancellation_rate": round(100 * canc / finished, 1) if finished else None,
                     "no_show_rate": round(100 * ns / finished, 1) if finished else None,
                     "previous_completed": pc, "trend": trend})
    return sorted(rows, key=lambda r: -r["revenue"])


def employee_table(b, f, t):
    s, e = bounds(f, t)
    done = {r["employee_id"]: r for r in Appointment.objects.filter(
        business=b, status="completed", completed_at__gte=s, completed_at__lt=e, employee__isnull=False)
        .values("employee_id").annotate(completed=Count("id"), revenue=Sum("total_price"))}
    ns = {r["employee_id"]: r["n"] for r in Appointment.objects.filter(
        business=b, status="no_show", starts_at__gte=s, starts_at__lt=e, employee__isnull=False)
        .values("employee_id").annotate(n=Count("id"))}
    names = dict(Employee.objects.filter(business=b).values_list("id", "name"))
    rows = [{"employee_id": i, "name": names.get(i, "?"), "completed": done.get(i, {}).get("completed", 0),
             "revenue": fl(done.get(i, {}).get("revenue")), "no_shows": ns.get(i, 0)} for i in set(done) | set(ns)]
    for r in rows:
        r["avg_revenue"] = r["revenue"] / r["completed"] if r["completed"] else 0
    return sorted(rows, key=lambda r: -r["revenue"])


def monthly_profitability(b, end, months=6):
    out, d = [], end.replace(day=1)
    starts = []
    for _ in range(months):
        starts.append(d)
        d = prev_month_start(d)
    for m in reversed(starts):
        last = month_end(m)
        rev, exp = revenue_total(b, m, last), expenses_total(b, m, last)
        out.append({"month": m.strftime("%b %Y"), "revenue": fl(rev), "expenses": fl(exp), "profit": fl(rev - exp),
                    "margin": round(float((rev - exp) / rev * 100), 1) if rev else None})
    return out


def debts_rows(b):
    rows = {}
    for cid, name, phone, due, done in outstanding_qs(b).values_list(
            "client_id", "client__full_name", "client__phone", "amount_due", "completed_at"):
        r = rows.setdefault(cid, {"name": name, "phone": phone, "outstanding": ZERO, "services": 0, "oldest": done})
        r["outstanding"] += due
        r["services"] += 1
        r["oldest"] = min(r["oldest"], done)
    return sorted(rows.values(), key=lambda r: -r["outstanding"])
