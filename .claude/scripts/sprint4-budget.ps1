# Sprint 4 budget test in real games. launch-test.ps1 checks for hidden blocks.
# Usage: sprint4-budget.ps1 lesson                          resets and the scripted lumberjack
#        sprint4-budget.ps1 speed [-Games 4] [-Minutes 5]   sensing time, speed and deaths
param(
    [Parameter(Mandatory)][ValidateSet('lesson', 'speed')][string]$Mode,
    [int]$Games = 4,
    [double]$Minutes = 5
)
. "$PSScriptRoot\common.ps1"
Invoke-Step "$Repo\ml" 'uv' @('run', 'python', 'scripts/sprint4_budget.py', $Mode, '--games', "$Games", '--minutes', "$Minutes")
