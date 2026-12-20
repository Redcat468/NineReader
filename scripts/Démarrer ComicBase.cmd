@echo off
rem Démarre le serveur ComicBase (interface web + FTP) en arrière-plan, sans fenêtre.
cd /d "%~dp0.."
start "" ".venv\Scripts\pythonw.exe" -m server
