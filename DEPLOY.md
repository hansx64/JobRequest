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
SQLITE_PATH=/var/lib/ict-jobs/mpsu_ict_jobrequests.sqlite3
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
- It makes a consistent copy of the database with SQLite's backup API, so it's safe while the app is running. Never copy the live `mpsu_ict_jobrequests.sqlite3` file directly.
- It checks the copy's integrity and deletes database copies older than `BACKUP_KEEP_DAYS`.
- Copy `BACKUP_DIR` to another machine or a USB drive regularly. A backup on the same disk doesn't survive a disk failure.

To restore: stop the app, copy a `db-*.sqlite3` backup to `SQLITE_PATH`, then start the app.
```bash
sudo systemctl stop ict-jobs
cp /var/backups/ict-jobs/db-20261231-013000.sqlite3 /var/lib/ict-jobs/mpsu_ict_jobrequests.sqlite3
sudo systemctl start ict-jobs
```

## Mother Dashboard sync (later)
The payload isn't decided yet, so the sync timer isn't installed. Once `build_payload()` in
`apps/sync/client.py` is written:
1. Set `MOTHER_DASHBOARD_URL` (https only) and `MOTHER_DASHBOARD_API_KEY` in `.env`.
2. Install and enable `deploy/ict-jobs-sync.*` the same way as the backup timer.

Each run appears under Settings → Mother Dashboard sync.

## Using MySQL or MariaDB instead of SQLite
SQLite is the default. Setting `DATABASE_URL` in `.env` switches the app to MySQL 8.4+ or MariaDB 10.4+, and nothing else changes.
`backup_db` then runs `mysqldump` and writes `db-*.sql` files to `BACKUP_DIR`. If `mysqldump` is missing or fails, it writes a `db-*.json` file with Django's own export instead (see restore below).

**XAMPP:** its "MySQL" is MariaDB 10.4, which is too old. Leave XA**MariaDB older than 10.11 (e.g. XAMPP's 10.4):** Django 6.1 itself needs MariaDB 10.11+. `config/mysql_compat` (the app's database
backend) switches off the newer MariaDB features Django assumes, so XAMPP's MariaDB 10.4 works; it was tested on 10.4.32 (all tests, the
data copy, reports, backup and restore). Django doesn't support this, so after each Django update run the tests against the server's MariaDB.
With XAMPP, create the database and user in phpMyAdmin (SQL tab) and enter port 3306 in the installer.
Upgrading to MariaDB 10.11+ or MySQL 8.4+ later needs no change: the backend then behaves exactly like Django's own.as root):
```sql
CREATE DATABASE ict_jobs CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'ictjobs'@'localhost' IDENTIFIED BY 'a-strong-password';
GRANT ALL PRIVILEGES ON ict_jobs.* TO 'ictjobs'@'localhost';
```
To run `python manage.py test` against MySQL, the user also needs `GRANT ALL ON test_ict_jobs.* TO 'ictjobs'@'localhost';`.

**2. Copy the existing data out of SQLite** (skip this on a brand-new install). Leave `DATABASE_URL` unset for this step:
```
python -X utf8 manage.py dumpdata --natural-foreign --natural-primary -e contenttypes -e auth.permission -e sessions -o data.json
```

**3. Point the app at MySQL** in `.env` (characters such as `@ : / #` in the password must be URL-encoded, e.g. `@` → `%40`):
```
DATABASE_URL=mysql://ictjobs:a-strong-password@localhost:3306/ict_jobs
```

**4. Install the driver, create the tables, load the data:**
- Windows server, first install: the installer asks *SQLite or MySQL*. For MySQL it asks the server, port, database name, user and password, tests the connection (asking again if it fails), and writes `DATABASE_URL` to `.env` for you. Skip step 3.
- Windows server already installed: set `DATABASE_URL` (step 3) and run the installer again. It installs `mysqlclient` from `requirements-mysql.txt`, backs up the MySQL database and runs `migrate`.
- To copy old data in afterwards: `venv\Scripts\python -X utf8 manage.py loaddata data.json`.
- Linux: `sudo apt install pkg-config default-libmysqlclient-dev build-essential`, then
  `venv/bin/pip install -r requirements-mysql.txt`, `venv/bin/python manage.py migrate` and `venv/bin/python manage.py loaddata data.json`.

Keep `mpsu_ict_jobrequests.sqlite3` and `data.json` until you've checked the requests, users and reports in the app.
`backup_db` looks for `mysqldump` (or `mariadb-dump`) on PATH, then in the MySQL, MariaDB, XAMPP (`C:\xampp\mysql\bin`), WAMP and Laragon folders.
It says so when it falls back to JSON; putting `mysqldump` on the server PC gets the `.sql` backups back.

To restore, stop the app, then:
- `db-*.sql`: `mysql -u ictjobs -p ict_jobs -e "source C:/ict-jobs/backups/db-20261231-013000.sql"`
- `db-*.json`: empty the database (drop and create it again), then `venv\Scripts\python manage.py migrate` and
  `venv\Scripts\python -X utf8 manage.py loaddata backups\db-20261231-013000.json`.

