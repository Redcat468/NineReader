@echo off
rem Lance NineReader dans la zone de notification (l'icône démarre et surveille le serveur).
cd /d "%~dp0.."
start "" ".venv\Scripts\pythonw.exe" "tray\__main__.py"
