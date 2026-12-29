# tv.ps1 - captura o grafico Exness/TradingView para estudo (1 comando).
# Uso:   .\tv.ps1              -> captura completa com timestamp
#        .\tv.ps1 -Tag aula1   -> prefixo tv_<data>_<hora>_aula1_*
# Saida: mesma pasta (tv.js). Requer Node + playwright global (npm i -g playwright).
param(
  [string]$Tag = "",
  [string]$Url = "https://my.exness.com/webtrading/"
)
$ErrorActionPreference = "Stop"
$here = $PSScriptRoot
$port = 9222
$profileDir = Join-Path $env:LOCALAPPDATA "Quan5TV\cdp_profile"
$legacyDir = Join-Path $env:TEMP "opencode\cdp_profile"

function Test-CdpPort {
  param([int]$p)
  $c = New-Object Net.Sockets.TcpClient
  try { $c.Connect("127.0.0.1", $p); return $true }
  catch { return $false }
  finally { $c.Close() }
}

# 1) node + playwright globais?
if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
  Write-Host "ERRO: node nao encontrado no PATH - instale o Node.js"
  exit 1
}
$pw = Join-Path $env:APPDATA "npm\node_modules\playwright"
if (-not (Test-Path $pw)) {
  Write-Host "ERRO: playwright nao encontrado em $pw - rode: npm i -g playwright"
  exit 1
}
$env:NODE_PATH = Join-Path $env:APPDATA "npm\node_modules"

# 2) garante Chrome CDP na porta 9222
if (Test-CdpPort $port) {
  Write-Host "CDP OK na porta $port (janela ja aberta)"
} else {
  # migra o perfil logado do TEMP (antigo) para LOCALAPPADDRDATA (persistente) se preciso
  if (-not (Test-Path $profileDir) -and (Test-Path $legacyDir)) {
    Write-Host "Migrando perfil Chrome de TEMP para LOCALAPPDATA (mantem login)..."
    New-Item -ItemType Directory -Force -Path (Split-Path $profileDir) | Out-Null
    Copy-Item $legacyDir $profileDir -Recurse -Force -ErrorAction SilentlyContinue
  }
  $chrome = "C:\Program Files\Google\Chrome\Application\chrome.exe"
  if (-not (Test-Path $chrome)) { $chrome = Join-Path $env:LOCALAPPDATA "Google\Chrome\Application\chrome.exe" }
  if (-not (Test-Path $chrome)) { Write-Host "ERRO: chrome.exe nao encontrado"; exit 1 }
  Write-Host "Abrindo Chrome CDP (perfil $profileDir)..."
  Start-Process -FilePath $chrome -ArgumentList @(
    "--user-data-dir=`"$profileDir`"",
    "--remote-debugging-port=$port",
    "--no-first-run",
    "--no-default-browser-check",
    $Url
  )
  for ($i = 0; $i -lt 40; $i++) {
    Start-Sleep -Milliseconds 500
    if (Test-CdpPort $port) { break }
  }
  if (-not (Test-CdpPort $port)) {
    Write-Host "ERRO: porta $port nao subiu. Feche janelas do Chrome com esse perfil e rode de novo."
    exit 1
  }
  Write-Host "CDP OK - se a tela pedir login, faca login na janela e rode .\tv.ps1 de novo."
}

# 3) captura (1 retry automatico so em falha transitoria = exit 1)
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
if ($Tag) { $prefix = "tv_${stamp}_$Tag" } else { $prefix = "tv_$stamp" }
Write-Host "Capturando -> $prefix*"
& node (Join-Path $here "tv.js") $here $prefix $Url
$code = $LASTEXITCODE
if ($code -eq 1) {
  Write-Host "Falha transitoria - repetindo em 3s..."
  Start-Sleep -Seconds 3
  & node (Join-Path $here "tv.js") $here $prefix $Url
  $code = $LASTEXITCODE
}
switch ($code) {
  0 { Write-Host "OK: captura completa em $here\$prefix*" }
  3 { Write-Host "Falha: CDP fechado - rode .\tv.ps1 de novo" }
  4 { Write-Host "Aviso: janela aberta mas grafico nao carregou - veja o log acima" }
  5 { Write-Host "Aviso: precisa de LOGIN - faca login na janela do Chrome e rode de novo" }
}
exit $code
