@echo off
setlocal enabledelayedexpansion

cd /d "%~dp0"

if not exist .venv (
    python -m venv .venv
    .venv\Scripts\pip install -r requirements.txt
)

.venv\Scripts\python.exe scripts\job1_blend_refit.py %*
if errorlevel 1 exit /b %errorlevel%

.venv\Scripts\python.exe scripts\job1b_shrink_fit.py %*
if errorlevel 1 exit /b %errorlevel%

.venv\Scripts\python.exe scripts\job2_mask_threshold_fit.py %*
if errorlevel 1 exit /b %errorlevel%
