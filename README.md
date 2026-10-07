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

## Deploy (Render / Railway)

- API: root `Dockerfile`, release command `python manage.py migrate`, health check `/api/health/`.
- Worker: same image, command `celery -A config worker -l info`.
- Beat (exactly one instance): same image, command `celery -A config beat -l info`.
- Web: `frontend/Dockerfile`, set `API_URL` to the API's internal URL.
- Set `DJANGO_DEBUG=0`, a real `DJANGO_SECRET_KEY`, `DATABASE_URL`, `REDIS_URL`, `FRONTEND_URL`, `DJANGO_ALLOWED_HOSTS`.
