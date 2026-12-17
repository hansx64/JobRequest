# Regenerates docs/ICT-Job-Request-System-Server-Guide.pdf: python docs/make_server_guide.py .
# Needs reportlab on the PC that builds it (pip install reportlab); it is not an app dependency.
"""Builds docs/ICT-Job-Request-System-Server-Guide.pdf (A4) with reportlab. Run with the repo root as argument."""
import sys
from datetime import date
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Frame, Image, KeepTogether, NextPageTemplate,
                                PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle, XPreformatted)
from reportlab.platypus.tableofcontents import TableOfContents

ROOT = Path(sys.argv[1])
OUT = ROOT / 'docs' / 'ICT-Job-Request-System-Server-Guide.pdf'

pdfmetrics.registerFont(TTFont('Body', 'C:/Windows/Fonts/segoeui.ttf'))
pdfmetrics.registerFont(TTFont('Body-Semi', 'C:/Windows/Fonts/seguisb.ttf'))
pdfmetrics.registerFont(TTFont('Body-Bold', 'C:/Windows/Fonts/segoeuib.ttf'))
pdfmetrics.registerFont(TTFont('Mono', 'C:/Windows/Fonts/consola.ttf'))
pdfmetrics.registerFontFamily('Body', normal='Body', bold='Body-Bold', italic='Body', boldItalic='Body-Bold')

BRAND = colors.HexColor('#1E6B34')
BRAND_SOFT = colors.HexColor('#E6F2E9')
INK = colors.HexColor('#1F2933')
MUTED = colors.HexColor('#5B6670')
LINE = colors.HexColor('#D5DBD7')
CODE_BG = colors.HexColor('#F3F5F4')
WARN = colors.HexColor('#8A5A00')
WARN_SOFT = colors.HexColor('#FFF5DD')

W, H = A4
M = 20 * mm

base = ParagraphStyle('base', fontName='Body', fontSize=10, leading=14.5, textColor=INK, alignment=TA_LEFT)
S = {
    'body': base,
    'small': ParagraphStyle('small', parent=base, fontSize=8.5, leading=12, textColor=MUTED),
    'h1': ParagraphStyle('h1', parent=base, fontName='Body-Bold', fontSize=17, leading=22, textColor=BRAND,
                         spaceBefore=16, spaceAfter=8),
    'h2': ParagraphStyle('h2', parent=base, fontName='Body-Semi', fontSize=12, leading=16, spaceBefore=12, spaceAfter=4),
    'bullet': ParagraphStyle('bullet', parent=base, leftIndent=14, bulletIndent=3, spaceAfter=2),
    'step': ParagraphStyle('step', parent=base, leftIndent=18, bulletIndent=0, spaceAfter=3),
    'cell': ParagraphStyle('cell', parent=base, fontSize=9, leading=12.5),
    'cellh': ParagraphStyle('cellh', parent=base, fontName='Body-Semi', fontSize=9, leading=12.5, textColor=BRAND),
    'code': ParagraphStyle('code', fontName='Mono', fontSize=8.6, leading=12, textColor=INK),
    'toc1': ParagraphStyle('toc1', parent=base, fontSize=10.5, leading=20, leftIndent=0),
}
CONTENT_W = W - 2 * M


class Doc(BaseDocTemplate):
    def afterFlowable(self, f):  # feed the table of contents
        if isinstance(f, Paragraph) and f.style.name == 'h1':
            key = 'h-' + f.getPlainText().split('.')[0]  # same key on every multiBuild pass
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(f.getPlainText(), key, 0)
            self.notify('TOCEntry', (0, f.getPlainText(), self.page, key))