## Windows server (automatic)
One script installs everything and makes the app start by itself whenever the PC turns on, even before anyone signs in.

**Easiest: the offline installer.** It needs no internet and no Node on the server.
1. On a PC with internet and Node (e.g. the dev laptop), commit your work and run
   `powershell -ExecutionPolicy Bypass -File deploy\windows\make-package.ps1`.
   It makes two files in `package\`; both hold the same things:
   - **`ICT-Job-Requests-Setup-<date>.exe`**: a normal installer with an uninstaller. Building it needs Inno Setup on that PC (`winget install JRSoftware.InnoSetup`).
   - **`ICT-Job-Requests-Setup-<date>.zip`**: the same files, for when the exe isn't wanted.

   The package holds the committed code, the built frontend, the Python packages, the Python 3.13 installer and nginx.
2. Copy the exe to the server by USB.
   - Downloaded or emailed files get the "Windows protected your PC" screen; a USB copy usually doesn't.
3. Double-click it and click **Yes**. The exe isn't code-signed, so Windows shows "Unknown publisher".
   - It installs to `C:\ict-jobs`, then opens the setup window, which installs Python if needed. On a first install it asks SQLite or MySQL (and the MySQL login details), then the admin account.
   - With the zip: extract it to `C:\`, open `C:\ict-jobs` and double-click **`Install ICT Job Requests.cmd`**.

**Uninstall:** Settings → Apps → *ICT Job Request System* → Uninstall.
- It stops the app and removes the startup tasks, the firewall rule and the shortcut.
- `mpsu_ict_jobrequests.sqlite3`, `.env`, `backups` and `logs` stay in `C:\ict-jobs`. Delete that folder yourself only if the data isn't needed.

The package never contains `.env`, the database or backups. To move existing data to a new server:
1. Run `python manage.py backup_db` on the old PC.
2. Copy the newest `backups\db-*.sqlite3` to `C:\ict-jobs\mpsu_ict_jobrequests.sqlite3` **before** the first install.

To update later, build a new package and run the new exe on the server. With the zip, extract it over `C:\ict-jobs` and run the installer again. Your data, `.env` and backups stay either way. Servers installed before 2026-12-17 have `db.sqlite3`: the installer renames it to `mpsu_ict_jobrequests.sqlite3`.

**Without the package (from a copy of the repo):**
- Install Python 3.13 (tick "Add to PATH") and Node 20 or newer.
- Copy the project folder to the server, e.g. `C:\ict-jobs`. Use a path without spaces.
- The first run needs internet for Python and Node packages and the nginx download. After that, the app runs fully offline.
  - If the server has no internet, download `nginx-1.30.9.zip` from nginx.org on another PC and put it in `deploy\windows\`.

**Install:** double-click **`Install ICT Job Requests.cmd`** in the project folder and click **Yes** when Windows asks for administrator rights.
(The same from an administrator PowerShell: `powershell -ExecutionPolicy Bypass -File deploy\windows\install.ps1`.)

It does the following:
1. Sets up the venv and the packages.
2. Creates `.env` with a new secret key. On a first install it asks SQLite or MySQL; for MySQL it asks the login details, tests them and saves `DATABASE_URL`. Updates keep the choice.
3. Backs up the database, runs `migrate`, and asks for the admin account if there is none.
4. Builds the frontend.
5. Locks the folder: only administrators (and your own account, if it had access of its own) can open it. Windows asks for permission when you open `C:\ict-jobs` in Explorer.
6. Sets up nginx in `deploy\windows\nginx` with `deploy/nginx.conf`.
7. Registers three Task Scheduler tasks, opens port 80 in the firewall, and puts an "ICT Job Requests" shortcut on the desktop.

At the end it prints the address for the other PCs, e.g. `http://192.168.1.10/`.

| Task | When | What |
|---|---|---|
| ICT Jobs - App | at boot | `deploy\windows\start-app.ps1`: uvicorn on 127.0.0.1:8000. It forces `DEBUG=False` and accepts any host name or IP (`ALLOWED_HOSTS=*`), so a new IP works at once. |
| ICT Jobs - Web | at boot | nginx on port 80 |
| ICT Jobs - Backup | daily 01:30 | `manage.py backup_db` |

**Updating:** copy in the new code (or `git pull`), then double-click the installer again. It stops the app, backs up the database, migrates, rebuilds and starts the app again.

**Tips:**
- Give the server a fixed IP (a DHCP reservation on the router), so the staff's bookmarks keep working.
- The firewall rule opens port 80 on every network type (Domain, Private and Public), since office networks are often detected as Public.
- Logs: `logs\app.log` (the app) and `deploy\windows\nginx\logs\error.log` (nginx).
- Stop or start by hand: Task Scheduler, or `Stop-ScheduledTask "ICT Jobs - App"`.
