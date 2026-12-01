# SPDX-License-Identifier: AGPL-3.0-or-later
<#
.SYNOPSIS
  Installe DaLoP IA comme services Windows (moteur, passerelle, console, et HTTPS en option).

.DESCRIPTION
  À lancer dans une console PowerShell « Exécuter en tant qu'administrateur », depuis le dossier du projet :
    powershell -ExecutionPolicy Bypass -File .\deploy\serveur\windows\installer-windows.ps1 -AvecHttps -NomServeur dalop.intranet.example

  - Composants installés dans -Dossier (défaut C:\DaLoP-IA), dans un environnement Python dédié.
  - Configuration dans <Dossier>\config\dalop.env : jeton, clé et mot de passe générés au premier passage.
  - Services Windows créés avec WinSW (téléchargé depuis GitHub, empreinte SHA-256 vérifiée) :
      DaLoP-Moteur (8080), DaLoP-Passerelle (8090), DaLoP-Console (8070), et DaLoP-HTTPS (Caddy) avec -AvecHttps.
  - Démarrage automatique, redémarrage en cas d'arrêt, journaux dans <Dossier>\logs.
  -Desinstaller arrête et supprime les services (la configuration et les données sont gardées).
#>
[CmdletBinding()]
param(
    [string]$Dossier = 'C:\DaLoP-IA',
    [switch]$AvecHttps,
    [string]$NomServeur = '',
    [switch]$Desinstaller
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$WinSwUrl = 'https://github.com/winsw/winsw/releases/download/v2.12.0/WinSW-x64.exe'
$WinSwSha = '05b82d46ad331cc16bdc00de5c6332c1ef818df8ceefcd49c726553209b3a0da'
$CaddyUrl = 'https://github.com/caddyserver/caddy/releases/download/v2.10.2/caddy_2.10.2_windows_amd64.zip'
$CaddySha = '9fd1ef9be5d9b05852b66ccc25f96f23d8651bcab20779861a745bdffa273722'

$Services = @(
    @{ Id = 'DaLoP-Moteur';     Nom = 'DaLoP IA - moteur de détection'; Module = 'dlp_engine.api.main:app'; Port = 8080; Extra = @() },
    @{ Id = 'DaLoP-Passerelle'; Nom = 'DaLoP IA - passerelle';          Module = 'dlp_gateway.app:app';     Port = 8090; Extra = @('--proxy-headers') },
    @{ Id = 'DaLoP-Console';    Nom = 'DaLoP IA - console';             Module = 'dlp_admin.app:create_app'; Port = 8070; Extra = @('--factory', '--proxy-headers') }
)

function Step([string]$t) { Write-Host "==> $t" -ForegroundColor Cyan }
function Info([string]$t) { Write-Host "    $t" }

$principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Lancez ce script dans une console PowerShell ouverte en tant qu''administrateur.'
}
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$svcDir = Join-Path $Dossier 'services'
$allIds = @($Services | ForEach-Object { $_.Id }) + @('DaLoP-HTTPS')

if ($Desinstaller) {
    Step 'Suppression des services'
    foreach ($id in $allIds) {
        $exe = Join-Path $svcDir "$id.exe"
        if (Test-Path $exe) {
            & $exe stop | Out-Null
            & $exe uninstall | Out-Null
            Info "$id supprimé"
        }
    }
    Info "Configuration et données conservées dans $Dossier"
    exit 0
}

if ($AvecHttps -and -not $NomServeur) { throw 'Indiquez -NomServeur (nom DNS du serveur) avec -AvecHttps.' }

$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$repo = (Resolve-Path (Join-Path $here '..\..\..')).Path

Step 'Python'
$python = $null
foreach ($candidate in @('py -3.12', 'py -3.11', 'python')) {
    $parts = $candidate.Split(' ')
    try {
        $v = & $parts[0] @($parts | Select-Object -Skip 1) -c 'import sys; print(sys.version_info >= (3, 11))' 2>$null
        if ($v -eq 'True') { $python = $parts; break }
    } catch { }
}
if (-not $python) { throw 'Python 3.11 ou plus est requis (https://www.python.org/downloads/windows/).' }

