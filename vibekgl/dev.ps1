# Start the vibekgl dev install (page + function) on https://vibekgl.dev.workpeg.com
#
#   .\dev.ps1               -> workpeg ui serve ui/ --fake-cloud   (page only)
#   .\dev.ps1 -WithFunction -> workpeg project serve . --fake-cloud (page + function)
#
# -WithFunction needs WORKPEG_PK (loaded from .env below). On Windows the
# workpeg SDK (0.176.0) cannot run it: it re-launches itself with os.execve,
# which on Windows splits its "python -c" code at the first space and fails
# with "SyntaxError: invalid syntax" on "import". Run -WithFunction from WSL
# or macOS/Linux until the SDK fixes that. The page itself needs no key.
#
# workpeg finds mkcert with a plain PATH lookup, so any install works
# (winget, choco or scoop). This script reloads PATH from the registry first,
# so a tool installed after this terminal was opened is still found.
param([switch]$WithFunction, [switch]$UiOnly)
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
# on developers.workpeg.com) is only for running the function locally.
$onWindows = [System.Environment]::OSVersion.Platform -eq 'Win32NT'
if ($WithFunction -and -not $env:WORKPEG_PK) {
    throw "-WithFunction needs WORKPEG_PK: add it to .env or set it in this terminal."
}
if ($WithFunction -and $onWindows) {
    throw ("-WithFunction does not work on Windows with this workpeg SDK " +
           "(its os.execve re-launch breaks 'python -c'). Run it from WSL, " +
           "or run .\dev.ps1 for the page only.")
}
if ($WithFunction) {
    workpeg project serve . --fake-cloud
} else {
    Write-Host "Serving the page only. Use -WithFunction (outside Windows) to run the function too."
    workpeg ui serve ui/ --fake-cloud
}
