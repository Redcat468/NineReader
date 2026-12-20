@echo off
rem Tri manuel de l'inbox dans une console (même chose que le bouton « Analyser l'inbox » de l'interface).
chcp 65001 >nul
title Tri des BD
set PYTHONIOENCODING=utf-8
set PYTHONWARNINGS=ignore
"%~dp0..\.venv\Scripts\python.exe" "%~dp0..\tri\tri_bd.py" %*
echo.
pause
