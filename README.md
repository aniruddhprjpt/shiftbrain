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

## Deploy (Render / Railway)

- API: root `Dockerfile`, release command `python manage.py migrate`, health check `/api/health/`.
- Worker: same image, command `celery -A config worker -l info`.
- Web: `frontend/Dockerfile`, set `API_URL` to the API's internal URL.
- Set `DJANGO_DEBUG=0`, a real `DJANGO_SECRET_KEY`, `DATABASE_URL`, `REDIS_URL`, `FRONTEND_URL`, `DJANGO_ALLOWED_HOSTS`.
