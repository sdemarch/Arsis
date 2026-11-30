[CmdletBinding()]
param(
    [ValidateSet("development", "runtime")]
    [string]$Mode = "development",
    [ValidateRange(1, 65535)]
    [int]$BackendPort = 8000,
    [ValidateRange(1, 65535)]
    [int]$FrontendPort = 4200,
    [ValidateRange(1, 65535)]
    [int]$RuntimePort = 8765
)

# Windows counterpart of run-local.sh. It permits selecting free ports without
# changing frontend/proxy.conf.json, which keeps local Arsis isolated from other projects.
$ErrorActionPreference = "Stop"
$projectRoot = $PSScriptRoot

function Test-PortInUse {
    param([int]$Port)
    $client = [System.Net.Sockets.TcpClient]::new()
    try {
        $client.Connect("127.0.0.1", $Port)
        return $true
    }
    catch {
        return $false
    }
    finally {
        $client.Dispose()
    }
}

function Require-Command {
    param([string]$Name)
    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
        throw "Comando richiesto non trovato: $Name"
    }
}

Require-Command "py"
Require-Command "npm.cmd"

if (-not (Test-Path (Join-Path $projectRoot "data\arsis.db"))) {
    throw "Database assente. Inizializzarlo prima con: .\scripts\init-db.ps1"
}

if ($Mode -eq "runtime") {
    if (Test-PortInUse $RuntimePort) { throw "La porta runtime $RuntimePort è già in uso." }
    Push-Location (Join-Path $projectRoot "frontend")
    try { & npm.cmd run build; if ($LASTEXITCODE -ne 0) { throw "Build frontend non riuscita." } }
    finally { Pop-Location }
    Push-Location (Join-Path $projectRoot "backend")
    try { & py -3.14 -m arsis.local_runtime --port $RuntimePort }
    finally { Pop-Location }
    exit $LASTEXITCODE
}

if (Test-PortInUse $BackendPort) { throw "La porta backend $BackendPort è già in uso." }
if (Test-PortInUse $FrontendPort) { throw "La porta frontend $FrontendPort è già in uso." }

$proxyFile = Join-Path ([System.IO.Path]::GetTempPath()) "arsis-proxy-$PID.json"
@{
    "/api" = @{ target = "http://127.0.0.1:$BackendPort"; secure = $false }
    "/health" = @{ target = "http://127.0.0.1:$BackendPort"; secure = $false }
} | ConvertTo-Json -Depth 3 | Set-Content -LiteralPath $proxyFile -Encoding utf8

$backend = Start-Process -FilePath py -ArgumentList @("-3.14", "-m", "uvicorn", "arsis.main:app", "--reload", "--port", $BackendPort) -WorkingDirectory (Join-Path $projectRoot "backend") -NoNewWindow -PassThru
$frontend = Start-Process -FilePath npm.cmd -ArgumentList @("start", "--", "--port", $FrontendPort, "--proxy-config", $proxyFile) -WorkingDirectory (Join-Path $projectRoot "frontend") -NoNewWindow -PassThru

Write-Host "Arsis: http://127.0.0.1:$FrontendPort" -ForegroundColor Green
try {
    Wait-Process -Id $backend.Id, $frontend.Id
}
finally {
    foreach ($process in @($backend, $frontend)) {
        if (-not $process.HasExited) { Stop-Process -Id $process.Id -Force }
    }
    Remove-Item -LiteralPath $proxyFile -Force -ErrorAction SilentlyContinue
}