def cover(c, d):
    c.saveState()
    c.setFillColor(BRAND)
    c.rect(0, H - 95 * mm, W, 95 * mm, stroke=0, fill=1)
    logo = ROOT / 'frontend' / 'public' / 'ict-logo.png'
    if logo.exists():
        c.drawImage(str(logo), M, H - 48 * mm, 26 * mm, 26 * mm, mask='auto', preserveAspectRatio=True)
    c.setFillColor(colors.white)
    c.setFont('Body-Semi', 11)
    c.drawString(M, H - 60 * mm, 'ICT Job Request Processing and Monitoring System')
    c.setFont('Body-Bold', 28)
    c.drawString(M, H - 74 * mm, 'Server Installation and')
    c.drawString(M, H - 86 * mm, 'Maintenance Guide')
    c.setFillColor(INK)
    c.setFont('Body', 11)
    y = H - 115 * mm
    for line in ('Installing the system on the office server, backing up and restoring',
                 'the database, updating, and the minimum hardware and software needed.'):
        c.drawString(M, y, line)
        y -= 16
    c.setFillColor(MUTED)
    c.setFont('Body', 9.5)
    c.drawString(M, 30 * mm, f'For: the ICT Office staff who look after the server')
    c.drawString(M, 24 * mm, f'Version: {date.today():%B %d, %Y}  ·  Installer: ICT-Job-Requests-Setup-<date>.exe')
    c.restoreState()


def page(c, d):
    c.saveState()
    c.setStrokeColor(LINE)
    c.setLineWidth(0.6)
    c.line(M, H - 13 * mm, W - M, H - 13 * mm)
    c.setFont('Body', 8)
    c.setFillColor(MUTED)
    c.drawString(M, H - 11 * mm, 'ICT Job Request System · Server Installation and Maintenance Guide')
    c.drawRightString(W - M, 10 * mm, f'Page {d.page}')
    c.restoreState()


def P(text, style='body'):
    return Paragraph(text, S[style])


def bullets(*items):
    return [Paragraph(t, S['bullet'], bulletText='•') for t in items]


def steps(*items, start=1):
    return [Paragraph(t, S['step'], bulletText=f'{i}.') for i, t in enumerate(items, start)]


def code(text):
    t = Table([[XPreformatted(text.strip('\n'), S['code'])]], colWidths=[CONTENT_W])
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), CODE_BG), ('BOX', (0, 0), (-1, -1), 0.5, LINE),
                           ('LEFTPADDING', (0, 0), (-1, -1), 8), ('RIGHTPADDING', (0, 0), (-1, -1), 8),
                           ('TOPPADDING', (0, 0), (-1, -1), 6), ('BOTTOMPADDING', (0, 0), (-1, -1), 6)]))
    return [Spacer(1, 3), t, Spacer(1, 6)]


def note(title, text, warn=False):
    fg, bg = (WARN, WARN_SOFT) if warn else (BRAND, BRAND_SOFT)
    body = Paragraph(f'<font name="Body-Semi" color="{fg.hexval().replace("0x", "#")}">{title}</font>  {text}', S['body'])
    t = Table([[body]], colWidths=[CONTENT_W])
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), bg), ('LINEBEFORE', (0, 0), (0, -1), 3, fg),
                           ('LEFTPADDING', (0, 0), (-1, -1), 10), ('RIGHTPADDING', (0, 0), (-1, -1), 10),
                           ('TOPPADDING', (0, 0), (-1, -1), 7), ('BOTTOMPADDING', (0, 0), (-1, -1), 7)]))
    return [Spacer(1, 4), t, Spacer(1, 8)]


def table(head, rows, widths):
    data = [[Paragraph(h, S['cellh']) for h in head]] + [[Paragraph(c, S['cell']) for c in r] for r in rows]
    t = Table(data, colWidths=[w * CONTENT_W for w in widths], repeatRows=1)
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), BRAND_SOFT), ('LINEBELOW', (0, 0), (-1, 0), 0.8, BRAND),
                           ('LINEBELOW', (0, 1), (-1, -1), 0.4, LINE), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                           ('TOPPADDING', (0, 0), (-1, -1), 5), ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
                           ('LEFTPADDING', (0, 0), (-1, -1), 6), ('RIGHTPADDING', (0, 0), (-1, -1), 6)]))
    return [Spacer(1, 3), t, Spacer(1, 8)]


