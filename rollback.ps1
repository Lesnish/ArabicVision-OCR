$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
docker image inspect arabicvision-web:before-develop | Out-Null
if ($LASTEXITCODE -ne 0) { throw "No recorded image. Use git switch main and rebuild." }
docker run --rm --entrypoint python arabicvision-web:before-develop -c "import backend.security"
if ($LASTEXITCODE -ne 0) { throw "Incompatible password format. See docs/security.md." }
docker tag arabicvision-web:before-develop arabicvision-web:latest
if ($LASTEXITCODE -ne 0) { throw "Cannot restore tag" }
docker compose up -d --no-build --pull never --force-recreate web
if ($LASTEXITCODE -ne 0) { throw "Check docker compose logs" }
