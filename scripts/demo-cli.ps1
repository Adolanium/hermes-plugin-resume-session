# Real Hermes CLI demo for hermes-plugin-resume-session.
# Uses your installed `hermes` binary. Pass a project that has Claude sessions.
#
#   pwsh scripts/demo-cli.ps1
#   pwsh scripts/demo-cli.ps1 -Project C:\Developer\Projects\agdb
#   pwsh scripts/demo-cli.ps1 -Source codex

param(
    [string]$Project = (Get-Location).Path,
    [ValidateSet("claude", "codex", "cursor")]
    [string]$Source = "claude",
    [string]$Hermes = ""
)

$ErrorActionPreference = "Stop"

if (-not $Hermes) {
    $cmd = Get-Command hermes -ErrorAction SilentlyContinue
    if ($cmd) {
        $Hermes = $cmd.Source
    } else {
        $fallback = Join-Path $env:LOCALAPPDATA "hermes\hermes-agent\venv\Scripts\hermes.exe"
        if (Test-Path $fallback) { $Hermes = $fallback }
    }
}
if (-not $Hermes -or -not (Test-Path $Hermes)) {
    Write-Error "hermes CLI not found. Install Hermes or pass -Hermes path\to\hermes.exe"
}

$Project = (Resolve-Path $Project).Path
Write-Host ""
Write-Host "=== hermes-plugin-resume-session CLI demo ===" -ForegroundColor Cyan
Write-Host "hermes : $Hermes"
Write-Host "project: $Project"
Write-Host "source : $Source"
Write-Host ""

function Step([string]$Title, [scriptblock]$Block) {
    Write-Host "PS $Project> $Title" -ForegroundColor Green
    & $Block
    Write-Host ""
}

Push-Location $Project
try {
    Step "hermes resume-session doctor" {
        & $Hermes resume-session doctor
    }
    Step "hermes resume-session list $Source --cwd ." {
        & $Hermes resume-session list $Source --cwd $Project
    }
    Step "hermes resume-session show $Source latest --cwd . --compact" {
        & $Hermes resume-session show $Source latest --cwd $Project --compact
    }
} finally {
    Pop-Location
}

Write-Host "Done. Agent chat uses the same compact card via resume_${Source}_show." -ForegroundColor Cyan
