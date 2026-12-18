# ICT Job Request Processing and Monitoring System

An internal web app that replaces our paper-based ICT job request process while keeping the printed job order
the office procedures require. It runs on a local office server, is used over the LAN, and must keep working
without internet. Later it sends consolidated data to a separate Mother Dashboard on an internet server.

## Skills: use all three

This project uses three skills. Load each one at the moments below. Don't skip a skill because the task looks small.

### 1. `ponytail`: for every piece of code
- Stays on for the whole project. Every backend and frontend change is the smallest complete change that fully works.
- Reuse what already exists in the repo before writing anything new.
- Add no new dependency unless the stack below already names it.
- Never cut: backend permission checks, input validation, audit/history writes, transaction safety for tracking numbers, or accessibility.
- When a phase is finished, run `/ponytail-review` on the phase's changes, and fix what it finds before saying the phase is done.

### 2. `ui-ux-pro-max`: for the design system and every screen
- **Before building the first real screen** (Phase 1 login and layout), use it once to set up the design system:
  - colour palette, type scale, spacing, and status badge colours for all 9 statuses
  - table, form, button and empty-state patterns
- Record the design system as Tailwind theme tokens in the frontend's main CSS file (Tailwind v4 `@theme`) plus a short `docs/design-system.md`.
- After that, check every new screen against its UX guidelines: forms, data tables, accessibility, keyboard use, and loading/error/empty states.
- Target users are office staff on desktop workstations (1366×768 and up). Design for desktop first, but every screen must also work on phones (360 px wide and up): see "Small screens" in `docs/design-system.md`.

### 3. `frontend-design`: for the visual direction
- Use it together with `ui-ux-pro-max` when setting up the design system, and whenever a screen needs a new layout:
  - the login page and main layout
  - dashboards
  - the printable A4 job order form
  - the acknowledgment receipt
  - report pages
- **Direction:** professional, clean, modern and calm. It's a government/office tool used all day, so aim for clarity and density over decoration. A clear brand feel is welcome. Flashy effects are not.

### When the skills pull in different directions
- `ponytail` decides how much code gets written.
- The two design skills decide how it looks and behaves.
- A design idea that needs a new library or a lot of custom code gets the simplest version that keeps the intent. Mention what was simplified.

## Stack (fixed)

| Part | Technology |
|---|---|
| Backend | Python, Django, Django REST Framework |
| Database | **MySQL** (or MariaDB), database `mpsu_ict_jobrequests`, set by `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` in `.env`. No SQLite since 2026-12-17. ORM only, no raw SQL. |
| Settings | Secrets (secret key, debug, allowed hosts) come from a `.env` file (`django-environ`), never committed. Database dumps are never committed either. |
| Login | Django session login with CSRF, **not JWT**. React and the API share one address. In development, Vite proxies `/api` to Django, so no CORS setup is needed. |
| Frontend | React (Vite), React Router, Axios, Tailwind CSS v4, Lucide React; Recharts in Phase 5 |
| Production | Nginx serving the React build and passing `/api` to the Django app server. Never Django's `runserver`. |

## Current state of the repo

