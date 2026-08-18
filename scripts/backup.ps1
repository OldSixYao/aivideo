param(
  [string]$BackupRoot = ""
)

$ErrorActionPreference = "Stop"
$workspaceRoot = (Join-Path $PSScriptRoot "..") | Resolve-Path
if ([string]::IsNullOrWhiteSpace($BackupRoot)) {
  $BackupRoot = Join-Path $workspaceRoot "data\backups"
}
$BackupRoot = [System.IO.Path]::GetFullPath($BackupRoot)
New-Item -ItemType Directory -Force -Path $BackupRoot | Out-Null
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$dbFile = Join-Path $BackupRoot "aivideo-$stamp.sql"
$archiveFile = Join-Path $BackupRoot "assets-outputs-$stamp.zip"

docker compose exec -T postgres pg_dump -U aivideo -d aivideo | Out-File -Encoding utf8 $dbFile
Compress-Archive -Path (Join-Path $workspaceRoot "data\assets"), (Join-Path $workspaceRoot "data\outputs") -DestinationPath $archiveFile
Write-Host "Database backup: $dbFile"
Write-Host "Assets and outputs backup: $archiveFile"

