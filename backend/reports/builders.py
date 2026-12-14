"""Each builder returns {title, period, summary:[(label,value)], columns:[...], rows:[[...]]}."""
from datetime import timedelta

from bookings.models import Appointment
from expenses.models import Expense
from insights import analytics as A
from insights.rules import kes
from payments.selectors import with_paid

NOTE = ("Revenue = completed services. Collected = verified payments minus refunds. Profit is an estimate "
        "based only on recorded expenses.")


def _head(title, f, t):
    return {"title": title, "period": A.period_label(f, t), "note": NOTE}


def financial(b, f, t):
    s = A.summary(b, f, t)
    rows = [[r["label"], r["revenue"], r["collected"], r["expenses"], r["profit"]]
            for r in A.time_series(b, f, t, A.pick_group(f, t, "month" if (t - f).days > 62 else "week"))]
    return {**_head("Financial performance report", f, t), "summary": [
        ("Revenue earned", kes(s["revenue"])), ("Payments collected", kes(s["collected"])),
        ("Outstanding client debts", kes(s["outstanding"])), ("Recorded expenses", kes(s["expenses"])),
        ("Estimated operating profit", kes(s["profit"])), ("Booking fees kept", kes(s["kept_booking_fees"]))],
        "columns": ["Period", "Revenue", "Collected", "Expenses", "Profit"], "rows": rows}


def revenue(b, f, t):
    rows = [[r["name"], r["value"]] for r in A.revenue_by_service(b, f, t)]
    return {**_head("Revenue report (by service)", f, t), "summary": [("Revenue earned", kes(A.revenue_total(b, f, t)))],
            "columns": ["Service", "Revenue"], "rows": rows}


def expenses(b, f, t):
    qs = Expense.objects.filter(business=b, is_void=False, date_incurred__gte=f, date_incurred__lte=t) \
        .select_related("category").order_by("date_incurred")
    rows = [[e.date_incurred.isoformat(), e.name, e.category.name, e.method, float(e.amount),
             "Verified from receipt" if e.source == "receipt" else "Manual"] for e in qs]
    return {**_head("Expense report", f, t), "summary": [("Total recorded expenses", kes(A.expenses_total(b, f, t)))],
            "columns": ["Date", "Expense", "Category", "Method", "Amount", "Verification"], "rows": rows}


def profitability(b, f, t):
    rows = [[m["month"], m["revenue"], m["expenses"], m["profit"], m["margin"] if m["margin"] is not None else "-"]
            for m in A.monthly_profitability(b, t, 12)]
    s = A.summary(b, f, t, outstanding=False)
    return {**_head("Profitability report", f, t), "summary": [
        ("Revenue earned", kes(s["revenue"])), ("Recorded expenses", kes(s["expenses"])),
        ("Estimated operating profit", kes(s["profit"]))],
        "columns": ["Month", "Revenue", "Expenses", "Profit", "Margin %"], "rows": rows}


def debts(b, f, t):
    d = A.debts_rows(b)
    rows = [[r["name"], r["phone"], r["services"], r["oldest"].date().isoformat(), float(r["outstanding"])] for r in d]
    return {**_head("Outstanding debt report (as of today)", f, t),
            "summary": [("Total outstanding", kes(sum(r["outstanding"] for r in d)))],
            "columns": ["Client", "Phone", "Unpaid services", "Oldest unpaid", "Owed"], "rows": rows}


def services(b, f, t):
    pf, pt = A.previous_period(f, t)
    rows = [[s["name"], s["bookings"], s["completed"], s["cancelled"], s["no_show"], s["revenue"], round(s["avg_revenue"], 2),
             s["completion_rate"] if s["completion_rate"] is not None else "-", s["trend"]]
            for s in A.service_table(b, f, t, pf, pt)]
    return {**_head("Service performance report", f, t), "summary": [],
            "columns": ["Service", "Bookings", "Completed", "Cancelled", "No-shows", "Revenue", "Avg revenue",
                        "Completion %", "Trend"], "rows": rows}


def appointments(b, f, t):
    s, e = A.bounds(f, t)
    qs = with_paid(Appointment.objects.filter(business=b, starts_at__gte=s, starts_at__lt=e).exclude(status="expired")
                   .select_related("client", "employee").prefetch_related("lines")).order_by("starts_at")
    rows = [[a.starts_at.astimezone(A.tz()).strftime("%Y-%m-%d %H:%M"), a.client.full_name,
             ", ".join(l.service_name for l in a.lines.all()), a.employee.name if a.employee else "-",
             a.get_source_display(), a.get_status_display(), float(a.total_price), float(a.net_paid)] for a in qs]
    c = A.appointment_counts(b, f, t)
    return {**_head("Appointment report", f, t), "summary": [
        ("Appointments", str(c["total"])), ("Completed", str(c["completed"])), ("Cancelled", str(c["cancelled"])),
        ("No-shows", str(c["no_show"]))],
        "columns": ["When", "Client", "Services", "Employee", "Source", "Status", "Price", "Paid"], "rows": rows}


def employees(b, f, t):
    rows = [[e["name"], e["completed"], e["revenue"], round(e["avg_revenue"], 2), e["no_shows"]]
            for e in A.employee_table(b, f, t)]
    return {**_head("Employee performance report", f, t), "summary": [],
            "columns": ["Employee", "Completed services", "Revenue", "Avg per service", "No-shows"], "rows": rows}


# report name -> (builder, permission needed)
REPORTS = {"financial": financial, "revenue": revenue, "expenses": expenses, "profitability": profitability,
           "debts": debts, "services": services, "appointments": appointments, "employees": employees}
