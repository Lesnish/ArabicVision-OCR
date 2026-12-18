$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    docker compose cp ./sql_demo.sql db:/tmp/arabicvision-demo.sql
    if ($LASTEXITCODE -ne 0) { throw 'Start the database with start.ps1 first' }
    docker compose exec -T db psql -X -v ON_ERROR_STOP=1 -U postgres -d vision -f /tmp/arabicvision-demo.sql
    if ($LASTEXITCODE -ne 0) { throw 'Check that web has initialized the dictionary' }
} finally {
    Pop-Location
}
