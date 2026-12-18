# ICT Job Request Processing and Monitoring System

An internal web app for encoding, assigning and tracking ICT job requests on the office LAN.
Backend: Django + DRF (session login). Frontend: React + Vite + Tailwind in `frontend/`.

## Requirements
- Python 3.13
- Node 20 or newer
- MySQL 8.4+ (or MariaDB) with an empty `mpsu_ict_jobrequests` database and its user: see DEPLOY.md, "The MySQL database"

## First-time setup
```bash
# Backend
python -m venv venv
venv\Scripts\activate              # Windows (on Linux/macOS: source venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env             # then set a real SECRET_KEY and the DB_ lines (see below)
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
uvicorn config.asgi:application --reload --port 8000   # API at http://127.0.0.1:8000 (ASGI, for instant updates)
cd frontend && npm run dev          # app at the URL Vite prints; /api is proxied to Django
```
Sign in with the superuser account, then add front desk and IT personnel accounts on the Users page.

## Tests and build
```bash
python manage.py test
cd frontend && npm run build
```

## Layout
- `config/`: settings (secrets and paths come from `.env`) and URLs. `config/mysql_compat/`: the MySQL database backend, plus MariaDB 10.4 (XAMPP) support.
- `apps/accounts/`: the user model and roles, `roles_required()`, auth, users and the personnel picker.
- `apps/job_requests/`: departments, categories, requests, cycles, results, prints and settings.
  - **`services.py` is the only place where request statuses change.**
- `apps/reports/`: dashboard, reports, completion-time metrics and the Excel export.
- `apps/audit/`: `activity_logs`, `log_activity()`, the activity log API and the `backup_db` command.
- `apps/sync/`: Mother Dashboard push (`sync_logs`, `sync_mother_dashboard`). The payload is still to be decided.
- `frontend/src/pages`: one file per page. `frontend/src/components`: shared components.
- `docs/design-system.md`: UI tokens and patterns. `docs/ICT-Job-Request-System-Server-Guide.pdf`: install, backup, restore and requirements guide for the office (rebuilt by `docs/make_server_guide.py`). `docs/ICT-Job-Request-System-Workflow-Diagrams.pdf`: workflow diagram of each role (rebuilt by `docs/make_workflow_diagrams.py`). `docs/ICT-Job-Request-System-Documentation.pdf` (for ICT staff and developers) and `docs/ICT-Job-Request-System-Project-Proposal.pdf` (for approving officials, with blanks to fill in): exported from their Claude Docs originals, which are the copies to edit.
- `deploy/` and `DEPLOY.md`: Nginx, services, backups and the LAN install. On Windows, `deploy\windows\make-package.ps1` builds the offline installer (Setup.exe and a zip) for the server.

## Workflow
`FOR_ASSIGNMENT → ASSIGNED | DISAPPROVED` (no approval step; the admin can still disapprove), then `ASSIGNED → IN_PROGRESS → COMPLETED | FOR_RECOMMENDATION`. After assigning, the front desk presses "Start job" (printing the form doesn't change the status), which moves it to IN_PROGRESS; then "Update form".
From there, `FOR_RECOMMENDATION → ASSIGNED` (a new cycle) or `CLOSED_UNRESOLVED`.
The allowed moves and roles are the `RULES` table in `apps/job_requests/services.py`.

After encoding a request, the front desk lands on its pre-filled **IT Solutions Form** (the office's form,
`docs/reference/MPSU-IT-Solutions-Form.pdf`). Print it on long bond (8.5 × 13 in) paper in landscape. The form's SERVICES list is the request
categories. Fields filled in later (turnaround time, date accomplished, status, remarks, personnel) appear on reprints.

## API
Every endpoint needs a signed-in session, except `csrf` and `login`. Roles are checked on the server.

| Method | Path | Who |
|---|---|---|
| GET | `/api/auth/csrf/` | anyone (sets the CSRF cookie) |
| POST | `/api/auth/login/`, `/api/auth/logout/` | anyone (limited to 10 tries a minute) / signed in |
| GET | `/api/auth/me/` | signed in |
| POST | `/api/auth/login/transfer/` | anyone with the token from a 409 login (one device per account: the new device waits here up to 1 minute for the signed-in device's answer) |
| GET, POST | `/api/auth/transfer/` | signed in (the current device sees a waiting sign-in and moves or keeps its login; all steps are logged) |
| POST | `/api/auth/password/` | signed in (change own password) |
| GET, POST, PATCH | `/api/users/`, `/api/users/<id>/` | admin (no delete) |
| GET | `/api/personnel/` | admin, front desk (active IT personnel) |
| GET / POST, PATCH | `/api/departments/`, `/api/categories/` | everyone / admin (`?active=1` for dropdowns) |
| GET | `/api/requests/` | everyone (IT personnel: their jobs). Filters: `search`, `status` (comma list), `department`, `category`, `date_from`, `date_to`, `page`; `section=all` (newest first), `assignment` (waiting for IT personnel), `assigned`, `in_progress`, `recommendation` (paused; these four oldest first) or `finished` (latest closed first); returns `sections` counts |
| POST | `/api/requests/` | front desk (T1) |
| POST | `/api/requests/past/` | front desk: a job already finished on paper, saved as COMPLETED under its own control no. and dates (counts in totals, not in average times) |
| GET, PATCH | `/api/requests/<id>/` | everyone / admin and front desk while open |
| POST | `/api/requests/<id>/disapprove/`, `close-unresolved/` | admin |
| POST | `/api/requests/<id>/assign/`, `encode-result/`, `resume/`, `finish/`, `disapprove-job/`, `set-personnel/` | front desk |
| POST | `/api/requests/<id>/print/`, `start/` | front desk |
| GET / PATCH | `/api/settings/` | everyone / admin |
| GET | `/api/dashboard/` | everyone (per role; IT personnel get their queues and only their own performance) |
| GET | `/api/nav-counts/` | everyone: new work in their inbox (sidebar badge) |
| GET | `/api/reports/`, `/api/reports/document/` (the Excel and PDF previews), `/api/reports/export/` (Excel) | admin and front desk (`date_from`, `date_to`, `group_by`) |
| page | `/board` (Job board: assigned and in-progress jobs, live, for the office's big screen; Full screen button or F11) | admin and front desk, or anyone with the private link `/board?key=…` (no login) |
| GET | `/api/board/` (`?key=` for the private link; only the fields the board shows) | admin and front desk, or the board key |
| GET / POST | `/api/board/link/` (the board's private link and `pcs`, how many PCs have it open now; POST makes a new one, so the old link stops working) | admin and front desk |
| GET | `/api/reports/accomplishment/?month=YYYY-MM` (name, position, daily accomplishments and saved edits for the HR accomplishment form page); `PUT` `{form}` keeps their edits for that month, `DELETE` drops them | IT personnel (their own jobs, by date performed) |
| GET | `/api/activity/`, `/api/activity/actions/`, `/api/sync-logs/` | admin |

## Management commands
- `python manage.py backup_db`: MySQL backup with mysqldump (JSON export if it's missing). See DEPLOY.md.
- `python manage.py sync_mother_dashboard`: one push to the Mother Dashboard. Every run is logged.
