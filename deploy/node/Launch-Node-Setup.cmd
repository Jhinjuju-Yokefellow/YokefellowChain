@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -STA -Command "Start-Process powershell.exe -Verb RunAs -ArgumentList ('-NoProfile -STA -File ' + [char]34 + (Join-Path (Get-Location) 'windows-setup.ps1') + [char]34)"
if errorlevel 1 pause