def h1(text):
    return [CondPageBreak(60 * mm), P(text, 'h1')]


def h2(text):
    return [CondPageBreak(35 * mm), P(text, 'h2')]


story = [NextPageTemplate('page'), PageBreak()]

toc = TableOfContents()
toc.levelStyles = [S['toc1']]
story += [P('Contents', 'h2'), toc, Spacer(1, 10)]
story += note('Before you start.', 'You need: the installer file <b>ICT-Job-Requests-Setup-&lt;date&gt;.exe</b> on a USB drive, '
              'a Windows account on the server with <b>administrator</b> rights, and about 15 minutes. '
              'No internet connection is needed.')
story.append(PageBreak())

# 1
story += h1('1. About the system')
story += [P('The ICT Job Request System runs on <b>one office PC, the server</b>. Everyone else, including the front desk, the '
            'admin and the IT personnel, opens it in a web browser over the office network (LAN). It does not need the '
            'internet to work.')]
story += h2('What the installer sets up')
story += table(['Part', 'What it does'], [
    ['Web app', 'The job request system itself, in <b>C:\\ict-jobs</b>.'],
    ['Database', 'Uses the MySQL database <b>mpsu_ict_jobrequests</b>, which holds all requests, users and history. MySQL is '
                 'installed and the database created before the installer runs (section 3, step 2).'],
    ['Startup tasks', 'Start the app automatically whenever the server turns on, even before anyone signs in.'],
    ['Nightly backup', 'Copies the database every night at 1:30 AM into <b>C:\\ict-jobs\\backups</b>.'],
    ['Firewall rule', 'Lets other PCs on the office network reach the app (port 80).'],
    ['Desktop shortcut', '<b>ICT Job Requests</b> on the server\'s desktop opens the app.'],
], [0.26, 0.74])

# 2
story += h1('2. System requirements')
story += [P('The system is light: one office PC is enough for the whole office. The figures below are what we recommend; '
            'the system has been tested on Windows 11.')]
story += h2('Server PC: hardware')
story += table(['', 'Minimum', 'Recommended'], [
    ['Processor', '64-bit, 2 cores (Intel Core i3 / AMD Ryzen 3 or similar)', '4 cores'],
    ['Memory (RAM)', '4 GB', '8 GB'],
    ['Free disk space', '3 GB (app, Python and room for backups)', '20 GB or more, on an SSD'],
    ['Network', 'Wired Ethernet connection to the office network', 'Wired Ethernet with a fixed IP address'],
    ['Power', 'Stays on during office hours', 'Connected to a UPS, so short outages don\'t stop it'],
    ['Backup storage', 'A USB flash drive for weekly copies', 'A second drive or external disk'],
], [0.2, 0.42, 0.38])
story += h2('Server PC: software')
story += table(['Item', 'Requirement'], [
    ['Operating system', 'Windows 10 (64-bit, version 22H2) or Windows 11. Windows Server 2016 or newer should also work.'],
    ['Account', 'A Windows account with administrator rights, for installing and updating.'],
    ['Database', '<b>MySQL Community Server 8.4</b> or newer (free), installed on the server before the system. MariaDB 10.11 or '
                 'newer, or XAMPP\'s MariaDB, also works.'],
    ['Included in the installer', 'Python 3.13, the nginx web server, and everything the app needs.'],
    ['Not needed', 'Internet access, Node.js or Microsoft Office.'],
    ['Port 80', 'Must be free. Turn off IIS ("World Wide Web Publishing Service") or any other web server on the PC.'],
], [0.27, 0.73])
story += h2('Software the system runs on')
story += [P('Everything below must be on the server for the system to work. Only MySQL is installed by hand; the installer '
            'brings and sets up the rest, with no internet needed.')]
