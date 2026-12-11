# Start the vibekgl dev install (page + function) on https://vibekgl.dev.workpeg.com
#
#   .\dev.ps1            -> page + function if WORKPEG_PK is set, else page only
#   .\dev.ps1 -UiOnly    -> workpeg ui serve ui/ --fake-cloud     (page only)
#
# workpeg finds mkcert with a plain PATH lookup, so any install works
# (winget, choco or scoop). This script reloads PATH from the registry first,
# so a tool installed after this terminal was opened is still found.
param([switch]$UiOnly)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

$env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' +
            [Environment]::GetEnvironmentVariable('Path', 'User')

if (-not (Get-Command mkcert -ErrorAction SilentlyContinue)) {
    throw "mkcert not found on PATH. Install it with: winget install FiloSottile.mkcert"
}

# mkcert's local CA must be trusted once, or the browser warns about the certificate.
if (-not (Test-Path (Join-Path (mkcert -CAROOT) 'rootCA.pem'))) {
    Write-Host "Installing mkcert's local CA (Windows will ask you to confirm)..."
    mkcert -install
}

if (Get-NetTCPConnection -LocalPort 443 -State Listen -ErrorAction SilentlyContinue) {
    throw "Port 443 is in use. --fake-cloud needs it; stop whatever is listening there."
}

if (-not (Test-Path 'ui\public\mapbox.json')) {
    Write-Warning "ui\public\mapbox.json is missing: copy ui\mapbox.example.json there and add your pk. token."
}

# The first start writes "127.0.0.1 vibekgl.dev.workpeg.com" into the hosts
# file, which on Windows needs an Administrator terminal.
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)
$hosts = Get-Content "$env:SystemRoot\System32\drivers\etc\hosts" -ErrorAction SilentlyContinue
if (-not $isAdmin -and -not ($hosts -match 'vibekgl\.dev\.workpeg\.com')) {
    Write-Warning "First run: open PowerShell as Administrator so workpeg can add vibekgl.dev.workpeg.com to the hosts file."
}

. .\.venv\Scripts\Activate.ps1

# Load KEY=VALUE pairs from .env (this folder first, then the repo root) into
# the process environment, so WORKPEG_PK is picked up without typing it.
# Values are never printed. A variable already set in the terminal wins.
foreach ($envFile in @((Join-Path $PSScriptRoot '.env'), (Join-Path (Split-Path $PSScriptRoot -Parent) '.env'))) {
    if (-not (Test-Path $envFile)) { continue }
    foreach ($line in Get-Content -LiteralPath $envFile -Encoding UTF8) {
        $line = $line.Trim()
        if ($line -eq '' -or $line.StartsWith('#')) { continue }
        $line = $line -replace '^(export\s+|\$env:)', ''
        $eq = $line.IndexOf('=')
        if ($eq -lt 1) { continue }
        $name = $line.Substring(0, $eq).Trim()
        $value = $line.Substring($eq + 1).Trim()
        if ($value.Length -ge 2 -and (($value[0] -eq '"' -and $value[-1] -eq '"') -or ($value[0] -eq "'" -and $value[-1] -eq "'"))) {
            $value = $value.Substring(1, $value.Length - 2)
        }
        if (-not [Environment]::GetEnvironmentVariable($name, 'Process')) {
            [Environment]::SetEnvironmentVariable($name, $value, 'Process')
        }
    }
}
if ($env:WORKPEG_PK) { Write-Host "WORKPEG_PK loaded from .env." }

# The page needs no key. WORKPEG_PK (peg page > "API & SDK" > "Generate token"
# on developers.workpeg.com, available once the peg is approved) is only for
# running the function locally. Without it, serve the page alone.
if ($UiOnly -or -not $env:WORKPEG_PK) {
    if (-not $UiOnly) {
        Write-Host "WORKPEG_PK not set: serving the page only (no local function). Set it to run the function too."
    }
    workpeg ui serve ui/ --fake-cloud
} else {
    workpeg project serve . --fake-cloud
}
