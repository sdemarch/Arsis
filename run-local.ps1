[CmdletBinding()]
param(
    [ValidateRange(1, 65535)]
    [int]$BackendPort = 8000,
    [ValidateRange(1, 65535)]
    [int]$FrontendPort = 4200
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

# The database is PostgreSQL (profile .env.local or ARSIS_ENV_FILE), already migrated
# and provisioned: see docs/operations/sviluppo.md.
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