story += table(['Software', 'Version', 'What it does', 'How it gets there'], [
    ['MySQL Community Server', '8.4 LTS', 'Holds all the data. Its <b>mysqldump</b> tool makes the nightly backups.',
     '<b>You install it</b> before the system (section 3, step 2).'],
    ['Python', '3.13 (64-bit)', 'Runs the app.', 'Installer, if it is missing.'],
    ['Django and Django REST Framework', '6.1 and 3.18', 'The app itself: requests, sign-in, permissions, reports.',
     'Installer.'],
    ['uvicorn', '0.56', 'The app server. Listens only on the server itself (port 8000).', 'Installer.'],
    ['mysqlclient', '2.3', 'Lets the app talk to MySQL.', 'Installer.'],
    ['openpyxl', '3.1', 'Makes the Excel report files.', 'Installer.'],
    ['django-environ', '0.14', 'Reads the settings file (.env).', 'Installer.'],
    ['nginx', '1.30', 'The web server on port 80: sends the pages to browsers and passes requests to the app.',
     'Installer.'],
    ['Web pages (React)', 'built', 'The screens people use, already built, so Node.js is not needed.', 'Installer.'],
    ['Task Scheduler, Windows Firewall, PowerShell 5.1', 'built in', 'Start the app at boot, run the backup, open port 80, '
     'run the installer.', 'Part of Windows.'],
], [0.24, 0.13, 0.39, 0.24])
story += note('MySQL needs the Visual C++ runtime',
              'If the MySQL installer asks for the Microsoft Visual C++ Redistributable (x64), download it from '
              'Microsoft on a PC with internet, bring it by USB, install it, then install MySQL again.')
story += h2('User PCs (front desk, admin, IT personnel)')
story += table(['Item', 'Requirement'], [
    ['Browser', 'A current version of Google Chrome, Microsoft Edge or Mozilla Firefox.'],
    ['Screen', '1366 × 768 or larger on PCs. Phones on the same network also work; printing is best done from a PC.'],
    ['Network', 'Connected to the same office network as the server.'],
    ['Printer (front desk)', 'A printer that takes <b>long bond paper (8.5 × 13 in)</b>, for the IT Solutions Form, which '
                             'prints in landscape.'],
], [0.27, 0.73])

# 3
story += h1('3. Installing on the server')
story += h2('Step 1: Prepare the server')
story += steps(
    '<b>Fixed IP address.</b> Ask whoever manages the office router to reserve an IP address for the server (a "DHCP '
    'reservation"). Otherwise the address can change after a restart and users\' bookmarks stop working.',
    '<b>No sleep.</b> Settings → System → Power: set <b>Sleep</b> to <b>Never</b>. On a laptop, also set "When I close the lid" '
    'to <b>Do nothing</b>.',
    '<b>Windows Update.</b> Settings → Windows Update → Advanced options → <b>Active hours</b>: set them to office hours so '
    'the server doesn\'t restart in the middle of the day.')
story += h2('Step 2: Install MySQL and create the database')
story += steps(
    'Install <b>MySQL Community Server 8.4</b> (from mysql.com, on a PC with internet, then copy the installer by USB). '
    'Choose to run it as a Windows service that starts automatically, and write down the <b>root password</b> you set.',
    'Open <b>MySQL 8.4 Command Line Client</b> from the Start menu, type the root password, and paste these lines. '
    'Replace <b>a-strong-password</b> with a password for the app, and write it down:')
