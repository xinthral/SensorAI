# Sprint 2 budget test: opens two real games, measures them, closes them.
# Usage: sprint2-budget.ps1 [-Steps 10000]
param([int]$Steps = 10000)
. "$PSScriptRoot\common.ps1"
Invoke-Step "$Repo\ml" 'uv' @('run', 'python', 'scripts/sprint2_budget.py', '--steps', "$Steps")
