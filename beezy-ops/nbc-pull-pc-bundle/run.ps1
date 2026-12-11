# NBC Sports prose pull: Windows launcher.
# Run from the extracted bundle folder: .\run.ps1

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

function Test-PythonCandidate {
    param(
        [string]$Executable,
        [string[]]$Prefix
    )

    try {
        $versionText = & $Executable @Prefix -c "import sys; print(str(sys.version_info[0]) + '.' + str(sys.version_info[1]) + '.' + str(sys.version_info[2]))" 2>$null
        if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($versionText)) {
            return $false
        }
        return ([version]$versionText.Trim() -ge [version]"3.11.0")
    }
    catch {
        return $false
    }
}

function Get-BankedCount {
    $players = New-Object 'System.Collections.Generic.HashSet[string]'
    $files = @()
    $sharedProgress = Join-Path $Root "nbc_pull_progress.jsonl"
    if (Test-Path $sharedProgress) {
        $files += $sharedProgress
    }
    $files += @(Get-ChildItem (Join-Path $Root "shards") -Filter "shard*_progress.jsonl" -ErrorAction SilentlyContinue | ForEach-Object { $_.FullName })

    foreach ($file in $files) {
        foreach ($line in Get-Content $file -ErrorAction SilentlyContinue) {
            try {
                $row = $line | ConvertFrom-Json
                if ($row.status -eq "banked" -and $row.player) {
                    [void]$players.Add([string]$row.player)
                }
            }
            catch {
                # A live driver can be mid-append; an incomplete final line is not fatal here.
            }
        }
    }
    return $players.Count
}

function Get-RunningDriverPid {
    param([string]$ScriptPath)

    try {
        $processes = Get-CimInstance Win32_Process -Filter "Name = 'python.exe' OR Name = 'pythonw.exe'" -ErrorAction Stop
        foreach ($process in $processes) {
            if ($process.CommandLine -and
                $process.CommandLine.IndexOf($ScriptPath, [System.StringComparison]::OrdinalIgnoreCase) -ge 0) {
                return [int]$process.ProcessId
            }
        }
    }
    catch {
        # If CIM is unavailable, Start-Process below still works; the check is only duplicate protection.
    }
    return $null
}

Write-Host "NBC Sports prose pull" -ForegroundColor Cyan
Write-Host "Bundle folder: $Root"

# 1. Find Python 3.11 or newer. Prefer the Windows py launcher and a stable 3.12/3.11 install.
$PythonExe = $null
$PythonPrefix = @()
$pyCommand = Get-Command py -ErrorAction SilentlyContinue
if ($pyCommand) {
    foreach ($minor in @(12, 11, 13, 14)) {
        $candidatePrefix = @("-3.$minor")
        if (Test-PythonCandidate -Executable $pyCommand.Source -Prefix $candidatePrefix) {
            $PythonExe = $pyCommand.Source
            $PythonPrefix = $candidatePrefix
            break
        }
    }
}
if (-not $PythonExe) {
    $pythonCommand = Get-Command python -ErrorAction SilentlyContinue
    if ($pythonCommand -and (Test-PythonCandidate -Executable $pythonCommand.Source -Prefix @())) {
        $PythonExe = $pythonCommand.Source
        $PythonPrefix = @()
    }
}
if (-not $PythonExe) {
    Write-Host ""
    Write-Host "Python 3.11 or newer was not found on PATH." -ForegroundColor Red
    Write-Host "Install Python from https://www.python.org/downloads/windows/, reopen PowerShell, and run .\run.ps1 again."
    exit 1
}
$pythonVersion = & $PythonExe @PythonPrefix --version
Write-Host "Using $pythonVersion ($PythonExe)"

# 2. Google credentials gate. Do this before installing packages so a missing login is a clean stop.
$AdcPath = Join-Path $env:APPDATA "gcloud\application_default_credentials.json"
if (-not (Test-Path $AdcPath)) {
    Write-Host ""
    Write-Host "Google Application Default Credentials were not found at:" -ForegroundColor Yellow
    Write-Host "  $AdcPath"
    Write-Host ""
    if (-not (Get-Command gcloud -ErrorAction SilentlyContinue)) {
        Write-Host "The gcloud command was not found either. Install Google Cloud CLI first:"
        Write-Host "  https://cloud.google.com/sdk/docs/install"
        Write-Host ""
    }
    Write-Host "Run these two commands once, then run .\run.ps1 again:"
    Write-Host "  gcloud auth application-default login"
    Write-Host "  gcloud config set project concrete-crow-445205-m4"
    exit 1
}

# 3. Create or reuse the local virtual environment and install the small dependency set.
$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Host "Creating .venv..."
    & $PythonExe @PythonPrefix -m venv (Join-Path $Root ".venv")
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Python could not create .venv." -ForegroundColor Red
        exit 1
    }
}
Write-Host "Installing requirements (already-installed packages are quick)..."
& $VenvPython -m pip install -r (Join-Path $Root "requirements.txt")
if ($LASTEXITCODE -ne 0) {
    Write-Host "pip install failed. Read the error above, fix it, and run .\run.ps1 again." -ForegroundColor Red
    exit 1
}

