# Run by the Setup.exe uninstaller ("Apps & features" > ICT Job Request System > Uninstall).
# Stops the app and removes what install.ps1 registered. Keeps the data: the MySQL database is untouched; .env, backups and logs stay in the folder.
$nginxDir = "$PSScriptRoot\nginx"
Get-ScheduledTask -TaskName 'ICT Jobs - *' -ErrorAction SilentlyContinue | ForEach-Object {
    Stop-ScheduledTask -TaskName $_.TaskName
    Unregister-ScheduledTask -TaskName $_.TaskName -Confirm:$false
}
Get-CimInstance Win32_Process | Where-Object {
    ($_.CommandLine -like '*uvicorn*config.asgi*') -or ($_.CommandLine -like '*waitress*config.wsgi*') -or ($_.Name -eq 'nginx.exe' -and $_.ExecutablePath -like "$nginxDir\*")
} | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Remove-NetFirewallRule -DisplayName 'ICT Jobs (HTTP)' -ErrorAction SilentlyContinue
Remove-Item "$env:PUBLIC\Desktop\ICT Job Requests.url" -ErrorAction SilentlyContinue
