# Installs (or updates) the ICT Job Request system on a Windows server PC.
# Easiest: double-click "Install ICT Job Requests.cmd" in the project folder. Or, from an administrator PowerShell:
#   powershell -ExecutionPolicy Bypass -File deploy\windows\install.ps1
# Safe to run again: after copying new code, run it again to update (it backs up the database first).
#Requires -RunAsAdministrator
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot\..\..").Path
$here = $PSScriptRoot
$nginxVersion = '1.30.9'
$nginxDir = "$here\nginx"
$nginxPrefix = ($nginxDir -replace '\\', '/') + '/'   # forward slashes: a quoted path ending in \ breaks argument parsing
$py = "$root\venv\Scripts\python.exe"
Set-Location $root

function Step($text) { Write-Host "`n== $text" -ForegroundColor Cyan }
function Run($exe) {  # run a native command, stop on failure
    & $exe @args
    if ($LASTEXITCODE -ne 0) { throw "Failed: $exe $args" }
}

# Offline package (make-package.ps1): bundled wheels, Python installer and a built frontend, so no internet or Node.
$packaged = Test-Path "$here\wheels"
if ($packaged) { Get-ChildItem $root -Recurse -File | Unblock-File }   # files from a downloaded zip carry a "from the internet" mark

Step 'Checking Python and Node'
function Find-Python {  # skip the WindowsApps alias: it only opens the Microsoft Store
    $c = @("$env:ProgramFiles\Python313\python.exe") + @(Get-Command python -All -ErrorAction SilentlyContinue | ForEach-Object Source)
    $c | Where-Object { $_ -and $_ -notlike '*\WindowsApps\*' -and (Test-Path $_) } | Select-Object -First 1
}
$basePy = Find-Python
if (-not $basePy) {
    $setup = Get-ChildItem "$here\python-*-amd64.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $setup) { throw 'Install Python 3.13 (tick "Add to PATH"), then run this again.' }
    Write-Host "Installing $($setup.Name) (takes a minute)..."
    $p = Start-Process $setup.FullName '/quiet InstallAllUsers=1 PrependPath=1 Include_test=0' -Wait -PassThru
    if ($p.ExitCode -ne 0) { throw "Python setup failed (exit $($p.ExitCode))." }
    $basePy = Find-Python
    if (-not $basePy) { throw 'Python was installed but not found. Restart the PC and run this again.' }
}
$haveNpm = (-not $packaged) -and [bool](Get-Command npm.cmd -ErrorAction SilentlyContinue)
if (-not $haveNpm -and -not (Test-Path "$root\frontend\dist\index.html")) {
    throw 'Install Node 20 or newer, or copy a built frontend\dist folder here, then run this again.'
}

Step 'Stopping the running app (if any)'
foreach ($t in 'ICT Jobs - App', 'ICT Jobs - Web') {
    if (Get-ScheduledTask -TaskName $t -ErrorAction SilentlyContinue) { Stop-ScheduledTask -TaskName $t }
}
# Task Scheduler may leave child processes behind: stop our app server (uvicorn, or waitress from older installs) and nginx explicitly.
Get-CimInstance Win32_Process | Where-Object {
    ($_.CommandLine -like '*uvicorn*config.asgi*') -or ($_.CommandLine -like '*waitress*config.wsgi*') -or ($_.Name -eq 'nginx.exe' -and $_.ExecutablePath -like "$nginxDir\*")
} | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

Step 'Folder permissions'
# The startup tasks run files from here as SYSTEM, and .env, the database and the backups are here too: other Windows
# accounts on this PC get no access (a folder in C:\ lets every user change files). Existing access for your own account stays.
Run icacls $root /inheritance:d /q
Run icacls $root /remove:g '*S-1-5-32-545' '*S-1-5-11' '*S-1-1-0' /q   # Users, Authenticated Users, Everyone
foreach ($f in "$here\ict.ico", "$root\unins000.exe") {   # Windows itself opens these: shortcut icon, Settings > Uninstall
    if (Test-Path $f) { Run icacls $f /grant '*S-1-5-32-545:RX' /q }
}

Step 'Python packages'
if (-not (Test-Path $py)) { Run $basePy -m venv venv }
if ($packaged) { Run $py -m pip install -q --no-index --find-links "$here\wheels" -r requirements.txt }
else { Run $py -m pip install -q -r requirements.txt }   # needs internet only the first time

