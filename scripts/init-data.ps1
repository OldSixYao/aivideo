$ErrorActionPreference = "Stop"

$dataRoot = (Join-Path $PSScriptRoot "..\data") | Resolve-Path
$directories = @(
  "postgres", "redis", "assets\original", "assets\processed", "assets\generated",
  "outputs\preview", "outputs\final", "backups", "logs", "secrets"
)

foreach ($relativePath in $directories) {
  $target = Join-Path $dataRoot $relativePath
  New-Item -ItemType Directory -Force -Path $target | Out-Null
}

Write-Host "Data directories ready under $dataRoot"

