# Builds one offline installer zip for the server PC. Run it on a PC with internet and Node (e.g. the dev laptop):
#   powershell -ExecutionPolicy Bypass -File deploy\windows\make-package.ps1
# Output: package\ICT-Job-Requests-Setup-<date>.zip. On the server: extract it to C:\, open C:\ict-jobs,
# double-click "Install ICT Job Requests.cmd". The server needs no internet and no Node.
# Only committed code goes in (git archive): never .env, mpsu_ict_jobrequests.sqlite3, media, backups or venv.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot\..\..").Path
$pythonVersion = '3.13.17'
$nginxVersion = '1.30.9'   # keep in step with install.ps1
Set-Location $root

function Step($text) { Write-Host "`n== $text" -ForegroundColor Cyan }
function Run($exe) {
    & $exe @args
    if ($LASTEXITCODE -ne 0) { throw "Failed: $exe $args" }
}

if (git status --porcelain --untracked-files=no) {
    Write-Host 'Warning: uncommitted changes are NOT included. Commit them first if they should ship.' -ForegroundColor Yellow
}

$out = "$root\package"
$stage = "$out\ict-jobs"
if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }
New-Item -ItemType Directory -Force $stage | Out-Null

Step 'App code (committed files only)'
Run git archive --format=zip -o "$out\code.zip" HEAD
Expand-Archive "$out\code.zip" $stage -Force
Remove-Item "$out\code.zip"

Step 'Frontend build'
Push-Location "$root\frontend"
try { Run npm.cmd run build } finally { Pop-Location }   # npm.cmd: npm.ps1 fails on build warnings under Stop
Copy-Item "$root\frontend\dist" "$stage\frontend\dist" -Recurse

Step 'Python packages for the server (Windows, Python 3.13)'
Run python -m pip download -q -r requirements.txt -r requirements-mysql.txt -d "$stage\deploy\windows\wheels" `
    --only-binary=:all: --platform win_amd64 --python-version 3.13

Step 'Python and nginx installers'
$cache = "$out\downloads"   # kept between runs so they download once
New-Item -ItemType Directory -Force $cache | Out-Null
foreach ($url in "https://www.python.org/ftp/python/$pythonVersion/python-$pythonVersion-amd64.exe",
                 "https://nginx.org/download/nginx-$nginxVersion.zip") {
    $file = "$cache\$(Split-Path $url -Leaf)"
    if (-not (Test-Path $file)) {   # curl.exe ships with Windows; retries and resumes on an unstable connection
        Run curl.exe -fL --retry 10 --retry-all-errors -C - -o "$file.part" $url
        Move-Item "$file.part" $file
    }
    Copy-Item $file "$stage\deploy\windows\"
}

Step 'Zip'
$date = Get-Date -Format yyyyMMdd
$name = "ICT-Job-Requests-Setup-$date"
$zip = "$out\$name.zip"
if (Test-Path $zip) { Remove-Item $zip }
Run tar.exe -a -c -f $zip -C $out ict-jobs   # tar.exe ships with Windows; Compress-Archive trips over files antivirus is scanning

Step 'Setup.exe (Inno Setup)'
$iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe") |
    Where-Object { Test-Path $_ } | Select-Object -First 1
if ($iscc) { Run $iscc /Q "/DStage=$stage" "/DOutName=$name" "/DVersion=$date" "$root\deploy\windows\setup.iss" }
else { Write-Host 'Inno Setup not installed (winget install JRSoftware.InnoSetup): skipping the exe, the zip still works.' -ForegroundColor Yellow }
Remove-Item $stage -Recurse -Force

Write-Host "`nDone:" -ForegroundColor Green
Get-ChildItem "$out\$name.*" | ForEach-Object { Write-Host "  $($_.FullName) ($([math]::Round($_.Length / 1MB)) MB)" }
Write-Host 'exe: copy it to the server by USB and double-click it.'
Write-Host 'zip: extract to C:\, open C:\ict-jobs and double-click "Install ICT Job Requests.cmd".'
