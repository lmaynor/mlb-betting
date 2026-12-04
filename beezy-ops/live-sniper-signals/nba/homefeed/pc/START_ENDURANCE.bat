@echo off
cd /d "%~dp0"
echo Running the 30-minute endurance check. Leave this window open.
python endurance_check.py
echo.
echo Done. Tell Iggy the VERDICT line above.
pause
