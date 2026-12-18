$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
docker compose ps
docker compose exec -T web python -c "import urllib.request as u;print('HTTP',u.urlopen('http://127.0.0.1:8000/').status)"
if ($LASTEXITCODE -ne 0) { throw 'Web not ready' }
docker compose exec -T db psql -U postgres -d vision -c "select extname from pg_extension where extname in ('pg_trgm','fuzzystrmatch'); select count(*) as dictionary_size from dictionary;"
if ($LASTEXITCODE -ne 0) { throw 'Database not ready' }
docker compose exec -T web python -m backend.ocr.smoke
if ($LASTEXITCODE -ne 0) { throw 'OCR failed' }
