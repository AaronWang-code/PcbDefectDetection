$ErrorActionPreference = 'Stop'

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendDir = Join-Path $projectRoot 'backend'
$frontendDir = Join-Path $projectRoot 'frontend'
$python = Join-Path $backendDir '.venv\Scripts\python.exe'
$vite = Join-Path $frontendDir 'node_modules\vite\bin\vite.js'
$node = (Get-Command node -ErrorAction Stop).Source
$logDir = Join-Path $backendDir 'tmp'

if (-not (Test-Path -LiteralPath (Join-Path $backendDir '.env'))) {
    throw 'backend/.env is missing.'
}
if (-not (Test-Path -LiteralPath $python)) {
    throw 'backend/.venv is missing. Install backend/requirements-local.txt first.'
}
if (-not (Test-Path -LiteralPath $vite)) {
    throw 'frontend/node_modules is missing. Run npm ci in frontend first.'
}
foreach ($port in @(8888, 3000)) {
    if (Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue) {
        throw "Port $port is already in use."
    }
}

New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$backendProcess = Start-Process -FilePath $python `
    -ArgumentList @('-m', 'uvicorn', 'main:app', '--host', '127.0.0.1', '--port', '8888') `
    -WorkingDirectory $backendDir -WindowStyle Hidden `
    -RedirectStandardOutput (Join-Path $logDir 'backend.out.log') `
    -RedirectStandardError (Join-Path $logDir 'backend.err.log') -PassThru
$frontendProcess = Start-Process -FilePath $node `
    -ArgumentList @('node_modules/vite/bin/vite.js', '--host', '127.0.0.1', '--port', '3000') `
    -WorkingDirectory $frontendDir -WindowStyle Hidden `
    -RedirectStandardOutput (Join-Path $logDir 'frontend.out.log') `
    -RedirectStandardError (Join-Path $logDir 'frontend.err.log') -PassThru

@(
    @{ Name = 'backend'; Pid = $backendProcess.Id; StartedAt = $backendProcess.StartTime.ToUniversalTime().ToString('o') },
    @{ Name = 'frontend'; Pid = $frontendProcess.Id; StartedAt = $frontendProcess.StartTime.ToUniversalTime().ToString('o') }
) | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $logDir 'local-processes.json') -Encoding utf8

$ready = $false
for ($attempt = 0; $attempt -lt 20; $attempt++) {
    Start-Sleep -Seconds 1
    try {
        $api = Invoke-WebRequest -Uri 'http://127.0.0.1:8888/api/v1/health' -UseBasicParsing -TimeoutSec 2
        $web = Invoke-WebRequest -Uri 'http://127.0.0.1:3000/' -UseBasicParsing -TimeoutSec 2
        if ($api.StatusCode -eq 200 -and $web.StatusCode -eq 200) {
            $ready = $true
            break
        }
    } catch {
        if ($backendProcess.HasExited -or $frontendProcess.HasExited) { break }
    }
}
if (-not $ready) {
    & (Join-Path $projectRoot 'stop-local.ps1') | Out-Null
    throw "Local services did not become ready. Check logs in $logDir."
}

Write-Output 'Frontend: http://127.0.0.1:3000/'
Write-Output 'API docs: http://127.0.0.1:8888/docs'
Write-Output "Logs: $logDir"