Step "Installation dans $Dossier"
foreach ($d in @($Dossier, $svcDir, (Join-Path $Dossier 'config'), (Join-Path $Dossier 'config\regles'),
                 (Join-Path $Dossier 'data'), (Join-Path $Dossier 'logs'))) {
    New-Item -ItemType Directory -Force -Path $d | Out-Null
}
$venv = Join-Path $Dossier 'venv'
if (-not (Test-Path (Join-Path $venv 'Scripts\python.exe'))) {
    & $python[0] @($python | Select-Object -Skip 1) -m venv $venv
}
$py = Join-Path $venv 'Scripts\python.exe'
& $py -m pip install --quiet --upgrade pip
& $py -m pip install --quiet "$repo\engine[api]" "$repo\gateway" "$repo\admin"
if ($LASTEXITCODE -ne 0) { throw 'Échec de l''installation des composants.' }
Info 'Moteur, passerelle et console installés'

Step 'Configuration'
# Seuls les administrateurs (S-1-5-32-544) et SYSTEM (S-1-5-18) lisent la configuration et les
# définitions de services : elles contiennent le jeton, la clé et le mot de passe.
foreach ($secret in @((Join-Path $Dossier 'config'), $svcDir)) {
    & icacls $secret /inheritance:r /grant:r '*S-1-5-32-544:(OI)(CI)F' '*S-1-5-18:(OI)(CI)F' | Out-Null
}
$envFile = Join-Path $Dossier 'config\dalop.env'
function New-Secret([int]$bytes) {
    $b = New-Object byte[] $bytes
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)
    return (($b | ForEach-Object { $_.ToString('x2') }) -join '')
}
if (-not (Test-Path $envFile)) {
    $adminPassword = New-Secret 12
    $conf = @(
        "# DaLoP IA - configuration du serveur ($(Get-Date -Format 'yyyy-MM-dd'))",
        "DLP_EVENTS_FILE=$Dossier\data\events.jsonl",
        "DLP_RULES_DIR=$Dossier\config\regles",
        'DLP_MODE=enforce',
        'DLP_BLOCK_TYPES=SECRET,CARD_NUMBER',
        'DLP_FAIL_MODE=closed',
        'DLP_OPENAI_UPSTREAM=https://api.openai.com',
        'DLP_ANTHROPIC_UPSTREAM=https://api.anthropic.com',
        "DLP_EXTENSION_TOKEN=$(New-Secret 16)",
        'DLP_BROWSER_MODE=mask',
        'DLP_BROWSER_FAIL_MODE=closed',
        "DLP_USER_HASH_KEY=$(New-Secret 32)",
        'DLP_ORG_NAME=',
        'DLP_PRIVACY_CONTACT=',
        'DLP_ADMIN_USER=admin',
        "DLP_ADMIN_PASSWORD=$adminPassword"
    )
    [IO.File]::WriteAllText($envFile, ($conf -join "`r`n") + "`r`n", (New-Object Text.UTF8Encoding($false)))
    Info "$envFile créé (jeton, clé et mot de passe générés)"
    Info "Mot de passe de la console : $adminPassword  (à noter, il ne sera plus affiché)"
} else {
    Info "$envFile existe : conservé"
}

# Variables d'environnement transmises aux services
$vars = @{}
foreach ($line in Get-Content $envFile) {
    if ($line -match '^\s*([A-Z0-9_]+)=(.*)$') { $vars[$Matches[1]] = $Matches[2] }
}
foreach ($k in $vars.Keys) { Set-Item -Path "Env:$k" -Value $vars[$k] }
& $py -m dlp_engine.layers.rules
if ($LASTEXITCODE -ne 0) { throw "Pack de règles invalide dans $Dossier\config\regles." }

Step 'WinSW (gestionnaire de services)'
$winsw = Join-Path $svcDir 'winsw.exe'
if (-not (Test-Path $winsw)) {
    Invoke-WebRequest -Uri $WinSwUrl -OutFile $winsw -UseBasicParsing
}
if ((Get-FileHash $winsw -Algorithm SHA256).Hash.ToLower() -ne $WinSwSha) {
    Remove-Item $winsw -Force
    throw 'Empreinte de WinSW inattendue : fichier supprimé, installation interrompue.'
}

function Escape-Xml([string]$s) { return [Security.SecurityElement]::Escape($s) }

