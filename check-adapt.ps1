param([switch]$Offline,[switch]$V3)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
docker info --format '{{.ServerVersion}}'
if ($LASTEXITCODE -ne 0) { throw 'Start Docker Desktop and wait for Engine running.' }
$running = docker ps --filter 'ancestor=arabicvision-training' --format '{{.ID}}'
if ($LASTEXITCODE -ne 0) { throw 'Cannot inspect Docker containers.' }
if ($running) { throw 'Training is running. Wait for export to finish.' }
$models = @('paddle','adapt')
if ($V3) { $models += 'v3' }
foreach ($model in $models) {
    foreach ($extension in @('json','yml','pdiparams')) {
        $file = "artifacts/$model/export/inference.$extension"
        if (!(Test-Path -LiteralPath $file -PathType Leaf) -or (Get-Item -LiteralPath $file).Length -eq 0) {
            throw "Missing or empty export file $file. Do not start another training run."
        }
    }
}
foreach ($split in @('large','adapt')) {
    if (!(Test-Path "data/$split/test.txt")) { throw "Missing data/$split/test.txt" }
}
docker compose build web
if ($LASTEXITCODE -ne 0) { throw 'Could not build the evaluation image.' }
$sets = @('adapt','large')
if (!$Offline) { $sets += @('scans','extra','body') }
docker compose run --rm --no-deps -T web python -u -m experiments.compare_adapt --models @models --splits @sets
if ($LASTEXITCODE -ne 0) { throw 'Evaluation incomplete. Check the last messages and partial JSON in artifacts.' }
Get-ChildItem .\artifacts\comparison-*.json | Sort-Object LastWriteTime -Descending | Select-Object -First 1 -ExpandProperty FullName