story += code('''CREATE DATABASE mpsu_ict_jobrequests CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'ictjobs'@'localhost' IDENTIFIED BY 'a-strong-password';
GRANT ALL PRIVILEGES ON mpsu_ict_jobrequests.* TO 'ictjobs'@'localhost';''')
story += steps('Type <b>exit</b> to close it.', start=3)
story += h2('Step 3: Run the installer')
story += steps(
    'Copy <b>ICT-Job-Requests-Setup-&lt;date&gt;.exe</b> from the USB drive to the server, e.g. to the Desktop. Copying by USB '
    'avoids the "Windows protected your PC" warning that downloaded files get.',
    'Double-click it. Windows asks <i>"Do you want to allow this app to make changes?"</i> and shows <b>Publisher: Unknown</b>, '
    'because the installer is not code-signed. Click <b>Yes</b>.',
    'Click through the wizard. Keep the folder <b>C:\\ict-jobs</b>.',
    'A black setup window opens and works for a few minutes. It installs Python, sets up the database, the startup tasks, '
    'the nightly backup and the firewall rule.',
    'On a first install it asks for the <b>MySQL details</b> from step 2. Press Enter to keep the value in brackets, then type '
    'the user <b>ictjobs</b> and its password (the password shows nothing on screen). It tests the connection and asks '
    'again if something is wrong.')
story += code('''Enter the MySQL database details.
MySQL server [localhost]:
Port [3306]:
Database name [mpsu_ict_jobrequests]:
User name: ictjobs
Password:
Connected to the database. Saved in .env.''')
story += steps(
    'Then it asks you to create the <b>admin account</b>. Typing the password shows nothing on screen; '
    'that is normal.', start=6)
story += code('''No admin account yet. Create it now:
Username: admin
First name: Juan
Last name: Dela Cruz
Password:
Password (again):
Superuser created successfully.''')
story += steps(
    'At the end it shows <b>Done</b> and the addresses to use, for example:', start=7)
story += code('''Done. The app starts by itself whenever this PC turns on.
On this PC:      http://localhost/  (shortcut on the desktop)
Other PCs:       http://192.168.1.10/''')
story += [P('Write down the <b>Other PCs</b> address and press any key to close the window.')]
story += note('If the window shows an error in red,', 'read the message: it says what to fix (for example, "Port 80 is '
              'already used"). Fix it and run the installer again; running it twice is safe. See section 9 for common problems.',
              warn=True)
story += h2('Step 4: First-time setup in the app')
story += steps(
    'On the server, open the <b>ICT Job Requests</b> shortcut on the desktop and sign in with the admin account.',
    '<b>Offices</b> page: add the offices and units that send requests.',
    '<b>Services</b> page: check the services offered (they come from the IT Solutions Form).',
    '<b>Settings</b> page: fill in the office details used on the printed form.',
    '<b>Users</b> page: create an account for each front desk staff member and each IT personnel.')
story += h2('Step 5: Check it from another PC')
story += steps(
    'On a front desk or IT personnel PC, open the browser and go to the <b>Other PCs</b> address, e.g. '
    '<b>http://192.168.1.10/</b>. Bookmark it.',
    'Sign in with one of the new accounts.',
    'Print a test IT Solutions Form on <b>long bond, landscape</b>, and check the paper size and margins on the office printer.')
story += note('Good to know.', 'The server starts with a new, empty database. Control Numbers start at <b>ICT26-0001</b> '
              '(ICT27-0001 in 2027) and restart every year.')

# 4
story += h1('4. How it runs day to day')
story += [P('Nobody has to start anything. When the server turns on, Windows starts the system in the background. If the '
            'server restarts (power outage, Windows Update), the system starts again by itself, and users only see a short '
            'interruption.')]
