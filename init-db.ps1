$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$folder = Join-Path $PSScriptRoot '.av-private'
$path = Join-Path $folder 'postgres'
if (-not (Test-Path -LiteralPath $folder)) {
    New-Item -ItemType Directory -Path $folder -ErrorAction Stop | Out-Null
    if ($env:OS -eq 'Windows_NT') {
        $sid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
        icacls $folder /inheritance:r /grant:r "*$($sid):(OI)(CI)F" | Out-Null
        if ($LASTEXITCODE -ne 0) { throw 'Cannot restrict access to the private folder.' }
    } else {
        chmod 700 $folder
        if ($LASTEXITCODE -ne 0) { throw 'Cannot protect the private folder.' }
    }
}
if (-not (Test-Path -LiteralPath $path)) {
    $bytes = New-Object byte[] 32
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    $key = [BitConverter]::ToString($bytes).Replace('-', '').ToLowerInvariant()
    $stream = [IO.File]::Open($path, 'CreateNew', 'Write', 'None')
    try { $stream.Write([Text.Encoding]::ASCII.GetBytes($key), 0, 64) } finally { $stream.Dispose() }
}
if ([IO.File]::ReadAllText($path) -cnotmatch '\A[0-9a-f]{64}\z') {
    throw 'Invalid secret file. Restore your original .av-private/postgres.'
}
