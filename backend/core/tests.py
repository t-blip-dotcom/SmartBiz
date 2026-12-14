"""End-to-end tests for the rules that must never break. Run: python manage.py test"""
from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from bookings.models import Appointment
from core.dates import local_dt

PW = "Str0ng-pass-123"


def next_working_day(days_ahead=2):
    d = date.today() + timedelta(days=days_ahead)
    while d.weekday() == 6:
        d += timedelta(days=1)
    return d


def at(d, hh, mm=0):
    from datetime import time
    return local_dt(d, time(hh, mm)).isoformat()


class Base(TestCase):
    def setUp(self):
        self.owner, self.slug = self.register("owner@a.test", "Alpha Salon")
        self.svc = self.owner.post("/api/services/", {
            "name": "Braiding", "price": "2000", "duration_minutes": 60, "fee_required": True,
            "fee_type": "fixed", "fee_value": "300"}, format="json").json()
        self.emp = self.owner.get("/api/employees/").json()[0]["id"]   # the owner is also an employee row

    def register(self, email, biz):
        c = APIClient()
        r = c.post("/api/auth/register/", {"business_name": biz, "full_name": "Test Owner", "email": email,
                                           "password": PW}, format="json")
        assert r.status_code == 201, r.content
        c.credentials(HTTP_AUTHORIZATION="Bearer " + r.json()["access"])
        return c, r.json()["slug"]

    def login(self, email):
        c = APIClient()
        r = c.post("/api/auth/login/", {"email": email, "password": PW}, format="json")
        c.credentials(HTTP_AUTHORIZATION="Bearer " + r.json()["access"])
        return c

    def walk_in(self, price_service=None, name="Walk Client", phone="0711000001", employee=None):
        return self.owner.post("/api/appointments/walk_in/", {
            "new_client": {"full_name": name, "phone": phone}, "service_ids": [(price_service or self.svc)["id"]],
            "employee": employee or self.emp}, format="json")

    def complete(self, appt_id):
        for step in ("start", "complete"):
            r = self.owner.post(f"/api/appointments/{appt_id}/{step}/")
            assert r.status_code == 200, r.content
        return r.json()

    def dash(self):
        today = date.today().isoformat()
        return self.owner.get(f"/api/dashboard/?from={today}&to={today}").json()["summary"]


