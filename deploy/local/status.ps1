# SPDX-License-Identifier: AGPL-3.0-or-later
<#
.SYNOPSIS
    Affiche l'état des services du déploiement local.
#>
. (Join-Path $PSScriptRoot 'common.ps1')

$envFile = Join-Path $LocalDir '.env'
if (Test-Path $envFile) { Import-DotEnv $envFile }

Write-Step 'État des services'
$allUp = $true
foreach ($service in Get-Services) {
    $pidFile = Join-Path $PidDir "$($service.Name).pid"
    $processId = $null
    if (Test-Path $pidFile) { $processId = [int](Get-Content $pidFile -Raw).Trim() }
    $running = $processId -and (Get-Process -Id $processId -ErrorAction SilentlyContinue)
    $url = "http://$($service.Host):$($service.Port)/health"
    $healthy = $false
    try { $healthy = (Invoke-RestMethod -Uri $url -TimeoutSec 2 -UseBasicParsing).status -eq 'ok' } catch { }

    $label = '{0,-14}' -f $service.Name
    if ($healthy) {
        Write-Ok "$label en marche   $url (PID $processId)"
    } elseif ($running) {
        Write-Warn "$label démarré mais ne répond pas   $url (PID $processId)"
        $allUp = $false
    } elseif ($service.Name -eq 'fake-provider') {
        Write-Host "    $label arrêté (utilisé seulement sans fournisseur réel)"
    } elseif ($service.Name -eq 'admin') {
        Write-Host "    $label désactivée (option -WithAdmin)"
    } else {
        Write-Fail "$label arrêté"
        $allUp = $false
    }
}

$events = Get-Setting 'DLP_EVENTS_FILE' (Join-Path $LogDir 'events.jsonl')
if (Test-Path $events) {
    $lines = @(Get-Content $events -Encoding UTF8 | Where-Object { $_.Trim() })
    Write-Host "`n    $($lines.Count) événement(s) de sécurité dans $events"
    foreach ($line in ($lines | Select-Object -Last 5)) {
        $e = $line | ConvertFrom-Json
        $when = $e.timestamp
        # PowerShell 7 convertit la date ; Windows PowerShell 5.1 la garde en texte.
        if ($when -is [datetime]) { $when = $when.ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ') }
        Write-Host ("      {0}  {1,-9} {2,-10} {3}" -f $when, $e.provider, $e.action, ($e.finding_types -join ', '))
    }
}
if (-not $allUp) { exit 1 }
