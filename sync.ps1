param(
    [string]$Branch = "feature/boom-strategy"
)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot

$current = git -C $root rev-parse --abbrev-ref HEAD
if ($current -ne $Branch) {
    Write-Host "[sync] branch atual e $current - esperado $Branch" -ForegroundColor Red
    exit 1
}

git -C $root pull origin $Branch
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

git -C $root push origin $Branch
exit $LASTEXITCODE
