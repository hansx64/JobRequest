# Started at boot by the "ICT Jobs - App" scheduled task (see install.ps1). Runs the Django app under uvicorn (ASGI),
# which keeps the instant-update connections (/api/live/) open without tying up a thread each.
$root = (Resolve-Path "$PSScriptRoot\..\..").Path
Set-Location $root
New-Item -ItemType Directory -Force "$root\logs" | Out-Null

# Production values win over .env (django-environ never overwrites variables that are already set).
# The LAN IP is read at every boot, so a changed IP (DHCP, another network) keeps working.
$ips = Get-NetIPAddress -AddressFamily IPv4 |
    Where-Object { $_.IPAddress -ne '127.0.0.1' -and $_.IPAddress -notlike '169.254.*' } |
    ForEach-Object { $_.IPAddress }
$env:DEBUG = 'False'
$env:ALLOWED_HOSTS = (@('localhost', '127.0.0.1', $env:COMPUTERNAME) + $ips) -join ','

& "$root\venv\Scripts\python.exe" -m uvicorn config.asgi:application --host 127.0.0.1 --port 8000 --timeout-graceful-shutdown 5 *>> "$root\logs\app.log"
