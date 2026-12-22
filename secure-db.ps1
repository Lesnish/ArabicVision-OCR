param([switch]$RotateExisting)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
& .\init-db.ps1
docker compose up -d --wait --wait-timeout 90 db
if ($LASTEXITCODE -ne 0) { throw 'PostgreSQL is not ready.' }
docker compose exec -T db sh /opt/av-credentials.sh check
if ($LASTEXITCODE -eq 0) { return }
if (-not $RotateExisting) {
    throw 'Database credentials differ. See docs/security.md before running Update-Security.cmd.'
}
$backup = '.av-private/vision-' + [Guid]::NewGuid().ToString('N') + '.dump'
docker compose exec -T db sh /opt/av-credentials.sh backup
if ($LASTEXITCODE -ne 0) { throw 'Cannot make a backup. Password unchanged.' }
docker compose cp db:/tmp/av-before-rotation.dump $backup
if ($LASTEXITCODE -ne 0 -or (Get-Item $backup).Length -lt 5) { throw 'Failed to save backup. Password unchanged.' }
Write-Host "Database backup saved to $backup"
docker compose exec -T db sh /opt/av-credentials.sh rotate
if ($LASTEXITCODE -ne 0) { throw 'Check the database connection. Preserve the secret and backup.' }
