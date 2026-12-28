$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$logDir = Join-Path $root "logs"
$logFile = Join-Path $logDir "start-app.log"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
Set-Location $root

function Write-StartLog([string]$message) {
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    Add-Content -LiteralPath $logFile -Value "[$timestamp] $message" -Encoding UTF8
}

function Test-DockerReady {
    $previousErrorAction = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    & docker info *> $null
    $dockerExit = $LASTEXITCODE
    $ErrorActionPreference = $previousErrorAction
    return $dockerExit -eq 0
}

try {
    Write-StartLog "Starting single-store scheduler"
    if (-not (Test-DockerReady)) {
        $dockerDesktop = "C:\Program Files\Docker\Docker\Docker Desktop.exe"
        if (Test-Path -LiteralPath $dockerDesktop) {
            Start-Process -FilePath $dockerDesktop -WindowStyle Hidden
        }
        $dockerReady = $false
        for ($attempt = 0; $attempt -lt 60; $attempt++) {
            if (Test-DockerReady) {
                $dockerReady = $true
                break
            }
            Start-Sleep -Seconds 2
        }
        if (-not $dockerReady) {
            throw "Docker Desktop did not become ready"
        }
    }

    $previousErrorAction = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    & docker compose up -d --build db backend frontend *> (Join-Path $logDir "compose.log")
    $composeExit = $LASTEXITCODE
    $ErrorActionPreference = $previousErrorAction
    if ($composeExit -ne 0) {
        throw "docker compose failed"
    }

    $healthy = $false
    for ($attempt = 0; $attempt -lt 60; $attempt++) {
        try {
            $health = Invoke-RestMethod "http://localhost:8080/api/health"
            if ($health.status -eq "ok") {
                $healthy = $true
                break
            }
        } catch {
            Start-Sleep -Seconds 1
        }
    }
    if (-not $healthy) {
        throw "Application health check timed out"
    }

    Write-StartLog "Application is ready"
    Start-Process "http://localhost:8080"
} catch {
    Write-StartLog ("ERROR: " + $_.Exception.Message)
}