story += h2('The startup tasks')
story += [P('You can see them in <b>Task Scheduler</b> → Task Scheduler Library.')]
story += table(['Task', 'When', 'What it does'], [
    ['ICT Jobs - App', 'At startup', 'Runs the web app.'],
    ['ICT Jobs - Web', 'At startup', 'Runs the nginx web server on port 80, which users connect to.'],
    ['ICT Jobs - Backup', 'Every night, 1:30 AM', 'Backs up the database (section 5).'],
], [0.25, 0.22, 0.53])
story += h2('Important files and folders')
story += table(['Location', 'What it is'], [
    ['C:\\ict-jobs\\backups\\', 'The automatic and manual backups.'],
    ['C:\\ict-jobs\\.env', 'The server\'s settings and secret key. Keep it; don\'t share it.'],
    ['C:\\ict-jobs\\logs\\app.log', 'Error messages from the app.'],
    ['C:\\ict-jobs\\deploy\\windows\\nginx\\logs\\error.log', 'Error messages from the web server.'],
], [0.5, 0.5])
story += h2('Where to see it')
story += bullets(
    'The system does <b>not</b> appear under <b>Startup apps</b> in Task Manager. That list only shows programs that start '
    'when someone signs in; this system starts when the PC boots, before anyone signs in, so nobody can switch it off there '
    'by accident.',
    '<b>Task Scheduler</b> → Task Scheduler Library shows the three <b>ICT Jobs - …</b> tasks, with their status and last run.',
    'While it runs, Task Manager → <b>Details</b> shows <b>python.exe</b> (the app) and <b>nginx.exe</b> (the web server), '
    'running as <b>SYSTEM</b>.')
story += h2('Stopping it, and turning off automatic start')
story += [P('Uninstalling is only for removing the system for good. To stop it, choose the level you need:')]
story += table(['You want to…', 'Do this', 'Starts again by itself?'], [
    ['Stop it for now (e.g. maintenance)', '<b>Stop</b> commands below', 'Yes, at the next restart'],
    ['Stop it and keep it from starting at boot, but keep it installed', '<b>Stop</b>, then <b>Disable</b>',
     'No, not until you <b>Enable</b> it'],
    ['Remove it completely', 'Uninstall (section 8)', 'No. The data stays in C:\\ict-jobs'],
], [0.42, 0.3, 0.28])
story += [KeepTogether([P('Open <b>PowerShell as administrator</b> (Start → type PowerShell → right-click → Run as administrator):')] + code('''# Stop: ends the tasks and the programs they started
Get-ScheduledTask -TaskName 'ICT Jobs*' | Stop-ScheduledTask
Get-CimInstance Win32_Process | ? { $_.CommandLine -like '*uvicorn*' -or $_.Name -eq 'nginx.exe' } |
    % { Stop-Process -Id $_.ProcessId -Force }

# Disable: no automatic start at boot (also pauses the nightly backup)
Get-ScheduledTask -TaskName 'ICT Jobs*' | Disable-ScheduledTask

# Turn it back on: enable, then start (or restart the PC)
Get-ScheduledTask -TaskName 'ICT Jobs*' | Enable-ScheduledTask
Start-ScheduledTask 'ICT Jobs - App'; Start-ScheduledTask 'ICT Jobs - Web'
'''))]
story += [P('You can also right-click each task in Task Scheduler and choose <b>Disable</b> or <b>Enable</b>. To stop it '
            'right away, use the commands above: <b>End</b> in Task Scheduler can leave the programs running.')]

# 5
story += h1('5. Backups')
story += h2('Automatic backups')
story += bullets(
    'Every night at <b>1:30 AM</b> the system makes a copy of the database. If the server is off at 1:30, the backup runs '
    'as soon as it is turned on again.',
    'The copy is made safely while people are using the system.',
    'The installer also makes a backup <b>before every update</b>.',
    'Backups are saved in <b>C:\\ict-jobs\\backups</b>, named by date and time, for example '
    '<b>db-20261211-013000.sql</b> (December 11, 2026, 1:30:00 AM).',
    'Backups <b>older than 30 days are deleted automatically</b>. To keep them longer, add a line such as '
    '<b>BACKUP_KEEP_DAYS=90</b> to C:\\ict-jobs\\.env.')
