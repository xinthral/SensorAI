# Sprint 7 budget test in real games.
# Usage: sprint7-budget.ps1 worlds                       20 new worlds in a row
#        sprint7-budget.ps1 run -Names g2-a -Seed 1      one training run; ask the owner first
#        sprint7-budget.ps1 scores -Names g2-a,g2-b      races, and scores on natural terrain
param(
    [Parameter(Mandatory)][ValidateSet('worlds', 'run', 'scores')][string]$Mode,
    [string]$Names = '',
    [int]$Seed = 0,
    [int]$Games = 4,
    [int]$Episodes = 100
)
. "$PSScriptRoot\common.ps1"
$list = @($Names -split ',' | Where-Object { $_ })
Invoke-Step "$Repo\ml" 'uv' (@('run', 'python', 'scripts/sprint7_budget.py', $Mode) + $list + @('--seed', "$Seed", '--games', "$Games", '--episodes', "$Episodes"))
