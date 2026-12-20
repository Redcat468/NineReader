@echo off
rem À lancer après une modification du dossier web\ (nécessite Node.js).
cd /d "%~dp0..\web"
call npm install
call npm run build
pause
