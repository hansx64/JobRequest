; Inno Setup script for ICT-Job-Requests-Setup-<date>.exe. Compiled by make-package.ps1 (it passes Stage and
; OutName); don't run it on its own. The exe copies the offline package to C:\ict-jobs and runs the same installer as the zip.
#ifndef Stage
  #error Build with deploy\windows\make-package.ps1
#endif

[Setup]
; AppId stays the same forever: a newer Setup.exe then updates the existing install instead of adding a second one.
AppId={{6F0B8E2A-3C4D-4E51-9A7B-1D2C3E4F5A60}
AppName=ICT Job Request System
AppVersion={#Version}
AppPublisher=ICT Office
DefaultDirName=C:\ict-jobs
DisableProgramGroupPage=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={#Stage}\..
OutputBaseFilename={#OutName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayName=ICT Job Request System
SetupIconFile=ict.ico
UninstallDisplayIcon={app}\deploy\windows\ict.ico

[Files]
; Only the package's files: mpsu_ict_jobrequests.sqlite3, .env, venv, backups and logs on the server are never touched or removed.
Source: "{#Stage}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Run]
; A visible window: it asks for the admin account on a first install, and waits for a key at the end.
Filename: "{app}\Install ICT Job Requests.cmd"; StatusMsg: "Setting up the server (Python, database, startup tasks)..."; Flags: waituntilterminated

[UninstallRun]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\deploy\windows\uninstall.ps1"""; Flags: runhidden waituntilterminated; RunOnceId: "StopApp"
