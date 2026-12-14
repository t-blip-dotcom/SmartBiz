"""Creates a demo salon with ~2 months of realistic data so every screen has something to show."""
import random
import string
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import User
from accounts.views import DEFAULT_EXPENSE_CATEGORIES, DEFAULT_SERVICE_CATEGORIES
from bookings.models import Appointment, AppointmentService
from businesses.models import Business, BusinessSettings, Employee, Membership
from catalog.models import Service, ServiceCategory
from clients.models import Client
from core.dates import local_dt
from expenses.models import Expense, ExpenseCategory
from payments.models import Payment, PaymentAllocation

PW = "Demo-pass-123"
SERVICES = [("Braiding", "Hair", 2000, 180, 300), ("Hair wash & blow-dry", "Hair", 800, 45, 0),
            ("Hair treatment", "Hair", 1500, 60, 0), ("Hair colouring", "Hair", 3500, 120, 500),
            ("Haircut", "Barber", 500, 30, 0), ("Gel manicure", "Nails", 1200, 60, 200), ("Pedicure", "Nails", 1500, 60, 0)]
NAMES = ["Wanjiku Mwangi", "Achieng Otieno", "Mary Njeri", "Faith Wambui", "Grace Atieno", "Esther Kamau",
         "Lucy Akinyi", "Sarah Chebet", "Ann Muthoni", "Joy Naliaka", "Brenda Moraa", "Cynthia Wairimu",
         "Diana Nyambura", "Linet Jepkoech", "Mercy Wangari", "Purity Kerubo", "Ruth Adhiambo", "Salome Nekesa"]


def code():
    return "".join(random.choices(string.ascii_uppercase + string.digits, k=10))


class Command(BaseCommand):
    help = "Create demo data (login demo@smartbiz.test / Demo-pass-123)"

    def handle(self, *a, **o):
        random.seed(7)
        if User.objects.filter(email="demo@smartbiz.test").exists():
            self.stdout.write("Demo data already exists (demo@smartbiz.test). Nothing to do.")
            return
        owner = User.objects.create_user("demo@smartbiz.test", PW, first_name="Demo", last_name="Owner")
        biz = Business.objects.create(name="Glow Studio", slug="glow-studio", location="Westlands, Nairobi",
                                      description="Braiding, hair care and nails.", phone="0712345678")
        BusinessSettings.objects.create(business=biz, mpesa_till="Till 123456 (Glow Studio)",
                                        payment_instructions="Pay the booking fee to the till, then enter the M-Pesa code.")
        Membership.objects.create(business=biz, user=owner, role="owner")
        emps = [Employee.objects.create(business=biz, user=owner, name="Demo Owner")]
        for nm, email, perms in [("Amina Stylist", "amina@smartbiz.test", []),
                                 ("Brian Cashier", "brian@smartbiz.test", ["record_payments", "manage_clients"])]:
            u = User.objects.create_user(email, PW, first_name=nm.split()[0], last_name=nm.split()[1])
            Membership.objects.create(business=biz, user=u, role="employee", permissions=perms)
            emps.append(Employee.objects.create(business=biz, user=u, name=nm))
        cats = {n: ServiceCategory.objects.create(business=biz, name=n) for n in DEFAULT_SERVICE_CATEGORIES}
        svcs = []
        for name, cat, price, dur, fee in SERVICES:
            svcs.append(Service.objects.create(business=biz, name=name, category=cats[cat], price=price,
                                               duration_minutes=dur, fee_required=fee > 0, fee_type="fixed",
                                               fee_value=fee))
        ecat = {n: ExpenseCategory.objects.create(business=biz, name=n) for n in DEFAULT_EXPENSE_CATEGORIES}
        clients = [Client.objects.create(business=biz, full_name=n, phone=f"2547{random.randint(10000000, 29999999)}")
                   for n in NAMES]
        weights = [5, 4, 3, 2, 4, 3, 2]
        today = date.today()
        now = timezone.now()
        for back in range(60, -3, -1):
            day = today - timedelta(days=back)
            if day.weekday() == 6:
                continue
            for emp in emps:
                t = datetime.combine(day, time(9, 0))
                for _ in range(random.randint(1, 3)):
                    s = random.choices(svcs, weights)[0]
                    start = local_dt(day, time(t.hour, t.minute))
                    end = start + timedelta(minutes=s.duration_minutes)
                    t += timedelta(minutes=s.duration_minutes + 15)
                    if t.hour >= 18:
                        break
                    c = random.choice(clients)
                    fee = s.booking_fee()
                    future = start > now
                    r = random.random()
                    status = ("confirmed" if future else "completed" if r < 0.84 else "cancelled" if r < 0.93 else "no_show")
                    if future and back < 0 and random.random() < 0.3:
                        status = "pending_payment" if fee else "provisional"
                    appt = Appointment.objects.create(
                        business=biz, client=c, employee=emp, source=random.choice(["online", "admin", "walk_in"]),
                        status=status, starts_at=start, ends_at=end, total_price=s.price, booking_fee_required=fee,
                        completed_at=end if status == "completed" else None,
                        checked_in_at=start if status == "completed" else None,
                        hold_expires_at=None)
                    AppointmentService.objects.create(appointment=appt, service=s, service_name=s.name,
                                                      price_at_booking=s.price, duration_minutes=s.duration_minutes)
                    paid = Decimal("0")
                    if fee and status in ("completed", "confirmed", "cancelled", "no_show"):
                        self.pay(biz, c, appt, fee, "booking_fee", "mpesa", start - timedelta(days=1))
                        paid += fee
                    if status == "completed":
                        x = random.random()
                        rest = s.price - paid
                        if x < 0.68:
                            self.pay(biz, c, appt, rest, "service_payment", random.choice(["cash", "mpesa"]), end)
                        elif x < 0.88:
                            part = (rest * Decimal(random.choice([0.4, 0.5, 0.6]))).quantize(Decimal("1"))
                            self.pay(biz, c, appt, part, "service_payment", "cash", end)
        # expenses over the last ~2 months
        d0 = today - timedelta(days=62)
        d = d0.replace(day=1)
        while d <= today:
            Expense.objects.create(business=biz, name="Shop rent", amount=25000, category=ecat["Rent"], date_incurred=d, method="mpesa")
            d = (d.replace(day=28) + timedelta(days=4)).replace(day=1)
        for back in range(62, -1, -1):
            day = today - timedelta(days=back)
            if random.random() < 0.22:
                cat = random.choice(["Supplies and products", "Supplies and products", "Transport", "Electricity and water",
                                     "Internet and communication", "Equipment maintenance"])
                Expense.objects.create(business=biz, name=f"{cat} purchase", amount=random.randint(300, 4500) * (2 if back < 20 else 1),
                                       category=ecat[cat], date_incurred=day, method=random.choice(["cash", "mpesa"]))
        self.stdout.write(self.style.SUCCESS(
            f"Demo ready. Owner: demo@smartbiz.test / {PW}  |  Employee: amina@smartbiz.test / {PW}  |  "
            f"Cashier: brian@smartbiz.test / {PW}  |  Booking link: /book/glow-studio"))

    def pay(self, biz, client, appt, amount, kind, method, when):
        p = Payment.objects.create(business=biz, client=client, amount=amount, kind=kind, method=method,
                                   reference=code() if method == "mpesa" else None, status="verified",
                                   paid_at=min(when, timezone.now()))
        PaymentAllocation.objects.create(payment=p, appointment=appt, amount=amount)
        if appt.status in ("cancelled", "no_show") or True:
            pass
