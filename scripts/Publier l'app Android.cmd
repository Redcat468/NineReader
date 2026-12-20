@echo off
cd /d "%~dp0.."
".venv\Scripts\python.exe" scripts\publier_apk.py %*
pause
