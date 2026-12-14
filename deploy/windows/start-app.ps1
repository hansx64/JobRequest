# Started at boot by the "ICT Jobs - App" scheduled task (see install.ps1). Runs the Django app under uvicorn (ASGI),
# which keeps the instant-update connections (/api/live/) open without tying up a thread each.
$root = (Resolve-Path "$PSScriptRoot\..\..").Path
Set-Location $root
New-Item -ItemType Directory -Force "$root\logs" | Out-Null

# Production values win over .env (django-environ never overwrites variables that are already set).
# Any host: the app only listens to nginx on this PC, and an IP list read at boot broke when Wi-Fi or DHCP gave a new
# address later. Nothing builds links from the Host header (no build_absolute_uri), so a fixed list protects little here.
$env:DEBUG = 'False'
$env:ALLOWED_HOSTS = '*'

& "$root\venv\Scripts\python.exe" -m uvicorn config.asgi:application --host 127.0.0.1 --port 8000 --timeout-graceful-shutdown 5 *>> "$root\logs\app.log"
