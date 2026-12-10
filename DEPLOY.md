# Deploying on the office LAN

The app runs on one office server. Nginx serves the React build and passes `/api` to Django, which runs under
uvicorn (ASGI, so pages update instantly through `/api/live/`). Never use `manage.py runserver` in production. Nothing needs internet access, except the optional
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

## Windows server (automatic)
One script installs everything and makes the app start by itself whenever the PC turns on, even before anyone signs in.

**Easiest: the offline installer package.** It needs no internet and no Node on the server.
1. On a PC with internet and Node (e.g. the dev laptop), run
   `powershell -ExecutionPolicy Bypass -File deploy\windows\make-package.ps1`.
   It makes `package\ICT-Job-Requests-Setup-<date>.zip` (about 60 MB). The zip holds:
   - the committed code
   - the built frontend
   - the Python packages
   - the Python 3.13 installer and nginx
2. Copy the zip to the server (a USB stick is fine) and extract it to `C:\`. You get `C:\ict-jobs`.
3. Open `C:\ict-jobs` and double-click **`Install ICT Job Requests.cmd`**. It installs Python itself if it's missing.

The package never contains `.env`, the database, uploads or backups. To move existing data to a new server:
1. Run `python manage.py backup_db` on the old PC.
2. Copy the newest `backups\db-*.sqlite3` to `C:\ict-jobs\db.sqlite3`, and the `media` folder to `C:\ict-jobs\media`, **before** the first install.

To update later, make a new package, extract it over `C:\ict-jobs` (your data, `.env` and backups stay), and run the installer again.

**Without the package (from a copy of the repo):**
- Install Python 3.13 (tick "Add to PATH") and Node 20 or newer.
- Copy the project folder to the server, e.g. `C:\ict-jobs`. Use a path without spaces.
- The first run needs internet for Python and Node packages and the nginx download. After that, the app runs fully offline.
  - If the server has no internet, download `nginx-1.30.9.zip` from nginx.org on another PC and put it in `deploy\windows\`.

**Install:** double-click **`Install ICT Job Requests.cmd`** in the project folder and click **Yes** when Windows asks for administrator rights.
(The same from an administrator PowerShell: `powershell -ExecutionPolicy Bypass -File deploy\windows\install.ps1`.)

It does the following:
1. Sets up the venv and the packages.
2. Creates `.env` with a new secret key.
3. Backs up the database, runs `migrate`, and asks for the admin account if there is none.
4. Builds the frontend.
5. Sets up nginx in `deploy\windows\nginx` with `deploy/nginx.conf`.
6. Registers three Task Scheduler tasks, opens port 80 in the firewall, and puts an "ICT Job Requests" shortcut on the desktop.

At the end it prints the address for the other PCs, e.g. `http://192.168.1.10/`.

| Task | When | What |
|---|---|---|
| ICT Jobs - App | at boot | `deploy\windows\start-app.ps1`: uvicorn on 127.0.0.1:8000. It forces `DEBUG=False` and sets `ALLOWED_HOSTS` to the PC's current IPs on each boot. |
| ICT Jobs - Web | at boot | nginx on port 80 |
| ICT Jobs - Backup | daily 01:30 | `manage.py backup_db` |

**Updating:** copy in the new code (or `git pull`), then double-click the installer again. It stops the app, backs up the database, migrates, rebuilds and starts the app again.

**Tips:**
- Give the server a fixed IP (a DHCP reservation on the router), so the staff's bookmarks keep working.
- The network must be set to **Private** in Windows settings, or the firewall blocks the other PCs. The script warns you if it isn't.
- Logs: `logs\app.log` (the app) and `deploy\windows\nginx\logs\error.log` (nginx).
- Stop or start by hand: Task Scheduler, or `Stop-ScheduledTask "ICT Jobs - App"`.
