<#
.SYNOPSIS
  Sobe o painel de controle do Quan5 (frontend buildado + FastAPI em :8000).

.USAGE
  .\start_dashboard.ps1            # builda se preciso e inicia o servidor
  .\start_dashboard.ps1 -ForceBuild
  .\start_dashboard.ps1 -NoBuild   # serve so o backend (usa Dashboard/dist atual)

.DESCRIPTION
  1) Faz `npm run build` em Dashboard/ quando o dist/ nao existe ou esta
     mais antigo que as fontes (src/**, index.html, configs).
  2) Inicia o uvicorn com cwd=PythonAI:
       .venv\Scripts\python.exe -m uvicorn api.app:app --host 127.0.0.1 --port 8000
     O FastAPI serve Dashboard/dist em http://127.0.0.1:8000
#>
[CmdletBinding()]
param(
    [switch]$ForceBuild,
    [switch]$NoBuild
)

$ErrorActionPreference = 'Stop'
$Root = $PSScriptRoot
if (-not $Root) { $Root = (Get-Location).Path }

$DashDir = Join-Path $Root 'Dashboard'
$DistDir = Join-Path $DashDir 'dist'
$PyDir   = Join-Path $Root 'PythonAI'
$Python  = Join-Path $PyDir '.venv\Scripts\python.exe'
$CfgPath = Join-Path $Root 'Config\dashboard_config.json'

function Write-Step([string]$msg) { Write-Host "[dashboard] $msg" -ForegroundColor Cyan }

# ----------------------------------------------------------------------
# 0) preflight
# ----------------------------------------------------------------------
if (-not (Test-Path $Python)) {
    Write-Host "[dashboard] ERRO: venv nao encontrado em $Python" -ForegroundColor Red
    exit 1
}
if (-not (Test-Path (Join-Path $DashDir 'package.json'))) {
    Write-Host "[dashboard] ERRO: Dashboard/package.json nao encontrado" -ForegroundColor Red
    exit 1
}

$port = 8000
$hostAddr = '127.0.0.1'
if (Test-Path $CfgPath) {
    try {
        $cfg = Get-Content $CfgPath -Raw | ConvertFrom-Json
        if ($cfg.port) { $port = [int]$cfg.port }
        if ($cfg.host) { $hostAddr = [string]$cfg.host }
    } catch {
        Write-Host "[dashboard] WARN: nao li dashboard_config.json ($($_.Exception.Message))" -ForegroundColor Yellow
    }
}

# ----------------------------------------------------------------------
# 1) build do frontend (stale check)
# ----------------------------------------------------------------------
if ($NoBuild) {
    Write-Step "build pulado (-NoBuild)"
} else {
    $needBuild = $ForceBuild -or -not (Test-Path (Join-Path $DistDir 'index.html'))

    if (-not $needBuild) {
        $distTime = (Get-Item (Join-Path $DistDir 'index.html')).LastWriteTimeUtc
        $sources = @()
        $sources += Get-ChildItem -Path (Join-Path $DashDir 'src') -Recurse -File -ErrorAction SilentlyContinue
        foreach ($name in @('index.html', 'package.json', 'package-lock.json',
                            'vite.config.ts', 'tsconfig.json', 'tsconfig.app.json',
                            'tsconfig.node.json')) {
            $p = Join-Path $DashDir $name
            if (Test-Path $p) { $sources += Get-Item $p }
        }
        foreach ($s in $sources) {
            if ($s.LastWriteTimeUtc -gt $distTime) { $needBuild = $true; break }
        }
        if ($needBuild) { Write-Step "fontes mais novas que dist/ - rebuild" }
    } else {
        Write-Step "dist/ ausente ou -ForceBuild - rebuild"
    }

    if ($needBuild) {
        Push-Location $DashDir
        try {
            if (-not (Test-Path (Join-Path $DashDir 'node_modules'))) {
                Write-Step "npm install"
                npm install
                if ($LASTEXITCODE -ne 0) { throw "npm install falhou (exit $LASTEXITCODE)" }
            }
            Write-Step "npm run build"
            npm run build
            if ($LASTEXITCODE -ne 0) { throw "npm run build falhou (exit $LASTEXITCODE)" }
        } finally {
            Pop-Location
        }
    } else {
        Write-Step "dist/ atualizado - build pulado"
    }
}

if (-not (Test-Path (Join-Path $DistDir 'index.html'))) {
    Write-Host "[dashboard] AVISO: Dashboard/dist/index.html nao existe - modo API-only" -ForegroundColor Yellow
}

# ----------------------------------------------------------------------
# 2) backend
# ----------------------------------------------------------------------
$url = "http://${hostAddr}:${port}"
Write-Step "iniciando FastAPI em $url  (Ctrl+C para parar)"
Write-Host "[dashboard] Painel: $url" -ForegroundColor Green
Write-Host "[dashboard] API:    $url/api/status" -ForegroundColor DarkGray
Write-Host "[dashboard] WS:     ws://${hostAddr}:${port}/ws" -ForegroundColor DarkGray

Push-Location $PyDir
try {
    & $Python -m uvicorn api.app:app --host $hostAddr --port $port
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally {
    Pop-Location
}
