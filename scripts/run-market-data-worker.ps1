<#
.SYNOPSIS
    Run the Quant AI Phase 2 DhanHQ v2 Market Data WebSocket worker locally on Windows.
.DESCRIPTION
    Points at your local or Render PostgreSQL database (DATABASE_URL) and decrypts
    the owner's 24-hour DhanHQ token using QUANT_VAULT_MASTER_KEY.
    Never hardcode credentials in this script.
.EXAMPLE
    $env:DATABASE_URL = "postgresql://...?sslmode=require"
    $env:QUANT_VAULT_MASTER_KEY = "<your-render-vault-master-key>"
    .\scripts\run-market-data-worker.ps1 -Check
    .\scripts\run-market-data-worker.ps1
#>
param(
    [switch]$Check
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$PythonExe = Join-Path $RepoRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $PythonExe)) {
    Write-Error "Python virtualenv not found at $PythonExe."
}

$env:PYTHONPATH = @(
    (Join-Path $RepoRoot "apps\api\src"),
    (Join-Path $RepoRoot "packages\quant-core\src"),
    (Join-Path $RepoRoot "packages\broker-dhan\src"),
    (Join-Path $RepoRoot "packages\ai-runtime\src")
) -join ";"

$WorkerArgs = @((Join-Path $RepoRoot "workers\market-data\main.py"))
if ($Check) {
    $WorkerArgs += "--check"
}

& $PythonExe @WorkerArgs