class BookingFeeTests(Base):
    def test_online_booking_needs_verified_fee_and_fee_counts_once(self):
        c = APIClient()
        day = next_working_day()
        slots = c.get(f"/api/public/{self.slug}/slots/?date={day}&service_ids={self.svc['id']}").json()
        self.assertTrue(slots)
        r = c.post(f"/api/public/{self.slug}/book/", {"full_name": "Wanjiku", "phone": "0722 111 222",
                   "service_ids": [self.svc["id"]], "starts_at": slots[0]["start"]}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        b = r.json()
        self.assertEqual(b["status"], "pending_payment")
        self.assertEqual(Decimal(str(b["booking_fee_required"])), Decimal("300"))
        # client claims to have paid: still NOT confirmed
        r = c.post(f"/api/public/{self.slug}/booking/{b['ref']}/pay/", {"reference": "ABC1234XYZ"}, format="json")
        self.assertEqual(r.json()["status"], "pending_payment")
        self.assertTrue(r.json()["payment_awaiting_verification"])
        # same M-Pesa code cannot be reused
        r2 = c.post(f"/api/public/{self.slug}/booking/{b['ref']}/pay/", {"reference": "ABC1234XYZ"}, format="json")
        self.assertEqual(r2.status_code, 400)
        # staff verify -> confirmed
        pid = self.owner.get("/api/payments/?status=pending").json()["results"][0]["id"]
        self.assertEqual(self.owner.post(f"/api/payments/{pid}/verify/", {}, format="json").status_code, 200)
        appt = Appointment.objects.get(public_ref=b["ref"])
        self.assertEqual(appt.status, "confirmed")
        # service done: only the remaining 1700 is due; fee is not charged twice
        aid = appt.id
        self.owner.post(f"/api/appointments/{aid}/check_in/")
        done = self.complete(aid)
        self.assertEqual(Decimal(done["balance"]), Decimal("1700.00"))
        r = self.owner.post("/api/payments/", {"appointment": aid, "amount": "1700", "method": "cash"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        s = self.dash()
        self.assertEqual(s["revenue"], 2000)
        self.assertEqual(s["collected"], 2000)       # not 2300
        self.assertEqual(s["outstanding"], 0)
        # paying more than owed is rejected
        r = self.owner.post("/api/payments/", {"appointment": aid, "amount": "50", "method": "cash"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_unpaid_hold_expires_and_frees_the_slot(self):
        c, day = APIClient(), next_working_day()
        q = f"/api/public/{self.slug}/slots/?date={day}&service_ids={self.svc['id']}&employee_id={self.emp}"
        start = c.get(q).json()[0]["start"]
        body = {"full_name": "A", "phone": "0722111222", "service_ids": [self.svc["id"]], "starts_at": start,
                "employee_id": self.emp}
        self.assertEqual(c.post(f"/api/public/{self.slug}/book/", body, format="json").status_code, 201)
        body2 = {**body, "full_name": "B", "phone": "0733111222"}
        self.assertEqual(c.post(f"/api/public/{self.slug}/book/", body2, format="json").status_code, 400)  # taken
        Appointment.objects.update(hold_expires_at=timezone.now() - timedelta(minutes=1))
        self.assertEqual(c.post(f"/api/public/{self.slug}/book/", body2, format="json").status_code, 201)   # freed

    def test_admin_booking_statuses_and_double_booking(self):
        day = next_working_day()
        base = {"new_client": {"full_name": "Phone Client", "phone": "0700000001"}, "service_ids": [self.svc["id"]],
                "employee": self.emp, "starts_at": at(day, 10)}
        r = self.owner.post("/api/appointments/", {**base, "status": "provisional"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["status"], "provisional")
        r = self.owner.post("/api/appointments/", {**base, "new_client": {"full_name": "Other", "phone": "0700000002"},
                            "starts_at": at(day, 10, 30), "status": "pending_payment"}, format="json")
        self.assertEqual(r.status_code, 400)       # overlaps the first (same employee)
        # booking fee recorded at creation confirms the booking
        r = self.owner.post("/api/appointments/", {**base, "starts_at": at(day, 14), "status": "pending_payment",
                            "fee_payment": {"amount": "300", "method": "cash"}}, format="json")
        self.assertEqual(r.json()["status"], "confirmed")

    def test_cancellation_policy(self):
        day = next_working_day(5)
        mk = lambda hh, ph: self.owner.post("/api/appointments/", {
            "new_client": {"full_name": "C", "phone": ph}, "service_ids": [self.svc["id"]], "employee": self.emp,
            "starts_at": at(day, hh), "status": "pending_payment",
            "fee_payment": {"amount": "300", "method": "cash"}}, format="json").json()["id"]
        a1, a2 = mk(9, "0700000011"), mk(11, "0700000012")
        self.owner.patch("/api/business/settings/", {"early_cancel_refund_percent": 100,
                         "late_cancel_refund_percent": 0, "cancellation_notice_hours": 24}, format="json")
        r = self.owner.post(f"/api/appointments/{a1}/cancel/", {}, format="json").json()   # 5 days ahead: early
        self.assertEqual(r["policy_result"]["refunded"], "300.00")
        self.owner.patch("/api/business/settings/", {"cancellation_notice_hours": 24 * 10}, format="json")
        r = self.owner.post(f"/api/appointments/{a2}/cancel/", {}, format="json").json()   # too late now
        self.assertEqual(r["policy_result"]["kept"], "300.00")
        self.assertEqual(Decimal(str(self.owner.get(
            f"/api/dashboard/?from={date.today()}&to={day}").json()["summary"]["kept_booking_fees"])), Decimal("300"))


class MoneyTests(Base):
    def test_debt_repayment_is_not_revenue(self):
        a = self.walk_in().json()
        self.complete(a["id"])
        self.owner.post("/api/payments/", {"appointment": a["id"], "amount": "800", "method": "cash"}, format="json")
        s = self.dash()
        self.assertEqual((s["revenue"], s["collected"], s["outstanding"]), (2000, 800, 1200))
        debts = self.owner.get("/api/debts/").json()
        self.assertEqual(debts["total_outstanding"], "1200.00" if isinstance(debts["total_outstanding"], str) else 1200)
        r = self.owner.post("/api/debts/repay/", {"client": a["client"], "amount": "1200", "method": "mpesa",
                            "reference": "QWE1234567"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        s = self.dash()
        self.assertEqual((s["revenue"], s["collected"], s["outstanding"]), (2000, 2000, 0))   # revenue unchanged
        r = self.owner.post("/api/debts/repay/", {"client": a["client"], "amount": "1", "method": "cash"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_price_change_keeps_history(self):
        a = self.walk_in().json()
        self.complete(a["id"])
        self.owner.patch(f"/api/services/{self.svc['id']}/", {"price": "3500"}, format="json")
        self.assertEqual(self.dash()["revenue"], 2000)
        e2 = self.owner.post("/api/employees/", {"name": "Second Stylist"}, format="json").json()["id"]
        b = self.walk_in(name="Second", phone="0711000002", employee=e2).json()
        self.assertEqual(Decimal(b["total_price"]), Decimal("3500.00"))

    def test_tenant_isolation(self):
        other, _ = self.register("owner@b.test", "Beta Salon")
        a = self.walk_in().json()
        self.assertEqual(other.get("/api/clients/").json()["count"], 0)
        self.assertEqual(other.get(f"/api/appointments/{a['id']}/").status_code, 404)
        self.assertEqual(other.get(f"/api/services/{self.svc['id']}/").status_code, 404)
        r = other.post("/api/appointments/walk_in/", {"new_client": {"full_name": "x", "phone": "0711999999"},
                       "service_ids": [self.svc["id"]]}, format="json")
        self.assertEqual(r.status_code, 400)       # cannot use another business's service
        self.assertEqual(other.post("/api/payments/", {"appointment": a["id"], "amount": "100", "method": "cash"},
                                    format="json").status_code, 400)


class ReceiptAndPermissionTests(Base):
    def png(self):
        return SimpleUploadedFile("r.png", b"\x89PNG\r\n\x1a\n" + b"0" * 50, content_type="image/png")

    def test_receipt_is_never_saved_automatically(self):
        r = self.owner.post("/api/receipts/", {"file": self.png()}, format="multipart")
        self.assertEqual(r.status_code, 201, r.content)
        rc = r.json()
        self.assertEqual(rc["status"], "awaiting_verification")
        self.assertEqual(self.owner.get("/api/expenses/").json()["count"], 0)
        self.assertEqual(self.dash()["expenses"], 0)            # unconfirmed receipts are not expenses
        cats = self.owner.get("/api/expense-categories/").json()["results"]
        r = self.owner.post(f"/api/receipts/{rc['id']}/confirm/", {
            "name": "Hair products", "amount": "1500", "category": cats[0]["id"],
            "date_incurred": date.today().isoformat(), "method": "cash"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(self.dash()["expenses"], 1500)
        self.assertEqual(self.owner.get(f"/api/receipts/{rc['id']}/file/").status_code, 200)   # original preserved

    def test_upload_validation(self):
        bad = SimpleUploadedFile("evil.png", b"MZ not an image", content_type="image/png")
        self.assertEqual(self.owner.post("/api/receipts/", {"file": bad}, format="multipart").status_code, 400)

    @override_settings(OCR_PROVIDER="none")
    def test_failed_extraction_allows_manual_entry(self):
        rc = self.owner.post("/api/receipts/", {"file": self.png()}, format="multipart").json()
        self.assertEqual(rc["status"], "failed")
        cats = self.owner.get("/api/expense-categories/").json()["results"]
        r = self.owner.post(f"/api/receipts/{rc['id']}/confirm/", {
            "name": "Manual", "amount": "200", "category": cats[0]["id"],
            "date_incurred": date.today().isoformat(), "method": "cash"}, format="json")
        self.assertEqual(r.status_code, 201)

    def test_employee_permissions(self):
        r = self.owner.post("/api/employees/", {"name": "Amina Stylist", "email": "amina@a.test", "password": PW,
                            "role": "employee", "permissions": []}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        eid = r.json()["id"]
        emp = self.login("amina@a.test")
        a_mine = self.owner.post("/api/appointments/walk_in/", {"new_client": {"full_name": "Mine", "phone": "0711000005"},
                                 "service_ids": [self.svc["id"]], "employee": eid}, format="json").json()
        self.walk_in(name="Theirs", phone="0711000006")
        mine = emp.get("/api/appointments/").json()["results"]
        self.assertEqual([x["id"] for x in mine], [a_mine["id"]])      # sees only her own
        self.assertEqual(emp.post(f"/api/appointments/{a_mine['id']}/start/").status_code, 200)
        self.assertEqual(emp.post(f"/api/appointments/{a_mine['id']}/complete/").status_code, 200)
        self.assertEqual(emp.get("/api/dashboard/").status_code, 403)    # no finance access by default
        self.assertEqual(emp.post("/api/payments/", {"appointment": a_mine["id"], "amount": "100", "method": "cash"},
                                  format="json").status_code, 403)
        self.assertEqual(emp.get("/api/debts/").status_code, 403)
        # owner grants record_payments -> she can now record a payment, still no dashboard
        self.owner.patch(f"/api/employees/{eid}/", {"permissions": ["record_payments"]}, format="json")
        emp = self.login("amina@a.test")
        self.assertEqual(emp.post("/api/payments/", {"appointment": a_mine["id"], "amount": "100", "method": "cash"},
                                  format="json").status_code, 201)
        self.assertEqual(emp.get("/api/dashboard/").status_code, 403)


class ReportTests(Base):
    def test_reports_and_insights(self):
        a = self.walk_in().json()
        self.complete(a["id"])
        self.owner.post("/api/payments/", {"appointment": a["id"], "amount": "500", "method": "cash"}, format="json")
        q = f"?from={date.today().replace(day=1)}&to={date.today()}"
        for name in ("financial", "revenue", "expenses", "profitability", "debts", "services", "appointments", "employees"):
            self.assertEqual(self.owner.get(f"/api/reports/{name}/{q}").status_code, 200, name)
            for fmt, ctype in (("pdf", "application/pdf"), ("xlsx", "spreadsheetml")):
                r = self.owner.get(f"/api/reports/{name}/{q}&format={fmt}")
                self.assertEqual(r.status_code, 200, (name, fmt))
                self.assertIn(ctype, r["Content-Type"])
        data = self.owner.get(f"/api/insights/{q}").json()
        self.assertTrue(data["insights"])                       # at least the "not enough data" or outstanding insight
        self.assertTrue(any("outstanding" in i["text"] for i in data["insights"]))
