@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" demo_gesture_workspace.py %*
if errorlevel 1 pause
