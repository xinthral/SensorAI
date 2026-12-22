# Lints and tests the Python project, as CI does.
. "$PSScriptRoot\common.ps1"
$ml = "$Repo\ml"
Invoke-Step $ml 'uv' @('sync', '--locked')
Invoke-Step $ml 'uv' @('run', 'ruff', 'check')
Invoke-Step $ml 'uv' @('run', 'ruff', 'format', '--check')
Invoke-Step $ml 'uv' @('run', 'pytest', '-q')
