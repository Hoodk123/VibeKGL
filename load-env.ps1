# Loads KEY=VALUE lines from .env into this PowerShell session only.
# Usage (dot-source it so the variables stay in your terminal):  . .\load-env.ps1
$envFile = Join-Path $PSScriptRoot ".env"
if (-not (Test-Path $envFile)) { Write-Host "No .env found. Copy .env.example to .env first."; return }
Get-Content $envFile | ForEach-Object {
    $line = $_.Trim()
    if ($line -eq "" -or $line.StartsWith("#")) { return }
    $name, $value = $line -split "=", 2
    if ($value) { Set-Item -Path "Env:$($name.Trim())" -Value $value.Trim(); Write-Host "Loaded $($name.Trim())" }
}
