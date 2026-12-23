# Sprint 8 budget test in real games.
# Usage: sprint8-budget.ps1 craft                       a scripted player turns logs into a pickaxe
#        sprint8-budget.ps1 run -Name s8-check -Seed 1  one training run; ask the owner first
param(
    [Parameter(Mandatory)][ValidateSet('craft', 'run')][string]$Mode,
    [string]$Name = '',
    [int]$Seed = 1,
    [int]$Games = 4,
    [int]$Episodes = 100
)
. "$PSScriptRoot\common.ps1"
$names = @($Name | Where-Object { $_ })
Invoke-Step "$Repo\ml" 'uv' (@('run', 'python', 'scripts/sprint8_budget.py', $Mode) + $names + @('--seed', "$Seed", '--games', "$Games", '--episodes', "$Episodes"))
