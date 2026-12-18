# build.ps1 — compila Quan5/Quan6 e instala os .ex5 na pasta do Strategy Tester
# Uso: .\build.ps1
# O MT5 carrega o EA de MQL5\Experts\Quan5\ — compilar sem copiar deixa o
# tester rodando o binário antigo (foi exatamente o bug de 2026-12-15).
$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$meta = "C:\Program Files\MetaTrader 5 EXNESS\MetaEditor64.exe"
$src  = Join-Path $root "MQL5"
$dst  = Join-Path (Split-Path $root -Parent) "Experts\Quan5"

if (-not (Test-Path $meta)) { Write-Host "MetaEditor nao encontrado: $meta" -ForegroundColor Red; exit 1 }
if (-not (Test-Path $dst))  { New-Item -ItemType Directory -Path $dst | Out-Null }

# copia com retry: o Strategy Tester pode estar com o .ex5 carregado (bloqueado)
function Install-Ex5([string]$from, [string]$to) {
  for ($i = 1; $i -le 5; $i++) {
    try {
      Copy-Item $from $to -Force -ErrorAction Stop
      if ((Get-Item $from).Length -eq (Get-Item $to).Length) { return $true }
    } catch { }
    Start-Sleep -Seconds 2
  }
  return $false
}

$failed = $false
foreach ($ea in @("Quan5", "Quan6")) {
  $srcEx5 = Join-Path $src "$ea.ex5"
  $log    = Join-Path $root "build_$ea.log"
  $t0     = Get-Date

  & $meta /compile:"$src\$ea.mq5" /log:"$log" | Out-Null

  # O MetaEditor pode entregar o /compile para uma instância GUI já aberta e
  # retornar antes de terminar — esperar um log NOVO com a linha "Result:".
  $text = $null
  for ($i = 0; $i -lt 180; $i++) {
    Start-Sleep -Seconds 1
    $li = Get-Item $log -ErrorAction SilentlyContinue
    if ($li -and $li.LastWriteTime -ge $t0) {
      $text = Get-Content $log -Raw -ErrorAction SilentlyContinue
      if ($text -and $text -match "Result:") { break }
    }
    $text = $null
  }
  if (-not $text) {
    Write-Host "FALHA: compile de $ea.mq5 nao terminou em 180s — ver $log" -ForegroundColor Red
    $failed = $true
    continue
  }
  if ($text -notmatch "0 errors") {
    Write-Host "FALHA na compilação de $ea.mq5 — ver $log" -ForegroundColor Red
    ($text -split "`n") | Where-Object { $_ -match "error" } | ForEach-Object { Write-Host $_ -ForegroundColor Red }
    $failed = $true
    continue
  }

  $se = Get-Item $srcEx5 -ErrorAction SilentlyContinue
  if (-not $se -or $se.LastWriteTime -lt $t0) {
    Write-Host "FALHA: $ea.ex5 nao foi regenerado nesta execucao" -ForegroundColor Red
    $failed = $true
    continue
  }

  if (-not (Install-Ex5 $srcEx5 (Join-Path $dst "$ea.ex5"))) {
    Write-Host "FALHA ao instalar $ea.ex5 em $dst — arquivo bloqueado. Pare o teste do Strategy Tester e rode .\build.ps1 de novo." -ForegroundColor Red
    $failed = $true
    continue
  }

  $b = Get-Item (Join-Path $dst "$ea.ex5")
  Write-Host "OK: $ea -> Experts\Quan5 ($($b.Length) bytes, $($b.LastWriteTime))" -ForegroundColor Green
}

if ($failed) { exit 1 }
Write-Host "Build instalado no Strategy Tester (Experts\Quan5)." -ForegroundColor Green
