# SPDX-License-Identifier: AGPL-3.0-or-later
<#
.SYNOPSIS
    Arrête les services du déploiement local (fournisseur simulé, moteur, passerelle).
#>
. (Join-Path $PSScriptRoot 'common.ps1')

$envFile = Join-Path $LocalDir '.env'
if (Test-Path $envFile) { Import-DotEnv $envFile }

Write-Step 'Arrêt des services'
$count = Stop-DlpServices
if ($count -eq 0) { Write-Ok 'Aucun service en cours' } else { Write-Ok "$count service(s) arrêté(s)" }
