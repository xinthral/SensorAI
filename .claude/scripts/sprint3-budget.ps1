# Sprint 3 budget test on normal terrain with mobs.
# Usage: sprint3-budget.ps1 sweep                          compare 1 to 8 games (about 2 minutes)
#        sprint3-budget.ps1 soak [-Games 4] [-Minutes 60]  long run
param(
    [Parameter(Mandatory)][ValidateSet('sweep', 'soak')][string]$Mode,
    [int]$Games = 4,
    [double]$Minutes = 60
)
. "$PSScriptRoot\common.ps1"
Invoke-Step "$Repo\ml" 'uv' @('run', 'python', 'scripts/sprint3_budget.py', $Mode, '--games', "$Games", '--minutes', "$Minutes")
