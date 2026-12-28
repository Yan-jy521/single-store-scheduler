$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root

docker compose config --quiet
docker compose up -d --build db backend

docker compose run --rm backend pytest -q
if ($LASTEXITCODE -ne 0) { throw "Backend tests failed" }

Push-Location (Join-Path $root "frontend")
try {
    npm run test:unit -- --run
    if ($LASTEXITCODE -ne 0) { throw "Frontend unit tests failed" }
    npm run build
    if ($LASTEXITCODE -ne 0) { throw "Frontend build failed" }
} finally {
    Pop-Location
}

docker compose up -d --build frontend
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
if (-not $healthy) { throw "Health check failed" }

$testPassword = "E2eStrongPass123!"
$env:E2E_PASSWORD = $testPassword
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

$logs = (& docker compose logs --no-color backend frontend | Out-String)
$secrets = @($testPassword, "7419", "8520")
foreach ($secret in $secrets) {
    if ($logs.Contains($secret)) {
        throw "Sensitive request data was found in service logs"
    }
}
if ($logs -match "/availability/[A-Za-z0-9_-]{20,}|/s/[A-Za-z0-9_-]{20,}") {
    throw "A public token was found in service logs"
}

$backupFile = (& powershell -ExecutionPolicy Bypass -NoProfile -File (Join-Path $PSScriptRoot "backup.ps1") | Select-Object -Last 1).Trim()
if (-not (Test-Path -LiteralPath $backupFile -PathType Leaf)) {
    throw "Backup file was not created"
}
if ((Get-Item -LiteralPath $backupFile).Length -le 0) {
    throw "Backup file is empty"
}

Write-Host "Verification passed"