Step 'Settings (.env)'
$firstRun = -not (Test-Path "$root\.env")
if ($firstRun) { Copy-Item "$root\.env.example" "$root\.env" }
$envText = Get-Content "$root\.env" -Raw
if ($envText -match '(?m)^SECRET_KEY=change-me\s*$') {
    $key = & $py -c "from django.core.management.utils import get_random_secret_key as g; print(g())"
    $envText = $envText -replace '(?m)^SECRET_KEY=change-me\s*$', "SECRET_KEY=$key`r`n"
    Set-Content "$root\.env" $envText -NoNewline -Encoding ascii
    Write-Host 'Generated a new SECRET_KEY.'
}
# DEBUG and ALLOWED_HOSTS are set by start-app.ps1 at every boot, so .env can keep its development values.
$mysql = $envText -match '(?m)^DATABASE_URL=\S'   # MySQL/MariaDB instead of SQLite (see DEPLOY.md)
if ($firstRun) {   # updates keep the database chosen here; to change it later, edit DATABASE_URL in .env
    do { $choice = Read-Host 'Database: 1 = MySQL/MariaDB (already created on the server), 2 = SQLite (built in). Type 1 or 2' }
    until ($choice -in '1', '2')
    $mysql = $choice -eq '1'
}
if ($mysql) {
    if ($packaged) { Run $py -m pip install -q --no-index --find-links "$here\wheels" -r requirements-mysql.txt }
    else { Run $py -m pip install -q -r requirements-mysql.txt }
}
if ($firstRun -and $mysql) {
    if (Test-Path "$root\mpsu_ict_jobrequests.sqlite3") {
        Write-Host 'Note: the data in mpsu_ict_jobrequests.sqlite3 is not copied to MySQL (see DEPLOY.md: dumpdata / loaddata).' -ForegroundColor Yellow
    }
    while ($true) {
        $dbHost = Read-Host 'MySQL server [localhost]'; if (-not $dbHost) { $dbHost = 'localhost' }
        do { $port = Read-Host 'Port [3306]'; if (-not $port) { $port = '3306' } } until ($port -match '^\d+$')
        do { $name = Read-Host 'Database name' } until ($name)
        do { $user = Read-Host 'User name' } until ($user)
        $secure = Read-Host 'Password' -AsSecureString
        $pass = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))
        # URL-encode, so characters such as @ : / # in the password survive
        $url = "mysql://$([uri]::EscapeDataString($user)):$([uri]::EscapeDataString($pass))@${dbHost}:$port/$([uri]::EscapeDataString($name))"
        $envText = ((Get-Content "$root\.env" -Raw) -replace '(?m)^DATABASE_URL=.*(\r?\n)?', '').TrimEnd() + "`r`nDATABASE_URL=$url`r`n"
        Set-Content "$root\.env" $envText -NoNewline -Encoding ascii
        # Prints the error to stdout: under Stop, PowerShell 5.1 turns a native command's stderr into a terminating error.
        $test = "from django.db import connection`ntry: connection.ensure_connection()`nexcept Exception as e: print(e); raise SystemExit(1)"
        $ErrorActionPreference = 'Continue'
        $err = & $py manage.py shell -v 0 -c $test 2>$null
        $code = $LASTEXITCODE
        $ErrorActionPreference = 'Stop'
        if ($code -eq 0) { Write-Host 'Connected to the database. Saved in .env.' -ForegroundColor Green; break }
        Write-Host "Could not connect: $err" -ForegroundColor Red
        Write-Host 'Enter the database details again.'
    }
}

Step 'Database'
# Installs before 2026-12-17 used db.sqlite3: rename it (the app is stopped) so migrate doesn't start an empty database.
if ((Test-Path "$root\db.sqlite3") -and -not (Test-Path "$root\mpsu_ict_jobrequests.sqlite3")) {
    foreach ($s in '', '-journal', '-wal', '-shm') {
        if (Test-Path "$root\db.sqlite3$s") { Move-Item "$root\db.sqlite3$s" "$root\mpsu_ict_jobrequests.sqlite3$s" }
    }
    Write-Host 'Renamed db.sqlite3 to mpsu_ict_jobrequests.sqlite3.'
}
if ($mysql -or (Test-Path "$root\mpsu_ict_jobrequests.sqlite3")) { Run $py manage.py backup_db }   # before migrating, in case anything goes wrong
Run $py manage.py migrate
$hasAdmin = & $py manage.py shell -c "from apps.accounts.models import User; print(User.objects.filter(role='ADMIN', is_active=True).exists())"
if ("$hasAdmin" -notmatch 'True') {
    Write-Host 'No admin account yet. Create it now:' -ForegroundColor Yellow
    Run $py manage.py createsuperuser
}

Step 'Frontend'
if ($haveNpm) {
    Push-Location "$root\frontend"
    try {
        if (-not (Test-Path 'node_modules')) { Run npm.cmd ci }   # needs internet only the first time
        Run npm.cmd run build   # npm.cmd, not npm.ps1: under ErrorActionPreference=Stop the .ps1 fails on build warnings
    } finally { Pop-Location }
} else { Write-Host 'Using the built frontend\dist.' }

