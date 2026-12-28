@echo off
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 (
  python -X utf8 -I -B -S mizan_auto.py guide
) else (
  py -3 -X utf8 -I -B -S mizan_auto.py guide
)
pause
