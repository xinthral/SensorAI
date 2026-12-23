# Sprint 6 budget test.
# Usage: sprint6-budget.ps1 practice                         both practice tests, 3 seeds each
#        sprint6-budget.ps1 trial [-Games 4] [-Minutes 30]   trains C0 in real games
param(
    [Parameter(Mandatory)][ValidateSet('practice', 'trial')][string]$Mode,
    [int]$Games = 4,
    [double]$Minutes = 30
)
. "$PSScriptRoot\common.ps1"
Invoke-Step "$Repo\ml" 'uv' @('run', 'python', 'scripts/sprint6_budget.py', $Mode, '--games', "$Games", '--minutes', "$Minutes")
