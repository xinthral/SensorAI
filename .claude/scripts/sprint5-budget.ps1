# Sprint 5 budget test in real games. check-ml.ps1 covers reward exploits and hidden information.
# Usage: sprint5-budget.ps1 events                          every event is reported once
#        sprint5-budget.ps1 baselines [-Episodes 100]       scores for the agent to beat
#        sprint5-budget.ps1 soak [-Games 4] [-Minutes 60]   speed, memory and stability
param(
    [Parameter(Mandatory)][ValidateSet('events', 'baselines', 'soak')][string]$Mode,
    [int]$Games = 4,
    [double]$Minutes = 60,
    [int]$Episodes = 100
)
. "$PSScriptRoot\common.ps1"
Invoke-Step "$Repo\ml" 'uv' @('run', 'python', 'scripts/sprint5_budget.py', $Mode, '--games', "$Games", '--minutes', "$Minutes", '--episodes', "$Episodes")
