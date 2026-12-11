$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

if (-not (Test-Path ".venv")) {
    python -m venv .venv
    & .\.venv\Scripts\pip.exe install -r requirements.txt
}

& .\.venv\Scripts\python.exe scripts\job1_blend_refit.py @args
& .\.venv\Scripts\python.exe scripts\job1b_shrink_fit.py @args
& .\.venv\Scripts\python.exe scripts\job2_mask_threshold_fit.py @args