Step 'Web server (nginx)'
if (-not (Test-Path "$nginxDir\nginx.exe")) {
    $zip = Get-ChildItem "$here\nginx-*.zip" -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $zip) {
        $zipPath = "$here\nginx-$nginxVersion.zip"
        try {
            [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
            Invoke-WebRequest "https://nginx.org/download/nginx-$nginxVersion.zip" -OutFile $zipPath -UseBasicParsing
        } catch {
            throw "No internet. Download nginx-$nginxVersion.zip from nginx.org on another PC, put it in $here, then run this again."
        }
        $zip = Get-Item $zipPath
    }
    $tmp = "$here\nginx-extract"
    Expand-Archive $zip.FullName $tmp -Force
    Move-Item (Get-ChildItem $tmp -Directory | Select-Object -First 1).FullName $nginxDir
    Remove-Item $tmp -Recurse -Force
}
# Same site config as Linux (deploy\nginx.conf), with the Windows path to the build.
$dist = ("$root\frontend\dist" -replace '\\', '/')
$site = (Get-Content "$root\deploy\nginx.conf" -Raw) -replace '/opt/ict-jobs/frontend/dist', $dist
$conf = "worker_processes 1;`nevents { worker_connections 1024; }`nhttp {`n    include mime.types;`n    default_type application/octet-stream;`n    sendfile on;`n$site`n}`n"
Set-Content "$nginxDir\conf\nginx.conf" $conf -Encoding ascii
Run "$nginxDir\nginx.exe" -p $nginxPrefix -t

$busy = Get-NetTCPConnection -LocalPort 80 -State Listen -ErrorAction SilentlyContinue
if ($busy) {
    $name = (Get-Process -Id $busy[0].OwningProcess).ProcessName
    throw "Port 80 is already used by '$name'. Stop that program (or IIS / World Wide Web Publishing service), then run this again."
}

Step 'Startup tasks (run at boot, even when nobody is signed in)'
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1)
$system = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
$atBoot = New-ScheduledTaskTrigger -AtStartup
function Register($name, $action, $trigger) {
    Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings -Principal $system -Force | Out-Null
}
Register 'ICT Jobs - App' (New-ScheduledTaskAction -Execute 'powershell.exe' -WorkingDirectory $root `
    -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$here\start-app.ps1`"") $atBoot
Register 'ICT Jobs - Web' (New-ScheduledTaskAction -Execute "$nginxDir\nginx.exe" -Argument "-p `"$nginxPrefix`"" -WorkingDirectory $nginxDir) $atBoot
Register 'ICT Jobs - Backup' (New-ScheduledTaskAction -Execute $py -Argument 'manage.py backup_db' -WorkingDirectory $root) `
    (New-ScheduledTaskTrigger -Daily -At '1:30 AM')
Start-ScheduledTask -TaskName 'ICT Jobs - App'
Start-ScheduledTask -TaskName 'ICT Jobs - Web'

Step 'Firewall (port 80)'
# Every network type: office networks are often detected as Public. Only port 80 opens; nothing else changes.
if (Get-NetFirewallRule -DisplayName 'ICT Jobs (HTTP)' -ErrorAction SilentlyContinue) {
    Set-NetFirewallRule -DisplayName 'ICT Jobs (HTTP)' -Profile Any -Enabled True   # older installs had Domain, Private only
} else {
    New-NetFirewallRule -DisplayName 'ICT Jobs (HTTP)' -Direction Inbound -Protocol TCP -LocalPort 80 -Action Allow -Profile Any | Out-Null
}

Step 'Desktop shortcut'
Set-Content "$env:PUBLIC\Desktop\ICT Job Requests.url" "[InternetShortcut]`r`nURL=http://localhost/`r`nIconFile=$here\ict.ico`r`nIconIndex=0" -Encoding ascii

Step 'Checking that it answers'
$ok = $false
foreach ($i in 1..15) {
    try { Invoke-WebRequest 'http://localhost/api/auth/csrf/' -UseBasicParsing -TimeoutSec 3 | Out-Null; $ok = $true; break } catch { Start-Sleep 2 }
}
$ips = Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -ne '127.0.0.1' -and $_.IPAddress -notlike '169.254.*' }
if ($ok) {
    Write-Host "`nDone. The app starts by itself whenever this PC turns on." -ForegroundColor Green
    Write-Host 'On this PC:      http://localhost/  (shortcut on the desktop)'
    foreach ($ip in $ips) { Write-Host "Other PCs:       http://$($ip.IPAddress)/" }
} else {
    Write-Host "`nThe app did not answer. Check $root\logs\app.log and $nginxDir\logs\error.log." -ForegroundColor Red
    exit 1
}
