param([ValidateSet("smoke","full","adapt","v3")][string]$Mode = "smoke")
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if ($Mode -eq "v3") {
    docker info --format '{{.ServerVersion}}'
    if ($LASTEXITCODE -ne 0) { throw 'Start Docker Desktop first.' }
    if (!(Test-Path 'artifacts/adapt/best_accuracy.pdparams')) { throw 'Missing V2 checkpoint.' }
    if (Test-Path 'artifacts/v3') {
        if (Get-ChildItem 'artifacts/v3' -Force) { throw 'V3 output already exists. No files replaced.' }
    }
    foreach ($set in @('large','adapt')) {
        foreach ($part in @('train','val','test')) {
            if (!(Test-Path "data/$set/$part.txt")) { throw "Missing data/$set/$part.txt" }
        }
    }
}
docker build -t arabicvision-training -f Dockerfile.train .
if ($LASTEXITCODE -ne 0) { throw "Training image build failed" }
New-Item -ItemType Directory -Force -Path data, artifacts | Out-Null
$runOptions = @()
if ($Mode -eq "v3") { $runOptions = @("--name","arabicvision-training-v3") }
docker run --rm @runOptions --gpus all --shm-size=1g -v "${PSScriptRoot}/data:/work/data" -v "${PSScriptRoot}/artifacts:/work/artifacts" arabicvision-training $Mode
if ($LASTEXITCODE -ne 0) { throw "Training failed. Check the last messages." }
