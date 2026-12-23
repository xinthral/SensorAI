# Shared setup. Dot-source it: . "$PSScriptRoot\common.ps1"
$ErrorActionPreference = 'Stop'
$Repo = (Resolve-Path "$PSScriptRoot\..\..").Path

# Terminals opened before uv was installed don't have it on PATH yet.
$uvDir = Join-Path $env:USERPROFILE '.local\bin'
if (-not (Get-Command uv -ErrorAction SilentlyContinue) -and (Test-Path "$uvDir\uv.exe")) {
    $env:PATH = "$uvDir;$env:PATH"
}

# Runs a program in a folder and stops the script if it fails.
function Invoke-Step([string]$Folder, [string]$Program, [string[]]$Arguments) {
    Write-Host "==> $Program $($Arguments -join ' ')  [$Folder]"
    Push-Location $Folder
    try {
        & $Program @Arguments
        if ($LASTEXITCODE -ne 0) {
            Write-Host "FAILED with exit code $LASTEXITCODE"
            exit $LASTEXITCODE
        }
    } finally {
        Pop-Location
    }
}
