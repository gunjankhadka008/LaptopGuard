@echo off
cd /d "%~dp0"
:loop
venv\Scripts\python.exe listener.py
timeout /t 3 /nobreak >nul
goto loop
