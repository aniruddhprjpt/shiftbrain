# ShiftBrain

AI staff scheduling for UK small businesses. Django API + Next.js app.

## Run locally (Docker)

```bash
cp .env.example .env
docker compose up --build
```

App: http://localhost:3000 · API: http://localhost:8000 · Admin: http://localhost:8000/admin

## Run without Docker

```bash
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
DJANGO_DEBUG=1 .venv/bin/python manage.py migrate
DJANGO_DEBUG=1 .venv/bin/python manage.py runserver 8000
# in another terminal
cd frontend && npm install && API_URL=http://localhost:8000 npm run dev
```

Without `DATABASE_URL`, Django uses SQLite — fine for dev, never in production.

## Tests

```bash
cd backend && DJANGO_DEBUG=1 .venv/bin/python manage.py test tests
cd frontend && npm run typecheck
```

## How auth works

- **Owners/managers**: JWT from Django, stored by Next.js in httpOnly cookies. `middleware.ts` refreshes expired access tokens. The browser never calls Django directly.
- **Staff**: no accounts. Each person has a magic link `/s/<token>`. Regenerating the link kills the old one; deactivating someone disables theirs.

## Messaging

- `SMS_BACKEND=console` (default) prints texts to the API log. Set `SMS_BACKEND=twilio` plus the `TWILIO_*` vars to send for real.
- Publishing a rota sends **one** message per person with all their shifts. Edits to a published rota are batched for 2 minutes per person, and a message identical to the last one is never re-sent.
- Shift reminders go out at `REMINDER_HOUR` (default 18:00) business-local time, the evening before — needs the `beat` service.
- Set `PUBLIC_API_URL` so Twilio can post delivery receipts to `/api/notifications/twilio/status/` (signature-checked).
- Running without Docker/Redis? Set `CELERY_TASK_ALWAYS_EAGER=1` so tasks run inline.

## Plans & billing

- **Starter £19** (15 staff, email notifications) · **Pro £49** (50 staff, texts/WhatsApp, sick cover agent, busy-time predictions, print/PDF) · **14-day trial** of Pro, no card. Limits live in `backend/apps/billing/plans.py`.
- After the trial without a plan: everything stays viewable; generating/publishing rotas returns 402 until a plan is chosen.
- Stripe: create two monthly GBP prices, set `STRIPE_*`, and point a webhook at `/api/billing/webhook/` for `checkout.session.completed` and `customer.subscription.*`. Subscribing during the trial defers the first charge to the trial's end. Enable the Customer Portal in Stripe for plan changes/cancellation.
- Without `STRIPE_SECRET_KEY` and with `DJANGO_DEBUG=1`, checkout switches plan instantly (stub) so the flow can be tested locally.

## Sick cover

- Staff tap "Can't make it?" on their page, or text **SICK** (for a shift in the next 48h).
- The agent asks the best legal replacements in waves of 3 (everyone if the shift starts within 3h); first **YES** — by text or button — gets the shift. After 30 min without cover the owner is texted numbered options and can reply **1/2/3**.
- Point your Twilio number's *Messaging webhook* at `PUBLIC_API_URL/api/notifications/twilio/inbound/` (signature-checked). The `beat` service runs the agent every minute.
- Developing without Twilio? Settings → **Simulate an incoming text** (dev only).

## Demand prediction

- Owners upload a till/POS CSV on **Busy times** — hourly totals (`date,hour,sales`) or one row per sale (`timestamp,amount`). Dates are day-first (UK).
- Under 4 weeks of data, forecasts are weekday×hour averages. From 4 weeks, a `GradientBoostingRegressor` is trained and kept only if it beats the averages on the most recent week.
- Models live in the database (`demand_models`), not on disk. Retrained after each upload and every Monday 03:00 (`beat`).
- Forecasts tint the rota grid, drive "busy/quiet" staffing suggestions, and make the generator fill busy shifts first when short-staffed. With no data, all of this is simply off.

## Deploy (Render / Railway)

- API: root `Dockerfile`, release command `python manage.py migrate`, health check `/api/health/`.
- Worker: same image, command `celery -A config worker -l info`.
- Beat (exactly one instance): same image, command `celery -A config beat -l info`.
- Web: `frontend/Dockerfile`, set `API_URL` to the API's internal URL.
- Set `DJANGO_DEBUG=0`, a real `DJANGO_SECRET_KEY`, `DATABASE_URL`, `REDIS_URL`, `FRONTEND_URL`, `DJANGO_ALLOWED_HOSTS`.