# 4. Environment for the five drivers. PYTHONUTF8 keeps player names and headlines
# on the same UTF-8 footing as the Linux run instead of the Windows locale default.
$env:NBCSPORTS_PULL_ENABLED = "1"
$env:GCS_BUCKET = "concrete-crow-445205-m4-mlb-data"
$env:GOOGLE_CLOUD_PROJECT = "concrete-crow-445205-m4"
$env:GOOGLE_APPLICATION_CREDENTIALS = $AdcPath
$env:PYTHONUTF8 = "1"
$env:PYTHONUNBUFFERED = "1"

$LogsDir = Join-Path $Root "logs"
New-Item -ItemType Directory -Force -Path $LogsDir | Out-Null

$drivers = @(
    @{ Shard = 1; Script = "shards\run_pull_shard1.py" },
    @{ Shard = 2; Script = "shards\run_pull_shard2.py" },
    @{ Shard = 3; Script = "shards\run_pull_nbc_shard3.py" },
    @{ Shard = 4; Script = "shards\run_pull_nbc_shard4.py" },
    @{ Shard = 5; Script = "shards\run_pull_nbc_shard5.py" }
)

$initialCount = Get-BankedCount
Write-Host ""
Write-Host "Snapshot progress before launch: $initialCount of 386 players banked."

$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$launched = @()
$alreadyRunning = @()
foreach ($driver in $drivers) {
    $scriptPath = Join-Path $Root $driver.Script
    $existingPid = Get-RunningDriverPid -ScriptPath $scriptPath
    if ($existingPid) {
        $alreadyRunning += [pscustomobject]@{
            Shard = $driver.Shard
            Pid = $existingPid
            Script = $scriptPath
        }
        Write-Host "Shard $($driver.Shard) is already running as python PID $existingPid; not starting a second copy."
        continue
    }

    $outLog = Join-Path $LogsDir "shard$($driver.Shard)-$stamp.out.log"
    $errLog = Join-Path $LogsDir "shard$($driver.Shard)-$stamp.err.log"
    $process = Start-Process -FilePath $VenvPython `
        -ArgumentList ('"' + $scriptPath + '"') `
        -WorkingDirectory $Root `
        -RedirectStandardOutput $outLog `
        -RedirectStandardError $errLog `
        -WindowStyle Hidden `
        -PassThru

    $launched += [pscustomobject]@{
        Shard = $driver.Shard
        Pid = [int]$process.Id
        ProcessName = "python"
        Script = $scriptPath
        StdOut = $outLog
        StdErr = $errLog
        StartedAt = (Get-Date).ToString("o")
    }
    Write-Host "Started shard $($driver.Shard): python PID $($process.Id)"
}

$pidFile = Join-Path $Root "run-pids.json"
$launched | ConvertTo-Json -Depth 4 | Set-Content -Path $pidFile -Encoding UTF8

if ($launched.Count -gt 0) {
    Start-Sleep -Seconds 3
    $stillRunning = 0
    foreach ($record in $launched) {
        if (Get-Process -Id $record.Pid -ErrorAction SilentlyContinue) {
            $stillRunning += 1
        }
        else {
            Write-Host "Warning: shard $($record.Shard) exited during startup. Check $($record.StdErr)" -ForegroundColor Yellow
        }
    }
    Write-Host "Drivers still running after the startup check: $stillRunning of $($launched.Count) newly launched."
    if ($stillRunning -eq 0 -and $alreadyRunning.Count -eq 0) {
        Write-Host "No driver stayed up. Read the newest files in .\logs and run .\run.ps1 again after fixing the cause." -ForegroundColor Red
        exit 1
    }
}

Write-Host ""
Write-Host "Progress check, run this in the bundle folder:"
Write-Host @'
$files = @('.\nbc_pull_progress.jsonl') + @(Get-ChildItem .\shards -Filter 'shard*_progress.jsonl' | ForEach-Object { $_.FullName }); $banked = @($files | ForEach-Object { Get-Content $_ | ForEach-Object { try { $_ | ConvertFrom-Json } catch {} } | Where-Object { $_.status -eq 'banked' } | ForEach-Object { $_.player } } | Sort-Object -Unique); "$($banked.Count) of 386 banked"
'@
Write-Host ""
Write-Host "Logs are in .\logs. Launched process IDs are in .\run-pids.json."
Write-Host "To stop only the drivers launched by this run:"
Write-Host @'
$jobs = Get-Content .\run-pids.json -Raw | ConvertFrom-Json; $jobs | ForEach-Object { Stop-Process -Id $_.Pid -ErrorAction SilentlyContinue }
'@
Write-Host ""
Write-Host "You can close PowerShell. The detached python drivers keep running."
