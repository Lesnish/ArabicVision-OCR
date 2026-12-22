@echo off
cd /d "%~dp0"
echo ArabicVision: update this Docker Compose project.
echo If the database password differs, back up vision and replace the postgres password.
echo Other clients using this role will need the new credentials.
choice /C YN /M "Proceed"
if errorlevel 2 exit /b 1
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0start.ps1" -RotateExisting
if errorlevel 1 pause
