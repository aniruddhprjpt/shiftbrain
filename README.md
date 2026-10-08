# ShiftBrain

AI staff scheduling for UK small businesses. Django API + Next.js app.

## Run locally (Docker)

```bash
cp .env.example .env
docker compose up --build
```

App: http://localhost:3000 · API: http://localhost:8000 · Admin: http://localhost:8000/admin (ports are `WEB_PORT` / `API_PORT` in `.env`)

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

## Deploy

### Render (recommended — `render.yaml` is included)

1. Push this repo to GitHub, then in Render: **New → Blueprint** → pick the repo. It creates Postgres, Redis, the API, a Celery worker, Celery beat (exactly one) and the Next.js web service.
2. Fill in the values marked `sync: false`: `FRONTEND_URL`, `PUBLIC_API_URL`, `API_URL` (on the web service — the API's https URL), Twilio, Stripe and SMTP settings.
3. Point your domains at the two web services (e.g. `shiftbrain.co.uk` → web, `api.shiftbrain.co.uk` → API) and update `FRONTEND_URL` / `PUBLIC_API_URL` / `API_URL` to match.
4. Twilio: set the number's *Messaging webhook* to `PUBLIC_API_URL/api/notifications/twilio/inbound/`.
5. Stripe: add a webhook to `PUBLIC_API_URL/api/billing/webhook/` (`checkout.session.completed`, `customer.subscription.*`) and enable the Customer Portal.
6. The Django admin lives at the random `DJANGO_ADMIN_URL` Render generates. Create a superuser from the API's shell: `python manage.py createsuperuser`.

Migrations run automatically before each deploy (`preDeployCommand`). Health check: `/api/health/` (fails if the database is unreachable).

### Elsewhere (Railway, Fly, a VPS)

Same five processes from two images: root `Dockerfile` (API: default command; worker: `celery -A config worker -l info`; beat: `celery -A config beat -l info`, **one instance only**) and `frontend/Dockerfile` (web). Run `python manage.py migrate` on release. Required env: `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY`, `DATABASE_URL`, `REDIS_URL`, `FRONTEND_URL`, `DJANGO_ALLOWED_HOSTS`, and `API_URL` for the web service. Set `DRF_NUM_PROXIES` to the number of proxies that append to `X-Forwarded-For` in front of Django (Render: 2).

### Try production mode locally

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build
```

## Security & limits

- Security headers on every page (CSP, HSTS in production, `X-Frame-Options: DENY`, no-referrer on magic links).
- Rate limits: login 10/min per IP and 20/hour per account, magic links 60/min per IP, rota generation 30/min, CSV uploads 20/hour, 600/min overall.
- Texts: at most `MAX_TEXTS_PER_BUSINESS_PER_DAY` (300) per business per day; staff who text **STOP** get email instead until they text **START**.
- Tests run on Postgres in CI (`.github/workflows/ci.yml`) — SQLite ignores row locks, so it can hide real bugs.
