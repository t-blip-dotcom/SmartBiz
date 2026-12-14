# SmartBiz: Business Management and Decision-Support Platform

For small appointment-based businesses in Kenya (salons, barbershops, nail studios). Philosophy: **Manage → Understand → Act → Improve.**

**Stack:** React (Vite) + Bootstrap + Recharts · Django + Django REST Framework · PostgreSQL · JWT auth · OCR receipt extraction (pluggable) · PDF/Excel reports.

```
smartbiz/
├── backend/    Django API (business rules live in each app's services.py)
├── frontend/   React app
└── docker-compose.yml   (optional PostgreSQL)
```

## 1. Prerequisites
- Python 3.11+ and Node.js 18+
- PostgreSQL 14+ (**required**: the double-booking protection uses a PostgreSQL exclusion constraint)

## 2. Database
Option A, Docker: `docker compose up -d` (from the project root).

Option B, existing PostgreSQL: create a database and user, e.g.
```sql
CREATE USER smartbiz WITH PASSWORD 'smartbiz' CREATEDB SUPERUSER;  -- SUPERUSER lets the tests enable the btree_gist extension
CREATE DATABASE smartbiz OWNER smartbiz;
```
(In production a normal user is enough if an admin runs `CREATE EXTENSION btree_gist;` once in the database.)

## 3. Backend
```bash
cd backend
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env              # Windows: copy .env.example .env   (edit DB settings if needed)
python manage.py migrate
python manage.py seed_demo        # optional: demo salon with 2 months of data
python manage.py runserver        # http://localhost:8000
```

## 4. Frontend
```bash
cd frontend
npm install
npm run dev                       # http://localhost:5173  (proxies /api to port 8000)
```

## 5. Try it
Open http://localhost:5173. With demo data (`seed_demo`):

| Who | Login | Can do |
|---|---|---|
| Owner | demo@smartbiz.test / Demo-pass-123 | Everything |
| Attendant | amina@smartbiz.test / Demo-pass-123 | Only her own appointments: check in, start, complete, flag "payment due" |
| Cashier | brian@smartbiz.test / Demo-pass-123 | Clients and recording/verifying payments |

Client booking page: **http://localhost:5173/book/glow-studio**. Or register your own business at `/register`; the booking link is shown in Settings.

Run the tests (they check the money and booking rules): `cd backend && python manage.py test`

## 6. How the main flows work
- **Online booking:** client picks service → optional employee → free slot → details → pays the booking fee to your till and enters the M-Pesa code. The slot is held (default 15 min). The booking becomes **Confirmed only when staff verify the payment** (Payments & Debts → "To verify"). Unpaid holds expire automatically. A claimed payment never confirms anything.
- **Staff bookings (phone / WhatsApp / walk-in visit):** Appointments → New booking. Choose *Pending payment*, *Provisionally reserved* or *Confirmed* (confirming before the fee is paid depends on the Settings policy). Record the fee at once if it was received.
- **Walk-ins:** Appointments → Walk-in. Arrival time is recorded and the client is checked in immediately.
- **Employees:** the owner adds an employee with a login and ticks extra permissions (Employees page). By default they see only their own appointments and can progress them; they cannot see finances.
- **Receipts:** Expenses → Upload receipt → extraction → **review and edit form → Confirm**. Nothing becomes an expense, or appears in a report, until confirmed. The original file is kept (private, served only to logged-in users of that business).

### Receipt extraction (OCR)
Set `OCR_PROVIDER` in `backend/.env`:
- `mock`: **demo data**, clearly labelled; for trying the flow without an account.
- `mindee`: real extraction; set `MINDEE_API_KEY`. The response mapping is isolated in `expenses/extraction.py` (`_mindee`); check it against Mindee's current API docs, as their versions change.
- `none`: extraction is reported as failed and the user types the details in.
Any other service can be added as one function in that file.

## 7. Financial definitions (shown to users too)
| Figure | Definition |
|---|---|
| Revenue earned | Total price of services **completed** in the period (by completion date) |
| Collected | Verified payments received minus refunds paid, in the period (by payment date) |
| Outstanding | Unpaid balance on completed services, as of today |
| Expenses | Confirmed, non-removed expenses (by date incurred) |
| Estimated operating profit | Revenue earned − Expenses (an estimate: only recorded costs) |
| Booking fees kept | Money paid on cancelled/no-show bookings and not refunded. Shown **separately**, not in revenue, so the profit formula stays exactly as specified |

The booking fee is part of the price: it is allocated to the appointment, so only the remainder is owed. Debt repayments are payments allocated to old appointments and are never revenue.

## 8. Database (PostgreSQL)
Every business-owned table has `business_id`; all queries and every foreign key supplied by a user are scoped to the logged-in user's business.

| Table | Purpose |
|---|---|
| `businesses`, `business_settings` | Tenant, public booking `slug`, hours, policies, payment methods |
| `accounts_user`, `business_memberships` | Logins; role (owner/manager/employee) + permission list per business |
| `employees` | People who do services (login optional) |
| `service_categories`, `services`, `services_employees` | Catalogue, booking-fee rules, who can do what |
| `clients` | Client profiles (unique phone per business) |
| `appointments` | One visit: online / staff / walk-in, status, times, price snapshot. **Exclusion constraint prevents overlapping active appointments for one employee** |
| `appointment_services` | Services in a visit with the **price and name at booking time** |
| `payments` | Every money-in or refund row. Unique M-Pesa reference per business. Never edited |
| `payment_allocations` | Which appointment each payment/refund applies to |
| `expense_categories`, `expenses`, `receipts` | Spending; receipts hold the file, OCR suggestion and status |
| `audit_logs` | Who did what, when (payments, refunds, status changes, edits, voids) |

Deliberately **not** created: `service_records` (a walk-in is an appointment), `client_accounts` (balances are calculated, so they cannot drift), `roles` (a field on the membership), a separate extraction table.

## 9. Production notes
- Set `DEBUG=0`, a long random `SECRET_KEY`, `ALLOWED_HOSTS`, `CORS_ORIGINS`, and serve over HTTPS.
- Build the frontend with `npm run build`; serve `frontend/dist` from a web server and route `/api` and `/media` to Django (gunicorn). If the API is on another domain, set `VITE_API_URL`.
- `private_media/` (receipts) must be on persistent, backed-up storage and **not** exposed by the web server.
- Back up PostgreSQL regularly. Receipt OCR runs inside the upload request; move it to a background worker if volumes grow.
- Hold expiry runs on every request; optionally also run `python manage.py expire_holds` from cron.

## 10. Limits of this first version (candidates for later)
- One business per login. Payments are recorded/verified manually; M-Pesa Daraja can later mark the same `payments` row verified through a callback (no schema change).
- No SMS/WhatsApp reminders; no AI explanation layer (insights are rule-based by design; all numbers are deterministic SQL aggregates).
- Times are Africa/Nairobi.
