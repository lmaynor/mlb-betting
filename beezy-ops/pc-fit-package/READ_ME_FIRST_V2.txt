V2 NOTE (supersedes the runner instructions in README.md)

The v1 zip's run_all.bat / run_all.ps1 runners were flagged by
Windows Defender. They were benign (create a venv, pip install, run
three Python scripts), but unsigned batch/PowerShell scripts that
install packages are a classic false-positive pattern in downloaded
zips. V2 removes all shell scripts (.bat, .ps1, .sh) and the build/
folder, and replaces the runner with a pure-Python one.

Wherever README.md says run_all.bat or run_all.ps1, instead run:

    python run_all.py --smoke     (first, to reproduce smoke_results/)
    python run_all.py             (the full run)

Everything else in the package — data, job scripts, pre-registered
reads, smoke baseline — is unchanged from v1.
