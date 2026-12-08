# ICT Job Request Processing and Monitoring System

An internal web app for encoding, approving, assigning and tracking ICT job requests on the office LAN.
Backend: Django + DRF (session login). Frontend: React + Vite + Tailwind in `frontend/`.

## Requirements
- Python 3.13
- Node 20 or newer

## First-time setup
```bash
# Backend
python -m venv venv
venv\Scripts\activate              # Windows (on Linux/macOS: source venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env             # then set a real SECRET_KEY (see below)
python manage.py migrate
python manage.py createsuperuser   # this becomes the ADMIN account

# Frontend
cd frontend
npm install
```

To generate a secret key:
`python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"`

## Run in development
Use two terminals:
```bash
python manage.py runserver          # API at http://127.0.0.1:8000
cd frontend && npm run dev          # app at the URL Vite prints; /api is proxied to Django
```
Sign in with the superuser account, then add front desk and IT personnel accounts on the Users page.

## Tests and build
```bash
python manage.py test
cd frontend && npm run build
```

## Layout
- `config/`: Django settings and URLs. Secrets come from `.env`.
- `apps/accounts/`: the user model and roles, the `roles_required()` permission helper, and the auth and user endpoints.
- `apps/audit/`: `activity_logs` and `log_activity()`.
- `frontend/src/pages`: one file per page. `frontend/src/components`: shared components.
- `docs/design-system.md`: UI tokens and patterns.

## API (Phase 1)
| Method | Path | Who |
|---|---|---|
| GET | `/api/auth/csrf/` | anyone (sets the CSRF cookie) |
| POST | `/api/auth/login/`, `/api/auth/logout/` | anyone / signed in |
| GET | `/api/auth/me/` | signed in |
| POST | `/api/auth/password/` | signed in (change own password) |
| GET, POST | `/api/users/` | admin |
| GET, PATCH, PUT | `/api/users/<id>/` | admin (no delete; deactivate with `is_active`) |
