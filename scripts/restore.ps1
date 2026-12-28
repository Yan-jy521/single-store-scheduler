param(
    [Parameter(Mandatory = $true)]
    [string]$BackupFile,
    [switch]$ConfirmRestore
)

$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root

if (-not $ConfirmRestore) {
    throw "Restore replaces the current database. Re-run with -ConfirmRestore after verifying the backup file."
}
if (-not (Test-Path -LiteralPath $BackupFile -PathType Leaf)) {
    throw "Backup file does not exist"
}
$resolved = (Resolve-Path -LiteralPath $BackupFile).Path
$remote = "/tmp/scheduler-restore.sql"

docker compose cp $resolved "db:$remote" | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Failed to copy backup into container" }

docker compose stop backend frontend | Out-Null
$restoreExit = 1
$startupExit = 1
try {
    docker compose exec -T db sh -c 'MYSQL_PWD="$MYSQL_PASSWORD" mysql -u"$MYSQL_USER" "$MYSQL_DATABASE" < /tmp/scheduler-restore.sql'
    $restoreExit = $LASTEXITCODE
} finally {
    docker compose exec -T db rm -f $remote | Out-Null
    docker compose up -d backend frontend | Out-Null
    $startupExit = $LASTEXITCODE
}
if ($restoreExit -ne 0) { throw "mysql restore failed" }
if ($startupExit -ne 0) { throw "Application restart after restore failed" }

Write-Output "Restore completed from $resolved"
