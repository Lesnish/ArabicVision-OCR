$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
docker compose config --quiet
if ($LASTEXITCODE -ne 0) { throw "Check Docker Desktop and compose.yaml" }
$current = docker compose images -q web
if ($current) {
    $known = docker image ls --quiet arabicvision-web:before-develop
    if (-not $known) {
        docker tag $current arabicvision-web:before-develop
        if ($LASTEXITCODE -ne 0) { throw "Could not preserve the previous image" }
    }
}
docker compose build web
if ($LASTEXITCODE -ne 0) { throw "Build failed. Previous containers have not been stopped." }
docker compose up -d --no-build --pull never
if ($LASTEXITCODE -ne 0) { throw "Cannot start containers" }
for ($i=0; $i -lt 60; $i++) {
    try {
        $r = Invoke-WebRequest -UseBasicParsing -Uri "http://localhost:8000/" -TimeoutSec 3
        if ($r.StatusCode -eq 200) { Start-Process "http://localhost:8000/"; exit 0 }
    } catch { Start-Sleep -Seconds 2 }
}
docker compose logs --tail 60 web
throw "Web server is not ready"