- Phases 1-7 are built: see README.md for the layout, API and commands, and DEPLOY.md for the LAN install.
- Django apps live in `apps/` (`accounts`, `job_requests`, `reports`, `audit`, `sync`), React in `frontend/`.
- All status changes go through `apps/job_requests/services.py` (`RULES` table).
- The printed job order is the office's **IT Solutions Form** (`docs/reference/MPSU-IT-Solutions-Form.pdf`): `frontend/src/pages/JobOrderPrint.jsx`
  copies it on long bond (8.5 x 13 in) landscape, pre-filled. Its SERVICES list is the request categories (migration 0006).
  The front desk can print it once IT personnel are assigned; every print is logged. The CONFIRMED line prints the ICT Director name from Settings (blank there = the admin's name).
- Still waiting on the office: the acknowledgment receipt template (not built) and the Mother Dashboard payload
  (`build_payload()` in `apps/sync/client.py`).
- The `mpsu_ict_jobrequests` MySQL database holds real data now: never drop, flush or recreate it; only add new migrations.

## Roles

| Role code | Who | What they do |
|---|---|---|
| `ADMIN` | the only admin | Disapproves requests waiting for assignment, closes unresolved, manages users, sees reports and logs |
| `FRONT_DESK` | front desk staff | Encodes requests, assigns personnel, prints forms, encodes returned forms, restarts paused jobs, sees and exports reports |
| `IT_PERSONNEL` | technicians | **View only**: their assigned jobs, the details, and their own performance on the dashboard (never colleagues'). They never update statuses; they hand in the paper form. |

- Every permission is enforced in the backend, using one small reusable helper that builds DRF permission classes from a list of roles.
- React route guards only hide screens.
- The admin must not be able to deactivate their own account or remove their own admin role, because they're the only admin.
- Users are deactivated, never deleted.
- One device per account (all roles): a second sign-in while the app is open on the first device asks that device to move the login
  (no answer in 1 minute = refused); if the app isn't open, the new sign-in ends the old one. Every step is in the activity log.

## Workflow and statuses (final, don't change without asking)

```
FOR ASSIGNMENT → ASSIGNED | DISAPPROVED (final)
ASSIGNED → IN PROGRESS → COMPLETED (final)
                                  → FOR RECOMMENDATION
                       → DISAPPROVED (final; front desk, from IN PROGRESS)
FOR RECOMMENDATION → ASSIGNED (part arrived: new assignment cycle)
                   → COMPLETED (final; finished without a new cycle)
                   → CLOSED_UNRESOLVED (final)
```

FOR RECOMMENDATION means the job can't be finished yet, e.g. a replacement part has to be requested and approved first. The request is paused, not closed.

| # | From → To | Action | Who | Required / recorded |
|---|---|---|---|---|
| T1 | new → FOR_ASSIGNMENT | Encode request | Front desk | Tracking no., client details, department, services (one or more categories), description, optional equipment. No priority: first come, first served. |
| T2 | (removed) | Approve | | No approval step since 2026-12-11. Old requests keep their PENDING_APPROVAL/APPROVED history rows. |
| T3 | FOR_ASSIGNMENT → DISAPPROVED | Disapprove | Admin | **Reason required.** Final, no resubmission. |
| T3b | IN_PROGRESS → DISAPPROVED | Disapprove | Front desk | **Reason required.** Final. Added 2026-12-11. |
| T4 | FOR_ASSIGNMENT → ASSIGNED | Assign | Front desk | Cycle 1, one or more personnel |
| T5 | ASSIGNED → IN_PROGRESS | Start job | Front desk | A button on the request, printed or not; records the date released. Printing never changes the status (a printed, not started job is flagged on the dashboard). Only the front desk prints. |
| T6 | IN_PROGRESS → COMPLETED | Update form (returned form) | Front desk | Work performed, findings, date performed, date returned |
| T7 | IN_PROGRESS → FOR_RECOMMENDATION | Update form (returned form) | Front desk | Same as T6, plus the recommendation (required) |
| T8 | FOR_RECOMMENDATION → ASSIGNED | Resume job | Front desk | Part available date, new cycle (2, 3, …). |
| T9 | FOR_RECOMMENDATION → CLOSED_UNRESOLVED | Close unresolved | Admin | **Reason required** |
| T10 | FOR_RECOMMENDATION → COMPLETED | Finished | Front desk | **Remarks required** (how it was finished). Added 2026-12-11. |
| T11 | new → COMPLETED | Add past request | Front desk | A job already finished on paper: its own control no. (blank = next free one), date received, who did it, dates; work performed and findings optional. Counts in totals, not in average times. Added 2026-12-18. |

Rules:
- Put all status changes in **one service module** in the backend (e.g. `apps/job_requests/services.py`).
- Each change checks the allowed-transition table and the user's role, then writes a `request_status_history` row and an activity log entry, all inside one transaction.
- Views never set `status` directly.
- Returned forms are encoded as soon as they come back. There's no separate "form returned" status.
- Changing personnel (while ASSIGNED or IN_PROGRESS) and reprinting don't change the status, but they are logged.

## Data design

Tables:
- `users` (custom user model with a role field, position, contact no.)
- `departments`
- `request_categories`
- `job_requests`
- `tracking_counters`
- `request_approvals` (one-to-one)
- `request_assignments` (one per cycle; unique on request + cycle_no)
- `assignment_personnel` (unique on assignment + personnel; `removed_at` instead of delete)
- `job_results` (one-to-one with assignment)
- `request_status_history`
- `print_logs`
- `request_attachments`
- `activity_logs`
- `sync_logs`
- `system_settings`
- `accomplishment_drafts` (IT personnel's own edits to their monthly report; unique on user + month)

The full field list is in the project doc "ICT Job Request System: Workflow and Data Design" (`docs/reference/ICT-Job-Request-System-Workflow-and-Data-Design.pdf`).

Key rules:
- **No client table.** Client name, position and contact are typed on each request, because most requests are personal. Department is a dropdown.
- **Equipment fields are optional:** type, brand/model, serial no., property no.
- **Several IT personnel can be assigned to one job.**
- **Tracking number** (the form's Control No.) is `ICTYY-NNNN`, e.g. `ICT26-0001`, restarting yearly. It's generated by incrementing the year's `tracking_counters` row inside `transaction.atomic()` with `select_for_update()`, and never reused. MySQL locks the counter row, so two requests can't get the same number. Include a test that creates requests back to back and checks there are no duplicate numbers.
- Every request also has a `uuid` for syncing.
- **Never delete transaction records.** Use `on_delete=PROTECT`. Users, departments and categories are deactivated, not deleted.
- **Completion time** is calculated from the status history. It runs from encoding to COMPLETED, minus every period spent in FOR_RECOMMENDATION. Wait for assignment (encoding to the first ASSIGNED) is reported separately.

## Phases (one at a time; stop and report at the end of each)

1. **Foundation**
   - `.env`-based settings (keep the default SQLite database), DRF with session login
   - `apps/accounts` with the custom user model and roles, plus the role-permission helper
   - Login / logout / current-user endpoints
   - Admin-only user management (create, edit, activate/deactivate, no delete)
   - React + Vite + Tailwind in `frontend/` with the Vite proxy, login page, role-filtered sidebar layout, placeholder dashboard and a Users page
2. Departments, categories, the job request model, tracking numbers, request create/list/detail with search and filters
3. Disapprove, assignment with multiple personnel, the status service, all transitions
4. Printable A4 job order (QR code with the tracking number), acknowledgment receipt (**wait for the office's template**), encoding returned forms, the FOR RECOMMENDATION cycle
5. Role-specific dashboards, reports (daily/weekly/monthly, by department/category/status/personnel, completion time), PDF and Excel export
6. Mother Dashboard sync: outbound HTTPS only, API key, retries, `sync_logs`. **Which data gets sent is not decided yet. Ask before building the payload.**
7. Testing, LAN deployment, backups (a daily `mysqldump --single-transaction` of the database, safe while the app is running)

## How to work

- **Before each phase:**
  - Read this file and the code involved.
  - List the models, endpoints and screens you plan to build.
  - Ask about anything the design doesn't settle. Don't guess on workflow or permission questions.
- Write Django tests for every transition, permission and validation you add, and run them: `python manage.py test`.
- For the frontend, make sure `npm run build` passes.
- Keep the backend split by app under `apps/`, e.g. `accounts`, `job_requests`, `reports`, `sync`. Keep React as one file per page in `frontend/src/pages`, with shared components in `frontend/src/components`.
- Make migrations for every model change and never edit an applied migration.
- Keep a `README.md` with setup and run steps up to date.
- **Still open; ask when you reach them:**
  - the receipt template
  - Mother Dashboard data and whether it collects from other offices
  - whether a "lead" personnel flag is needed
- Commit at the end of each working step with a clear message.
