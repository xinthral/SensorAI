# Keeps Windows from going to sleep while a training run or budget test is going, then ends.
# It changes no power settings: Windows forgets the request as soon as this script stops.
# The screen may still turn off. Choosing Sleep yourself, or a Windows Update restart, still works.
# Usage: keep-awake.ps1 [-GraceMinutes 3]   how long to wait for a run to start, or for the next one
param([double]$GraceMinutes = 3)

$pattern = 'sprint\d+_budget\.py|sensorai\.train'
Add-Type -Namespace SensorAI -Name Power -MemberDefinition @'
[DllImport("kernel32.dll", SetLastError = true)]
public static extern uint SetThreadExecutionState(uint flags);
'@
$continuous = [uint32]2147483648   # ES_CONTINUOUS
$system = [uint32]1                # ES_SYSTEM_REQUIRED

if ([SensorAI.Power]::SetThreadExecutionState($continuous -bor $system) -eq 0) {
    Write-Output 'Windows refused the request to stay awake'
    exit 1
}
Write-Output "$(Get-Date -Format T) keeping the PC awake"
try {
    $lastSeen = Get-Date
    while (((Get-Date) - $lastSeen).TotalMinutes -lt $GraceMinutes) {
        $running = Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" |
            Where-Object { $_.CommandLine -match $pattern }
        if ($running) { $lastSeen = Get-Date }
        Start-Sleep -Seconds 30
    }
} finally {
    [void][SensorAI.Power]::SetThreadExecutionState($continuous)
    Write-Output "$(Get-Date -Format T) nothing is running any more; the PC may sleep again"
}
