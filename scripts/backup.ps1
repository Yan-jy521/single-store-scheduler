$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root

$timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$backupDir = Join-Path $root "backups"
New-Item -ItemType Directory -Force -Path $backupDir | Out-Null
$target = Join-Path $backupDir "scheduler-$timestamp.sql"
$remote = "/tmp/scheduler-backup.sql"

docker compose exec -T db sh -c 'MYSQL_PWD="$MYSQL_PASSWORD" mysqldump -u"$MYSQL_USER" --single-transaction --no-tablespaces --routines --triggers "$MYSQL_DATABASE" > /tmp/scheduler-backup.sql'
if ($LASTEXITCODE -ne 0) { throw "mysqldump failed" }

docker compose cp "db:$remote" $target | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Failed to copy backup from container" }
docker compose exec -T db rm -f $remote | Out-Null

if ((Get-Item -LiteralPath $target).Length -le 0) {
    throw "Backup file is empty"
}
Write-Output $target
