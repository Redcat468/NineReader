#!/bin/sh
# Recrée la bibliothèque de test synthétique dans C:\Temp\nrtest (aucun accès à la vraie bibliothèque)
cd "$(dirname "$0")/.." && .venv/Scripts/python.exe tests/make_test_lib.py
