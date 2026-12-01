# SPDX-License-Identifier: AGPL-3.0-or-later
<#
.SYNOPSIS
  Mesure GLiNER (couche d'IA locale de DaLoP IA) sur ce poste, puis écrit un rapport à renvoyer.
.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\ml\mesurer-gliner.ps1
  powershell -ExecutionPolicy Bypass -File .\ml\mesurer-gliner.ps1 -Rapide
#>
param([switch]$Rapide, [string]$Modele = '')
$ErrorActionPreference = 'Stop'
$racine = Resolve-Path (Join-Path $PSScriptRoot '..')
Set-Location $racine
$venv = Join-Path $racine '.venv-ml'
if (-not (Test-Path (Join-Path $venv 'Scripts\python.exe'))) {
    Write-Host '==> Environnement Python dédié (.venv-ml)'
    if (Get-Command py -ErrorAction SilentlyContinue) { py -3 -m venv $venv } else { python -m venv $venv }
}
$py = Join-Path $venv 'Scripts\python.exe'
Write-Host '==> Installation de GLiNER (quelques minutes la première fois)'
& $py -m pip install --quiet --upgrade pip
& $py -m pip install --quiet -e "engine[ner]" psutil
if ($LASTEXITCODE -ne 0) { throw 'Échec de l''installation de GLiNER.' }
$argsMesure = @('-m', 'ml.mesurer_gliner')
if ($Rapide) { $argsMesure += '--rapide' }
if ($Modele) { $argsMesure += @('--model', $Modele) }
Write-Host '==> Mesure'
& $py @argsMesure
