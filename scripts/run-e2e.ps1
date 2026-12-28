$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root

docker compose up -d --build db backend frontend
$healthy = $false
for ($attempt = 0; $attempt -lt 30; $attempt++) {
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
    throw "Application is not healthy before E2E"
}

$env:E2E_PASSWORD = "E2eStrongPass123!"
$env:E2E_BASE_URL = "http://localhost:8080"
$env:E2E_USE_SYSTEM_CHROME = "true"

Push-Location (Join-Path $root "e2e")
try {
    if (-not (Test-Path "node_modules")) {
        npm install --no-audit --no-fund
        if ($LASTEXITCODE -ne 0) { throw "Failed to install E2E dependencies" }
    }
    npm test
    if ($LASTEXITCODE -ne 0) { throw "E2E tests failed" }
} finally {
    Pop-Location
}
