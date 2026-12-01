# SPDX-License-Identifier: AGPL-3.0-or-later
<#
.SYNOPSIS
    Déploiement local automatisé de DaLoP IA (Windows, sans Docker).

.DESCRIPTION
    1. Vérifie Python 3.11+ et prépare deploy/local/.env
    2. Arrête un éventuel déploiement précédent
    3. Crée ou met à jour l'environnement virtuel .venv et installe les composants
    4. Lance les tests automatiques
    5. Démarre le fournisseur simulé (si aucun fournisseur réel n'est configuré), le moteur, la passerelle
       et, en option, la console d'administration
    6. Attend qu'ils répondent, puis lance les tests de fumée de bout en bout (+ SDK PHP si PHP est installé)

.EXAMPLE
    .\deploy\local\deploy.ps1
.EXAMPLE
    .\deploy\local\deploy.ps1 -SkipTests -WithNer
.EXAMPLE
    .\deploy\local\deploy.ps1 -WithAdmin -DemoData
#>
[CmdletBinding()]
param(
    [switch]$SkipTests,   # ne pas lancer pytest
    [switch]$WithNer,     # installer et activer la couche 2 (GLiNER, téléchargement ~1 Go au premier lancement)
    [switch]$Fresh,       # recréer l'environnement virtuel depuis zéro
    [switch]$NoSmoke,     # ne pas lancer les tests de fumée
    [switch]$WithAdmin,   # démarrer la console d'administration (analyse visuelle)
    [switch]$DemoData     # remplir la console avec 14 jours d'événements fictifs (active -WithAdmin)
)

. (Join-Path $PSScriptRoot 'common.ps1')
$started = Get-Date

Write-Host "Déploiement local — DaLoP IA" -ForegroundColor White
Write-Host "Dépôt : $RepoRoot"

# ------------------------------------------------------------------ 1. Prérequis
Write-Step 'Vérification des prérequis'
$found = Find-Python
if (-not $found) {
    Write-Fail 'Python 3.11 ou plus récent est introuvable. Installez-le depuis https://www.python.org/downloads/'
    Write-Fail '(cochez « Add python.exe to PATH »), puis relancez ce script.'
    exit 1
}
Write-Ok "Python $($found.Version) ($($found.Exe))"

$envFile = Join-Path $LocalDir '.env'
if (-not (Test-Path $envFile)) {
    Copy-Item (Join-Path $LocalDir '.env.example') $envFile
    Write-Warn "Fichier de configuration créé : $envFile (valeurs par défaut, modifiables)"
}
Import-DotEnv $envFile
# Jeton de l'extension navigateur : généré une fois, puis conservé dans .env.
if ([string]::IsNullOrWhiteSpace($env:DLP_EXTENSION_TOKEN)) {
    $env:DLP_EXTENSION_TOKEN = [guid]::NewGuid().ToString('N')
    $lines = @(Get-Content -Path $envFile -Encoding UTF8)
    if ($lines -match '^\s*DLP_EXTENSION_TOKEN=') {
        $lines = $lines -replace '^\s*DLP_EXTENSION_TOKEN=.*$', "DLP_EXTENSION_TOKEN=$env:DLP_EXTENSION_TOKEN"
    } else {
        $lines += '', '# Jeton partagé avec l''extension navigateur', "DLP_EXTENSION_TOKEN=$env:DLP_EXTENSION_TOKEN"
    }
    [System.IO.File]::WriteAllLines($envFile, [string[]]$lines, (New-Object System.Text.UTF8Encoding($false)))
    Write-Ok 'Jeton de l''extension navigateur généré et enregistré dans .env'
}
if ($WithNer) { $env:DLP_ENABLE_NER = '1' }
if ($WithAdmin -or $DemoData) { $env:DLP_ENABLE_ADMIN = '1' }
$withConsole = $env:DLP_ENABLE_ADMIN -eq '1'
if ($withConsole) {
    if ([string]::IsNullOrWhiteSpace($env:DLP_ADMIN_PASSWORD)) {
        Write-Fail "DLP_ADMIN_PASSWORD est vide dans $envFile : la console refuse de démarrer sans mot de passe."
        exit 1
    }
    if ($env:DLP_ADMIN_PASSWORD -eq 'change-moi-admin') {
        Write-Warn "Mot de passe de la console par défaut : changez DLP_ADMIN_PASSWORD dans $envFile"
    }
}

New-Item -ItemType Directory -Force -Path $PidDir, $LogDir | Out-Null
if ([string]::IsNullOrWhiteSpace($env:DLP_EVENTS_FILE)) { $env:DLP_EVENTS_FILE = Join-Path $LogDir 'events.jsonl' }
if ([string]::IsNullOrWhiteSpace($env:DLP_RULES_DIR)) { $env:DLP_RULES_DIR = Join-Path $LocalDir 'regles' }
New-Item -ItemType Directory -Force -Path $env:DLP_RULES_DIR | Out-Null

$hostName = Get-Setting 'DLP_HOST' '127.0.0.1'
$enginePort = [int](Get-Setting 'DLP_ENGINE_PORT' '8080')
$gatewayPort = [int](Get-Setting 'DLP_GATEWAY_PORT' '8090')
$providerPort = [int](Get-Setting 'DLP_FAKE_PROVIDER_PORT' '9000')
$adminPort = [int](Get-Setting 'DLP_ADMIN_PORT' '8070')
$useFakeProvider = [string]::IsNullOrWhiteSpace($env:DLP_OPENAI_UPSTREAM) -and [string]::IsNullOrWhiteSpace($env:DLP_ANTHROPIC_UPSTREAM)
if ($useFakeProvider) {
    $env:DLP_OPENAI_UPSTREAM = "http://${hostName}:$providerPort"
    $env:DLP_ANTHROPIC_UPSTREAM = "http://${hostName}:$providerPort"
    Write-Ok 'Fournisseurs : simulés en local (aucune clé, aucun coût)'
} else {
    Write-Warn "Fournisseurs réels : OpenAI=$env:DLP_OPENAI_UPSTREAM  Anthropic=$env:DLP_ANTHROPIC_UPSTREAM"
}

# --------------------------------------------------------- 2. Arrêt précédent
Write-Step 'Arrêt du déploiement précédent'
$count = Stop-DlpServices
if ($count -eq 0) { Write-Ok 'Aucun service en cours' }
$toCheck = @(@{ Name = 'moteur'; Port = $enginePort }, @{ Name = 'passerelle'; Port = $gatewayPort })
if ($useFakeProvider) { $toCheck += @{ Name = 'fournisseur simulé'; Port = $providerPort } }
if ($withConsole) { $toCheck += @{ Name = 'console'; Port = $adminPort } }
foreach ($item in $toCheck) {
    if (Test-PortInUse $hostName $item.Port) {
        Write-Fail "Le port $($item.Port) ($($item.Name)) est déjà utilisé par un autre programme."
        Write-Fail "Libérez-le ou changez le port dans $envFile"
        exit 1
    }
}
# Événements d'un nouveau déploiement : on repart d'un fichier vide.
if (Test-Path $env:DLP_EVENTS_FILE) { Clear-Content $env:DLP_EVENTS_FILE }

# ------------------------------------------------------------ 3. Installation
Write-Step 'Installation des composants'
$python = Get-VenvPython
if ($Fresh -and (Test-Path $VenvDir)) {
    Remove-Item -Recurse -Force $VenvDir
    Write-Ok 'Ancien environnement virtuel supprimé'
}
if (-not (Test-Path $python)) {
    & $found.Exe @($found.Args) -m venv $VenvDir
    if ($LASTEXITCODE -ne 0) { Write-Fail 'Création de .venv impossible'; exit 1 }
    Write-Ok "Environnement virtuel créé : $VenvDir"
}
Push-Location $RepoRoot
try {
    & $python -m pip install --quiet --upgrade pip
    $engineExtras = 'engine[api,dev]'
    if ($env:DLP_ENABLE_NER -eq '1') { $engineExtras = 'engine[api,dev,ner]' }
    & $python -m pip install --quiet -e $engineExtras -e gateway -e sdks/python -e admin -r deploy/smoke/requirements.txt
    if ($LASTEXITCODE -ne 0) { Write-Fail 'Échec de l''installation (voir les messages ci-dessus)'; exit 1 }
    Write-Ok "Moteur, passerelle, console et SDK Python installés ($engineExtras)"

    # ------------------------------------------------------------ 4. Tests
    if ($SkipTests) {
        Write-Step 'Tests automatiques : ignorés (-SkipTests)'
    } else {
        Write-Step 'Tests automatiques'
        # Les tests ne doivent pas écrire dans le journal d'événements du déploiement.
        $eventsFile = $env:DLP_EVENTS_FILE
        $rulesDir = $env:DLP_RULES_DIR
        Remove-Item Env:DLP_EVENTS_FILE, Env:DLP_RULES_DIR
        try { & $python -m pytest -q } finally { $env:DLP_EVENTS_FILE = $eventsFile; $env:DLP_RULES_DIR = $rulesDir }
        if ($LASTEXITCODE -ne 0) { Write-Fail 'Des tests échouent : déploiement interrompu.'; exit 1 }
        Write-Ok 'Tous les tests passent'
    }
} finally {
    Pop-Location
}

# ------------------------------------------------------- 5. Packs de règles
Write-Step 'Packs de règles'
$packsOut = & $python -m dlp_engine.layers.rules 2>&1 | ForEach-Object { "$_" }
if ($LASTEXITCODE -ne 0) {
    $packsOut | ForEach-Object { Write-Fail $_ }
    Write-Fail "Corrigez le pack dans $env:DLP_RULES_DIR puis relancez."
    exit 1
}
Write-Ok ("{0} pack(s) chargé(s) : {1}" -f @($packsOut).Count, ((@($packsOut) | ForEach-Object { ($_ -split ' ')[0] }) -join ' '))

# --------------------------------------------------------------- 6. Démarrage
Write-Step 'Démarrage des services'
$timeout = 30
if ($env:DLP_ENABLE_NER -eq '1') { $timeout = 600 }   # premier téléchargement du modèle
$services = @()
if ($useFakeProvider) {
    $services += @{ Name = 'fake-provider'; Dir = (Join-Path $RepoRoot 'deploy\smoke'); Port = $providerPort;
                    Args = @('-m', 'uvicorn', 'fake_provider:app', '--host', $hostName, '--port', "$providerPort") }
}
$services += @{ Name = 'engine'; Dir = $RepoRoot; Port = $enginePort;
                Args = @('-m', 'uvicorn', 'dlp_engine.api.main:app', '--host', $hostName, '--port', "$enginePort") }
$services += @{ Name = 'gateway'; Dir = $RepoRoot; Port = $gatewayPort;
                Args = @('-m', 'uvicorn', 'dlp_gateway.app:app', '--host', $hostName, '--port', "$gatewayPort") }
if ($withConsole) {
    $services += @{ Name = 'admin'; Dir = $RepoRoot; Port = $adminPort;
                    Args = @('-m', 'uvicorn', 'dlp_admin.app:create_app', '--factory', '--host', $hostName, '--port', "$adminPort") }
}

foreach ($service in $services) {
    $process = Start-DlpService $service.Name $service.Args $service.Dir
    $url = "http://${hostName}:$($service.Port)/health"
    if (-not (Wait-Healthy $service.Name $url $process $timeout)) {
        Stop-DlpServices | Out-Null
        exit 1
    }
    Write-Ok "$($service.Name) prêt sur http://${hostName}:$($service.Port) (PID $($process.Id))"
}

# ------------------------------------------------------- 7. Tests de fumée
$smokeOk = $true
if ($NoSmoke) {
    Write-Step 'Tests de fumée : ignorés (-NoSmoke)'
} else {
    Write-Step 'Tests de fumée de bout en bout'
    $smokeArgs = @((Join-Path $RepoRoot 'deploy\smoke\smoke_test.py'),
                   '--engine', "http://${hostName}:$enginePort",
                   '--gateway', "http://${hostName}:$gatewayPort",
                   '--events-file', $env:DLP_EVENTS_FILE)
    if ($useFakeProvider) { $smokeArgs += @('--provider', "http://${hostName}:$providerPort") }
    if ($withConsole) { $smokeArgs += @('--admin', "http://${hostName}:$adminPort") }
    & $python @smokeArgs
    if ($LASTEXITCODE -ne 0) { $smokeOk = $false }

    if (Get-Command php -ErrorAction SilentlyContinue) {
        Write-Step 'SDK PHP contre le moteur déployé'
        $env:DLP_URL = "http://${hostName}:$enginePort"
        & php (Join-Path $RepoRoot 'sdks\php\tests\run.php')
        if ($LASTEXITCODE -ne 0) { $smokeOk = $false }
    } else {
        Write-Warn 'PHP introuvable : tests du SDK PHP ignorés'
    }
}

# ------------------------------------------------- Données de démonstration
if ($DemoData) {
    Write-Step 'Données de démonstration pour la console'
    & $python -m dlp_admin.demo --out $env:DLP_EVENTS_FILE --days 14 --append
    Write-Warn 'Événements fictifs ajoutés au journal (marqués "demo") : un nouveau déploiement les efface.'
}

# ------------------------------------------------------------------ Résumé
$duration = [int]((Get-Date) - $started).TotalSeconds
Write-Host ''
if ($smokeOk) {
    Write-Host "Déploiement local réussi en $duration s." -ForegroundColor Green
} else {
    Write-Host "Services démarrés, mais des tests de fumée échouent (voir ci-dessus). Journaux : $LogDir" -ForegroundColor Red
}
Write-Host ''
Write-Host "  Moteur       http://${hostName}:$enginePort/docs"
Write-Host "  Passerelle   http://${hostName}:$gatewayPort  (OpenAI : /openai/v1, Anthropic : /anthropic)"
if ($useFakeProvider) { Write-Host "  Fournisseur  http://${hostName}:$providerPort  (simulé)" }
if ($withConsole) { Write-Host "  Console      http://${hostName}:$adminPort  (utilisateur : $env:DLP_ADMIN_USER)" -ForegroundColor White }
Write-Host "  Page d'essai http://${hostName}:$gatewayPort/dlp-test/"
Write-Host "  Extension    dossier $(Join-Path $RepoRoot 'extension')  (jeton : $env:DLP_EXTENSION_TOKEN)"
Write-Host "  Événements   $env:DLP_EVENTS_FILE"
Write-Host "  Règles       $env:DLP_RULES_DIR (packs propres à l'organisation)"
Write-Host "  Journaux     $LogDir"
Write-Host ''
Write-Host '  État     : .\deploy\local\status.ps1'
Write-Host '  Arrêt    : .\deploy\local\stop.ps1'
if (-not $smokeOk) { exit 1 }
