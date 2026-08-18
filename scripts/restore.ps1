param(
  [Parameter(Mandatory = $true)][string]$DatabaseBackup,
  [string]$AssetsArchive = ""
)

$ErrorActionPreference = "Stop"
$workspaceRoot = (Join-Path $PSScriptRoot "..") | Resolve-Path
$databasePath = [System.IO.Path]::GetFullPath($DatabaseBackup)
if (-not (Test-Path -LiteralPath $databasePath -PathType Leaf)) { throw "Database backup does not exist: $databasePath" }

Write-Warning "This replaces database contents in the configured local PostgreSQL service."
$confirmation = Read-Host "Type RESTORE to continue"
if ($confirmation -cne "RESTORE") { throw "Restore cancelled" }

Get-Content -Raw -LiteralPath $databasePath | docker compose exec -T postgres psql -U aivideo -d aivideo
if (-not [string]::IsNullOrWhiteSpace($AssetsArchive)) {
  $archivePath = [System.IO.Path]::GetFullPath($AssetsArchive)
  if (-not (Test-Path -LiteralPath $archivePath -PathType Leaf)) { throw "Assets archive does not exist: $archivePath" }
  Expand-Archive -LiteralPath $archivePath -DestinationPath (Join-Path $workspaceRoot "data") -Force
}

Write-Host "Restore completed. Run: docker compose exec api alembic upgrade head"

