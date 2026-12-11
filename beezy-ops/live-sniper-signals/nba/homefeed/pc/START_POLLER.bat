@echo off
cd /d "%~dp0"
echo Starting the home feed poller. Leave this window open during games.
echo Press Ctrl+C to stop.
python home_poller.py
pause
