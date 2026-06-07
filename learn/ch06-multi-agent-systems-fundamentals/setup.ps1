# OrchestraKit . Chapter 6 — Multi Agent Systems Fundamentals — environment setup (Windows PowerShell)
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
#
# Creates an ISOLATED virtual environment (.venv) for THIS chapter and installs exactly the
# dependencies its practical task needs, from requirements.txt.
#
# Usage (from this chapter's folder):
#     powershell -ExecutionPolicy Bypass -File .\setup.ps1
#     $env:PYTHON = "py -3.12"; .\setup.ps1     # force a specific interpreter
#
# Then:
#     .\.venv\Scripts\Activate.ps1
#     pytest tests                                   # test YOUR starter/ (red -> green)
#     $env:ORK_TARGET = "solution"; pytest tests     # run against the reference solution
$ErrorActionPreference = "Stop"

$ChapterDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ChapterDir
$ChapterName = Split-Path -Leaf $ChapterDir

# --- locate a suitable Python (OrchestraKit requires >= 3.12) ----------------------
function Resolve-PythonCmd {
    if ($env:PYTHON) { return $env:PYTHON }
    foreach ($cand in @("python3.13", "python3.12", "python3", "python")) {
        if (Get-Command $cand -ErrorAction SilentlyContinue) { return $cand }
    }
    if (Get-Command py -ErrorAction SilentlyContinue) { return "py -3" }
    return $null
}
$PyCmd = Resolve-PythonCmd
if (-not $PyCmd) {
    Write-Error "No Python interpreter found. Install Python 3.12+ from python.org and retry."
    exit 1
}
# A command like "py -3.12" carries launcher args; split it so we can call it with the & operator.
$PyTokens = $PyCmd -split '\s+'
$PyExe = $PyTokens[0]
$PyArgs = @()
if ($PyTokens.Length -gt 1) { $PyArgs = $PyTokens[1..($PyTokens.Length - 1)] }

# --- enforce >= 3.12 ---------------------------------------------------------------
& $PyExe @PyArgs -c "import sys; sys.exit(0 if sys.version_info[:2] >= (3, 12) else 1)"
if ($LASTEXITCODE -ne 0) {
    $ver = & $PyExe @PyArgs -c "import sys; print('%d.%d' % sys.version_info[:2])"
    Write-Error "$PyCmd is Python $ver, but this chapter needs Python 3.12 or newer. Re-run with: `$env:PYTHON='py -3.12'; .\setup.ps1"
    exit 1
}

Write-Host "==> $ChapterName"
$pyver = & $PyExe @PyArgs --version
Write-Host "==> Using $pyver ($PyCmd)"

# --- create (or reuse) the venv ----------------------------------------------------
if (-not (Test-Path ".venv")) {
    Write-Host "==> Creating virtual environment .venv"
    & $PyExe @PyArgs -m venv .venv
} else {
    Write-Host "==> Reusing existing .venv"
}
$VenvPy = ".\.venv\Scripts\python.exe"

# --- install dependencies ----------------------------------------------------------
Write-Host "==> Upgrading pip"
& $VenvPy -m pip install --upgrade pip | Out-Null
Write-Host "==> Installing chapter dependencies (requirements.txt)"
& $VenvPy -m pip install -r requirements.txt

Write-Host ""
Write-Host "Done. Next steps:"
Write-Host "    .\.venv\Scripts\Activate.ps1"
Write-Host "    pytest tests                                # test your starter/ (red -> green)"
Write-Host "    `$env:ORK_TARGET='solution'; pytest tests    # run against the reference solution"
