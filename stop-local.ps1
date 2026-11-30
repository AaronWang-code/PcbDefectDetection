$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$pidFile = Join-Path $projectRoot 'backend\tmp\local-processes.json'
if (-not (Test-Path -LiteralPath $pidFile)) {
    Write-Output 'No local process record found.'
    return
}

$entries = Get-Content -LiteralPath $pidFile -Raw | ConvertFrom-Json
foreach ($entry in $entries) {
    $process = Get-Process -Id $entry.Pid -ErrorAction SilentlyContinue
    if (-not $process) { continue }
    $recorded = [datetime]$entry.StartedAt
    $recorded = $recorded.ToUniversalTime()
    $actual = $process.StartTime.ToUniversalTime()
    if ([Math]::Abs(($actual - $recorded).TotalSeconds) -le 2) {
        & taskkill.exe /PID $entry.Pid /T /F | Out-Null
        if ($LASTEXITCODE -ne 0) {
            throw "Could not stop $($entry.Name) (PID $($entry.Pid))."
        }
        Write-Output "Stopped $($entry.Name) (PID $($entry.Pid))."
    }
}
Remove-Item -LiteralPath $pidFile -Force
