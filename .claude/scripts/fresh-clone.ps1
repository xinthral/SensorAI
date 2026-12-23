# Clones the committed state into an empty folder and runs the one documented
# command per project, both at the same time. Usage: fresh-clone.ps1 <new folder>
param([Parameter(Mandatory)][string]$Target)
. "$PSScriptRoot\common.ps1"
if (Test-Path $Target) {
    Write-Host "Target already exists: $Target"
    exit 1
}
Invoke-Step $Repo 'git' @('clone', '--quiet', $Repo, $Target)

$builds = @(
    @{ Name = 'mod'; Command = '.\gradlew.bat build --console=plain' },
    @{ Name = 'ml'; Command = 'uv run pytest -q' }
)
foreach ($b in $builds) {
    $b.Log = "$Target\$($b.Name).log"
    $b.Process = Start-Process cmd.exe -PassThru -NoNewWindow -WorkingDirectory "$Target\$($b.Name)" `
        -ArgumentList "/c $($b.Command) > `"$($b.Log)`" 2>&1"
    $null = $b.Process.Handle  # keeps the exit code readable after it ends
}

$failed = $false
foreach ($b in $builds) {
    $b.Process.WaitForExit()
    Write-Host "==> $($b.Name): $($b.Command) (exit code $($b.Process.ExitCode))"
    Get-Content $b.Log -Tail 15
    if ($b.Process.ExitCode -ne 0) { $failed = $true }
}
if ($failed) { exit 1 }