story += note('Important: copy the backups off the server.', 'The automatic backups are on the same disk as the database. If '
              'the disk fails or the PC is lost, the backups are lost too. <b>Copy the C:\\ict-jobs\\backups folder to a USB '
              'drive or another PC at least once a week</b>, and keep that copy somewhere else.', warn=True)
story += h2('Making a backup by hand')
story += [P('Do this before anything risky, for example before moving the server. It is safe while people are using the system. '
            'Open <b>Command Prompt</b> and run:')]
story += code(r'''cd C:\ict-jobs
venv\Scripts\python manage.py backup_db''')
story += [P('It prints the name of the new backup file, for example:')]
story += code(r'Backed up to C:\ict-jobs\backups\db-20261211-143005.sql (512 KB); removed 0 old backup(s).')
story += h2('Weekly check (2 minutes)')
story += steps(
    'Open <b>C:\\ict-jobs\\backups</b> and check that there is a file from last night. If there isn\'t, see section 9.',
    'Copy the newest few files to the USB drive.')
story += [P('If a backup ends in <b>.json</b> instead of .sql, the backup command could not find MySQL\'s <b>mysqldump</b> tool. '
            'The backup is still complete, but check that MySQL is installed in its usual folder.')]

# 6
story += h1('6. Restoring a backup')
story += [P('Restore a backup only when the database is damaged or data was lost. <b>Everything entered after that backup was '
            'made will be lost</b>, so pick the newest good backup and tell users to check their latest entries.')]
story += steps(
    'Tell users to stop using the system.',
    'Find the backup to restore in <b>C:\\ict-jobs\\backups</b> (or on your USB drive), e.g. '
    '<b>db-20261211-013000.sql</b>.',
    'Open <b>PowerShell as administrator</b> and run these lines. In the line with <b>backups/</b>, use the name of your backup file:')
story += code(r'''Stop-ScheduledTask 'ICT Jobs - App'
Get-CimInstance Win32_Process | ? CommandLine -like '*uvicorn*' |
    % { Stop-Process -Id $_.ProcessId -Force }
cd C:\ict-jobs
venv\Scripts\python manage.py backup_db
& 'C:\Program Files\MySQL\MySQL Server 8.4\bin\mysql.exe' -u ictjobs -p mpsu_ict_jobrequests `
    -e "source C:/ict-jobs/backups/db-20261211-013000.sql"
Start-ScheduledTask 'ICT Jobs - App'
''')
story += [P('What the lines do: stop the app, back up the current data first (in case you need it), load the backup into '
            'MySQL (it asks for the <b>ictjobs</b> password), and start the app again. Write the backup\'s path with forward '
            'slashes (/) as shown.')]
story += steps(
    'Open the app, sign in and check that the requests are there. Users may have to sign in again.', start=4)
story += note('Restoring on a new server.', 'If the old server broke: install MySQL, create the database and install the system on the new PC first (section 3). Then '
              'follow the steps above with a backup from your USB drive. The users, requests and history all come back; '
              'everyone signs in with their usual username and password.')

# 7
story += h1('7. Updating to a new version')
story += [P('When the system is changed, you receive a new installer, <b>ICT-Job-Requests-Setup-&lt;new date&gt;.exe</b>.')]
story += steps(
    'Choose a quiet time (e.g. after office hours): the system is down for a few minutes during the update.',
    'Copy the new installer to the server by USB and double-click it. Click <b>Yes</b>, then go through the wizard.',
    'The setup window stops the system, <b>backs up the database</b>, applies the changes and starts the system again.',
    'Open the app and check that it works.')
story += [P('Updating <b>keeps</b> the database, users, settings (.env) and backups. You will not be asked for an admin account '
            'again.')]

# 8
story += h1('8. Uninstalling')
story += steps(
    'Settings → Apps → Installed apps → <b>ICT Job Request System</b> → <b>Uninstall</b>.',
    'This stops the system and removes the startup tasks, the firewall rule and the desktop shortcut.')
