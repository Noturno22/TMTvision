# build-ea.ps1 - compila Quan5.mq5 no MetaEditor e publica o .ex5 onde o MT5 carrega.
# Uso:  .\build-ea.ps1
# O MT5 so le o .ex5 novo quando o EA e (re)iniciado no grafico/tester.
param(
    [string]$MetaEditor = "C:\Program Files\MetaTrader 5 EXNESS\MetaEditor64.exe",
    [string]$Source = "",
    [switch]$NoCopy
)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
if (-not $Source) { $Source = Join-Path $root "MQL5\Quan5.mq5" }

if (-not (Test-Path $MetaEditor)) { Write-Host "[build] MetaEditor nao encontrado: $MetaEditor" -ForegroundColor Red; exit 1 }
if (-not (Test-Path $Source))    { Write-Host "[build] fonte nao encontrada: $Source" -ForegroundColor Red; exit 1 }

$ex5   = [System.IO.Path]::ChangeExtension($Source, ".ex5")
$log   = Join-Path $env:TEMP "quan5_build.log"
$term  = "$env:APPDATA\MetaQuotes\Terminal\53785E099C927DB68A545C249CDBCE06\MQL5"
$dests = @(
    (Join-Path $term "Experts\Quan5\Quan5.ex5"),
    (Join-Path $term "Experts\Quan5\MQL5\Quan5.ex5")
)

Write-Host "[build] compilando $Source" -ForegroundColor Cyan
if (Test-Path $log) { Remove-Item $log -Force }
& $MetaEditor "/compile:""$Source""" "/log:""$log""" | Out-Null

if (-not (Test-Path $log)) { Write-Host "[build] log de compilacao nao gerado" -ForegroundColor Red; exit 1 }
$result = (Get-Content $log | Select-String -Pattern 'Result:\s*.*' | Select-Object -Last 1).Line
if (-not $result) { $result = "(linha Result: nao encontrada)" }

$errCount = 0
if ($result -match '(\d+)\s+errors') { $errCount = [int]$Matches[1] }
Write-Host "[build] $result"

if ($errCount -gt 0 -or -not (Test-Path $ex5)) {
    Write-Host "[build] FALHOU - tail do log:" -ForegroundColor Red
    Get-Content $log -Tail 30 | ForEach-Object { Write-Host "  $_" }
    exit 1
}

$hash = (Get-FileHash $ex5).Hash.Substring(0, 16)
$when = (Get-Item $ex5).LastWriteTime.ToString('dd/MM HH:mm:ss')
Write-Host ("[build] ok: {0} ({1}, hash {2})" -f $ex5, $when, $hash) -ForegroundColor Green

if ($NoCopy) { Write-Host "[build] -NoCopy: ex5 nao copiado"; exit 0 }

$failed = $false
foreach ($d in $dests) {
    $dir = Split-Path $d -Parent
    if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
    Copy-Item $ex5 $d -Force
    $okHash = (Get-FileHash $d).Hash.Substring(0, 16)
    if ($okHash -eq $hash) {
        Write-Host "[build] OK -> $d" -ForegroundColor Green
    } else {
        Write-Host "[build] HASH DIFERE -> $d" -ForegroundColor Red
        $failed = $true
    }
}

if ($failed) { exit 1 }
Write-Host "[build] pronto - reinicie o EA (tester/grafico) para carregar o build novo." -ForegroundColor Cyan
exit 0
