# SPDX-License-Identifier: AGPL-3.0-or-later
<#
.SYNOPSIS
  Génère les fichiers .reg qui imposent l'extension DaLoP IA dans Chrome et Edge.

.DESCRIPTION
  Produit deux fichiers à importer par stratégie de groupe (ou à convertir en profil Intune) :
    - dalop-chrome.reg : installation forcée + réglages imposés dans Google Chrome
    - dalop-edge.reg   : idem pour Microsoft Edge
  L'employé ne peut ni désactiver ni supprimer l'extension, et ne peut pas modifier la passerelle,
  le jeton ni le comportement en cas de panne.

.EXAMPLE
  .\generer-strategies.ps1 -ExtensionId abcdefghijklmnopabcdefghijklmnop `
      -UpdateUrl https://intranet.example/dalop/update.xml `
      -GatewayUrl https://dalop.intranet.example -Token (Get-Content .\jeton.txt) -FailMode closed
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][ValidatePattern('^[a-p]{32}$')][string]$ExtensionId,
    [Parameter(Mandatory = $true)][ValidatePattern('^https://')][string]$UpdateUrl,
    [Parameter(Mandatory = $true)][ValidatePattern('^https?://')][string]$GatewayUrl,
    [Parameter(Mandatory = $true)][ValidateNotNullOrEmpty()][string]$Token,
    [ValidateSet('open', 'closed')][string]$FailMode = 'closed',
    [string]$ConsoleUrl = '',
    [string]$OutDir = '.'
)
$ErrorActionPreference = 'Stop'

if ($GatewayUrl -notmatch '^https://' -and $GatewayUrl -notmatch '^http://(127\.0\.0\.1|localhost)(:|/|$)') {
    throw "La passerelle doit être en HTTPS (seule une adresse locale peut rester en HTTP)."
}

function Escape-Reg([string]$value) { return $value.Replace('\', '\\').Replace('"', '\"') }

function Write-Policy([string]$browserKey, [string]$file) {
    $base = "HKEY_LOCAL_MACHINE\SOFTWARE\Policies\$browserKey"
    $lines = @(
        'Windows Registry Editor Version 5.00',
        '',
        "; DaLoP IA — extension imposée ($browserKey). Généré le $(Get-Date -Format 'yyyy-MM-dd HH:mm').",
        "; Contient le jeton de l'extension : à protéger comme un secret.",
        '',
        "[$base\ExtensionInstallForcelist]",
        ('"1"="{0};{1}"' -f $ExtensionId, (Escape-Reg $UpdateUrl)),
        '',
        "[$base\3rdparty\extensions\$ExtensionId\policy]",
        ('"gatewayUrl"="{0}"' -f (Escape-Reg $GatewayUrl)),
        ('"token"="{0}"' -f (Escape-Reg $Token)),
        ('"failMode"="{0}"' -f $FailMode),
        '"notify"=dword:00000001'
    )
    if ($ConsoleUrl) { $lines += ('"consoleUrl"="{0}"' -f (Escape-Reg $ConsoleUrl)) }
    $path = Join-Path $OutDir $file
    # Les fichiers .reg s'enregistrent en UTF-16 LE (format attendu par regedit).
    [System.IO.File]::WriteAllText($path, ($lines -join "`r`n") + "`r`n", [System.Text.Encoding]::Unicode)
    Write-Host "  écrit : $path"
}

Write-Host 'Stratégies DaLoP IA'
Write-Policy 'Google\Chrome' 'dalop-chrome.reg'
Write-Policy 'Microsoft\Edge' 'dalop-edge.reg'
Write-Host "À importer par GPO (Préférences > Registre) ou avec : reg import dalop-chrome.reg"