story += note('Your data is kept.', 'Uninstalling does not touch the MySQL database, and leaves <b>.env</b>, <b>backups</b> and '
              '<b>logs</b> in C:\\ict-jobs. Delete them yourself only when you are sure the data is no longer needed, after '
              'copying the backups somewhere safe.')

# 9
story += h1('9. Troubleshooting')
story += table(['Problem', 'What to do'], [
    ['The page opens but nothing loads, or signing in fails for everyone',
     'MySQL may not be running. Open <b>Services</b> on the server, find <b>MySQL84</b>, click <b>Start</b>, and check that its '
     'Startup type is <b>Automatic</b>. The details the app uses are in the <b>DB_</b> lines of C:\\ict-jobs\\.env.'],
    ['Other PCs can\'t open the address, but it works on the server',
     'Check that both PCs are on the same network (the first three numbers of the IP addresses usually match). Run the '
     'installer again: it repairs the firewall rule. Check that '
     'the server\'s IP address hasn\'t changed: run <b>ipconfig</b> on the server and compare.'],
    ['The address doesn\'t open anywhere, not even on the server',
     'Restart the server and wait two minutes. If it still fails, look at C:\\ict-jobs\\logs\\app.log and '
     'C:\\ict-jobs\\deploy\\windows\\nginx\\logs\\error.log, then run the installer again.'],
    ['Installer says "Port 80 is already used by …"',
     'Another program uses the web port. Turn it off (for IIS: Services → World Wide Web Publishing Service → Stop, Startup '
     'type Disabled), then run the installer again.'],
    ['No backup file from last night',
     'Check that the server was on. In Task Scheduler, look at <b>ICT Jobs - Backup</b> → Last Run Result. Make a backup by '
     'hand (section 5) to see the error message.'],
    ['A user forgot their password', 'The admin opens the <b>Users</b> page, edits the user and types a <b>New password</b>.'],
    ['The admin forgot the admin password',
     'On the server, in Command Prompt: <b>cd C:\\ict-jobs</b>, then <b>venv\\Scripts\\python manage.py changepassword '
     'admin</b> (use the admin\'s username).'],
    ['Antivirus blocks the installer',
     'The installer is not code-signed, so some antivirus programs are cautious. Ask whoever manages the antivirus to allow '
     'the file, then run it again.'],
], [0.33, 0.67])

# 10
story += h1('10. Quick reference')
story += table(['Task', 'How'], [
    ['Open the system (server)', 'Desktop shortcut <b>ICT Job Requests</b>, or <b>http://localhost/</b>'],
    ['Open the system (other PCs)', '<b>http://&lt;server IP&gt;/</b>, e.g. http://192.168.1.10/'],
    ['Find the server\'s IP address', 'On the server, Command Prompt: <b>ipconfig</b> → IPv4 Address'],
    ['Back up now', '<b>cd C:\\ict-jobs</b> then <b>venv\\Scripts\\python manage.py backup_db</b>'],
    ['Where backups are', '<b>C:\\ict-jobs\\backups</b>, kept for 30 days'],
    ['Restore', 'Section 6'],
    ['Update', 'Run the new Setup.exe (section 7)'],
    ['Stop / start / turn off automatic start', 'PowerShell commands in section 4'],
    ['Uninstall', 'Settings → Apps → ICT Job Request System → Uninstall'],
], [0.33, 0.67])

doc = Doc(str(OUT), pagesize=A4, leftMargin=M, rightMargin=M, topMargin=20 * mm, bottomMargin=18 * mm,
          title='ICT Job Request System: Server Installation and Maintenance Guide', author='ICT Office')
frame = Frame(M, 18 * mm, CONTENT_W, H - 38 * mm, id='f')
doc.addPageTemplates([PageTemplate('cover', [frame], onPage=cover), PageTemplate('page', [frame], onPage=page)])
doc.multiBuild(story)
print(OUT)
