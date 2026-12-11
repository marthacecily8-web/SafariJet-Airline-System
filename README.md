# ✈ SafariJet - Airline Booking System

A complete airline booking platform for Kenya & East Africa.

* **Backend:** Django 5 + Django REST Framework
* **Frontend:** Django templates, custom HTML/CSS, vanilla JavaScript, and a **React** flight-search app
* **Payments:** **M-Pesa (Safaricom Daraja) STK Push** with callback + status-query fallback, plus a no-credentials *simulation mode*
* **API docs:** Swagger UI (`/api/docs/`) and ReDoc (`/api/redoc/`) generated with drf-spectacular

## Quick start

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env              # Windows: copy .env.example .env
python manage.py makemigrations accounts flights bookings payments
python manage.py migrate
python manage.py seed_data --demo-user     # airports, 14 days of flights, demo / demo12345
python manage.py createsuperuser           # optional - for /admin/
python manage.py runserver
```

Open <http://127.0.0.1:8000>. Log in with `demo` / `demo12345` (or sign up), pick a flight, book it and pay.

With the default `MPESA_SIMULATE=True` the payment succeeds automatically ~6 seconds after the "prompt" so you can test the entire flow without Safaricom credentials.

## Going live with real M-Pesa

1. Create an app at <https://developer.safaricom.co.ke> and copy the **Consumer Key / Secret**.
2. In `.env` set:
   ```
   MPESA_SIMULATE=False
   MPESA_ENV=sandbox            # production when you go live
   MPESA_CONSUMER_KEY=...
   MPESA_CONSUMER_SECRET=...
   MPESA_SHORTCODE=174379       # your Paybill/Till in production
   MPESA_PASSKEY=...            # from the Daraja portal
   MPESA_CALLBACK_BASE_URL=https://<your-public-url>
   MPESA_CALLBACK_SECRET=<long random string>
   ```
3. Safaricom must be able to reach your callback, so expose localhost with [ngrok](https://ngrok.com):
   `ngrok http 8000`, then put the https URL in `MPESA_CALLBACK_BASE_URL` and in `DJANGO_ALLOWED_HOSTS` / `DJANGO_CSRF_TRUSTED_ORIGINS`.
4. Sandbox test phone: use the numbers shown in the Daraja simulator. In production use real Safaricom numbers.

The callback endpoint is `POST /api/payments/mpesa/callback/<MPESA_CALLBACK_SECRET>/`.
If the callback never arrives (e.g. on localhost), the status endpoint falls back to Daraja's **STK Query** API automatically.

## REST API

Interactive docs: **`/api/docs/`** (Swagger) · **`/api/redoc/`** · raw schema `/api/schema/`

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| POST | `/api/auth/register/` | - | Create account, returns token |
| POST | `/api/auth/token/` | - | Get token (`username`, `password`) |
| GET | `/api/airports/?q=` | - | List/search airports |
| GET | `/api/flights/?origin=NBO&destination=MBA&date=2026-12-20&passengers=2&ordering=economy_price` | - | Search flights |
| GET | `/api/flights/{id}/` | - | Flight detail |
| GET/POST | `/api/bookings/` | Token | List mine / create booking |
| GET | `/api/bookings/{reference}/` | Token | Booking detail |
| POST | `/api/bookings/{reference}/cancel/` | Token | Cancel and release seats |
| POST | `/api/payments/mpesa/stk-push/` | Token | Send M-Pesa prompt |
| GET | `/api/payments/{id}/status/` | Token | Poll payment status |
| POST | `/api/payments/mpesa/callback/<secret>/` | Safaricom | Daraja webhook |

```bash
TOKEN=$(curl -s -X POST localhost:8000/api/auth/token/ -d username=demo -d password=demo12345 | python -c "import sys,json;print(json.load(sys.stdin)['token'])")
curl -X POST localhost:8000/api/bookings/ -H "Authorization: Token $TOKEN" -H "Content-Type: application/json" \
  -d '{"flight":1,"cabin":"ECONOMY","contact_phone":"0712345678","passengers":[{"full_name":"Amina Wanjiru","id_number":"12345678"}]}'
curl -X POST localhost:8000/api/payments/mpesa/stk-push/ -H "Authorization: Token $TOKEN" -H "Content-Type: application/json" \
  -d '{"booking_reference":"SJXXXXXX","phone":"0712345678"}'
```

## Project layout

```
safarijet/            settings, root urls
accounts/             sign-up / login
flights/              Airport, Flight, search pages, seed_data command
bookings/             Booking, Passenger, seat inventory + cancellation services
payments/             Payment model, mpesa.py (Daraja client), services.py, pay page
api/                  DRF serializers, viewsets, urls, Swagger docs
templates/            base, home, flights, bookings, payments, auth, ticket
static/css|js         style.css, main.js, booking.js, payment.js, flight-search.jsx (React)
```

## Housekeeping & production

* Unpaid bookings hold seats for 30 minutes. Release them with a cron job:
  `*/5 * * * * cd /path/to/safarijet && venv/bin/python manage.py expire_pending_bookings`
* Run tests: `python manage.py test`
* Production: set `DJANGO_DEBUG=False`, a strong `DJANGO_SECRET_KEY`, run `python manage.py collectstatic`, serve with `gunicorn safarijet.wsgi`, and switch the database to PostgreSQL.
* React is loaded from a CDN with Babel in the browser, so there is no Node build step. For a heavily trafficked site, pre-compile `static/js/flight-search.jsx` with Vite/esbuild.
