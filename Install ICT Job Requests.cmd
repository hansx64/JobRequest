@echo off
rem Double-click to install or update the ICT Job Request server. Windows will ask for administrator rights.
net session >nul 2>&1 || (powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs" & exit /b)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0deploy\windows\install.ps1"
pause