function Install-Service([string]$id, [string]$name, [string]$exePath, [string]$arguments, [hashtable]$env) {
    $exe = Join-Path $svcDir "$id.exe"
    $xml = Join-Path $svcDir "$id.xml"
    if (Test-Path $exe) { & $exe stop *> $null; & $exe uninstall *> $null }
    Copy-Item $winsw $exe -Force
    $envXml = ($env.Keys | Sort-Object | ForEach-Object { "  <env name=`"$_`" value=`"$(Escape-Xml $env[$_])`"/>" }) -join "`r`n"
    $content = @"
<service>
  <id>$id</id>
  <name>$(Escape-Xml $name)</name>
  <description>DaLoP IA (PsikaLab) - protection des données envoyées aux outils d'IA</description>
  <executable>$(Escape-Xml $exePath)</executable>
  <arguments>$(Escape-Xml $arguments)</arguments>
  <workingdirectory>$(Escape-Xml $Dossier)</workingdirectory>
  <startmode>Automatic</startmode>
  <onfailure action="restart" delay="5 sec"/>
  <logpath>$(Escape-Xml (Join-Path $Dossier 'logs'))</logpath>
  <log mode="roll-by-size"><sizeThreshold>10240</sizeThreshold><keepFiles>5</keepFiles></log>
$envXml
</service>
"@
    [IO.File]::WriteAllText($xml, $content, (New-Object Text.UTF8Encoding($false)))
    & $exe install | Out-Null
    & $exe start | Out-Null
    Info "$id démarré"
}

Step 'Services'
$uvicorn = Join-Path $venv 'Scripts\uvicorn.exe'
foreach ($s in $Services) {
    $argList = @($s.Module) + $s.Extra + @('--host', '127.0.0.1', '--port', [string]$s.Port)
    Install-Service $s.Id $s.Nom $uvicorn ($argList -join ' ') $vars
}

if ($AvecHttps) {
    Step 'HTTPS (Caddy)'
    $caddy = Join-Path $svcDir 'caddy.exe'
    if (-not (Test-Path $caddy)) {
        $zip = Join-Path $env:TEMP 'caddy-dalop.zip'
        Invoke-WebRequest -Uri $CaddyUrl -OutFile $zip -UseBasicParsing
        if ((Get-FileHash $zip -Algorithm SHA256).Hash.ToLower() -ne $CaddySha) {
            Remove-Item $zip -Force
            throw 'Empreinte de Caddy inattendue : installation interrompue.'
        }
        Expand-Archive -Path $zip -DestinationPath (Join-Path $env:TEMP 'caddy-dalop') -Force
        Copy-Item (Join-Path $env:TEMP 'caddy-dalop\caddy.exe') $caddy -Force
        Remove-Item $zip -Force
    }
    $caddyfile = Join-Path $Dossier 'config\Caddyfile'
    Copy-Item (Join-Path $here '..\Caddyfile') $caddyfile -Force
    $caddyEnv = @{
        DALOP_HOST = $NomServeur; DALOP_TLS = 'internal'; XDG_DATA_HOME = (Join-Path $Dossier 'data\caddy')
        DALOP_UPSTREAM_PASSERELLE = '127.0.0.1:8090'; DALOP_UPSTREAM_CONSOLE = '127.0.0.1:8070'
        DALOP_UPSTREAM_MOTEUR = '127.0.0.1:8080'
    }
    Install-Service 'DaLoP-HTTPS' 'DaLoP IA - HTTPS (Caddy)' $caddy "run --config `"$caddyfile`" --adapter caddyfile" $caddyEnv
    Info "Passerelle : https://$NomServeur   Console : https://${NomServeur}:8443   Moteur : https://${NomServeur}:8444"
    Info 'Installez le certificat racine de Caddy sur les postes (voir deploy/serveur/README.md).'
}

Step 'Vérification'
Start-Sleep -Seconds 4
foreach ($s in $Services) {
    try {
        $r = Invoke-WebRequest -Uri "http://127.0.0.1:$($s.Port)/health" -UseBasicParsing -TimeoutSec 10
        Info "$($s.Id) répond ($($r.StatusCode))"
    } catch {
        Write-Warning "$($s.Id) ne répond pas encore : voir $Dossier\logs"
    }
}
Write-Host ''
Write-Host 'DaLoP IA est installé comme services Windows (démarrage automatique).' -ForegroundColor Green
