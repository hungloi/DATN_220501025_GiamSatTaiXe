@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" -X utf8 -m training.webcam60 --combined
if errorlevel 1 pause
