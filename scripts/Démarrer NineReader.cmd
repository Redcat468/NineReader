@echo off
rem Démarre le serveur NineReader (interface web + FTP) en arrière-plan, sans fenêtre.
cd /d "%~dp0.."
start "" ".venv\Scripts\pythonw.exe" -m server
