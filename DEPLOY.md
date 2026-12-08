# Deploying on the office LAN

The app runs on one office server. Nginx serves the React build and passes `/api` to Django, which runs under
gunicorn. Never use `manage.py runserver` in production. Nothing needs internet access, except the optional
Mother Dashboard push, which only sends data out.

These steps are for Ubuntu or Debian. The Windows notes are at the end.

## 1. Install
```bash
sudo apt install python3-venv nginx nodejs npm sqlite3
sudo useradd --system --home /opt/ict-jobs ictjobs
sudo mkdir -p /opt/ict-jobs /var/lib/ict-jobs /var/backups/ict-jobs
sudo chown ictjobs: /opt/ict-jobs /var/lib/ict-jobs /var/backups/ict-jobs
# copy or clone the repository into /opt/ict-jobs, then, as ictjobs:
cd /opt/ict-jobs
python3 -m venv venv
venv/bin/pip install -r requirements.txt
(cd frontend && npm ci && npm run build)
```

## 2. Configure `.env`
```
SECRET_KEY=<generate: venv/bin/python -c "from django.core.management.utils import get_random_secret_key as g; print(g())">
DEBUG=False
ALLOWED_HOSTS=192.168.1.10,ict-jobs.local          # the server's LAN IP and/or name
SQLITE_PATH=/var/lib/ict-jobs/db.sqlite3
MEDIA_ROOT=/var/lib/ict-jobs/media                   # uploaded scans
BACKUP_DIR=/var/backups/ict-jobs
BACKUP_KEEP_DAYS=30
SECURE_COOKIES=False                                 # True only if you serve HTTPS
```
Keep `.env` readable only by `ictjobs`: `chmod 600 .env`.

## 3. Database and first admin
```bash
venv/bin/python manage.py migrate
venv/bin/python manage.py createsuperuser          # this account is the ADMIN
```

## 4. Services
```bash
sudo cp deploy/ict-jobs.service deploy/ict-jobs-backup.* /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now ict-jobs ict-jobs-backup.timer
sudo cp deploy/nginx.conf /etc/nginx/sites-available/ict-jobs
sudo ln -s /etc/nginx/sites-available/ict-jobs /etc/nginx/sites-enabled/ict-jobs
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl reload nginx
```
Open `http://<server-ip>/` from a workstation. Errors from the app go to the service log:
`journalctl -u ict-jobs`.

## Updating
```bash
cd /opt/ict-jobs && git pull
venv/bin/pip install -r requirements.txt
venv/bin/python manage.py migrate
(cd frontend && npm ci && npm run build)
sudo systemctl restart ict-jobs
```
Run a backup first (`venv/bin/python manage.py backup_db`).

## Backups
- `ict-jobs-backup.timer` runs `manage.py backup_db` every night at 01:30.
- It makes a consistent copy of the database with SQLite's backup API, so it's safe while the app is running. Never copy the live `db.sqlite3` file directly.
- It checks the copy's integrity, mirrors the uploaded files into `BACKUP_DIR/media`, and deletes database copies older than `BACKUP_KEEP_DAYS`.
- Copy `BACKUP_DIR` to another machine or a USB drive regularly. A backup on the same disk doesn't survive a disk failure.

To restore: stop the app, copy a `db-*.sqlite3` backup to `SQLITE_PATH`, copy `media/` back, then start the app.
```bash
sudo systemctl stop ict-jobs
cp /var/backups/ict-jobs/db-20261231-013000.sqlite3 /var/lib/ict-jobs/db.sqlite3
rsync -a /var/backups/ict-jobs/media/ /var/lib/ict-jobs/media/
sudo systemctl start ict-jobs
```

## Mother Dashboard sync (later)
The payload isn't decided yet, so the sync timer isn't installed. Once `build_payload()` in
`apps/sync/client.py` is written:
1. Set `MOTHER_DASHBOARD_URL` (https only) and `MOTHER_DASHBOARD_API_KEY` in `.env`.
2. Install and enable `deploy/ict-jobs-sync.*` the same way as the backup timer.

Each run appears under Settings → Mother Dashboard sync.

## Moving to MySQL or MariaDB later
The code uses only the ORM. To switch:
1. Change `DATABASES` in `config/settings.py`, and remove the SQLite-only `OPTIONS`.
2. Run `migrate` on the new database, then move the data across with `dumpdata` / `loaddata`.
3. Use the database's own backup tool instead of `backup_db`.

## Windows server
- **App server:** gunicorn doesn't run on Windows. Use waitress instead: `pip install waitress`, then `waitress-serve --listen=127.0.0.1:8000 config.wsgi:application`. Run it as a service with NSSM or Task Scheduler (at startup).
- **Web server:** Use nginx for Windows with the same `deploy/nginx.conf`. Change `root` to the Windows path of `frontend\dist`.
- **Backups and sync:** Schedule `venv\Scripts\python manage.py backup_db` daily in Task Scheduler, and later `sync_mother_dashboard` the same way.
