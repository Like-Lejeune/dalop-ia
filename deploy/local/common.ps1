# SPDX-License-Identifier: AGPL-3.0-or-later
# Fonctions partagées par deploy.ps1, stop.ps1 et status.ps1.
# Compatible Windows PowerShell 5.1 et PowerShell 7 (Windows, Linux, macOS).

$ErrorActionPreference = 'Stop'

$script:OnWindows = ($PSVersionTable.PSEdition -eq 'Desktop') -or ($IsWindows -eq $true)
$script:LocalDir = $PSScriptRoot
$script:RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$script:RunDir = Join-Path $LocalDir '.run'
$script:PidDir = Join-Path $RunDir 'pids'
$script:LogDir = Join-Path $RunDir 'logs'
$script:VenvDir = Join-Path $RepoRoot '.venv'

# Accents corrects dans la console et dans les sorties Python.
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONUTF8 = '1'

function Write-Step([string]$Message) { Write-Host "`n==> $Message" -ForegroundColor Cyan }
function Write-Ok([string]$Message) { Write-Host "    $Message" -ForegroundColor Green }
function Write-Warn([string]$Message) { Write-Host "    $Message" -ForegroundColor Yellow }
function Write-Fail([string]$Message) { Write-Host "    $Message" -ForegroundColor Red }

function Get-VenvPython {
    if ($script:OnWindows) { return Join-Path $VenvDir 'Scripts\python.exe' }
    return Join-Path $VenvDir 'bin/python'
}

# Charge un fichier .env (CLE=valeur) dans l'environnement du processus courant :
# les services lancés ensuite en héritent.
function Import-DotEnv([string]$Path) {
    foreach ($line in Get-Content -Path $Path -Encoding UTF8) {
        $trimmed = $line.Trim()
        if ($trimmed -eq '' -or $trimmed.StartsWith('#') -or -not $trimmed.Contains('=')) { continue }
        $index = $trimmed.IndexOf('=')
        $key = $trimmed.Substring(0, $index).Trim()
        $value = $trimmed.Substring($index + 1).Trim().Trim('"').Trim("'")
        [Environment]::SetEnvironmentVariable($key, $value, 'Process')
    }
}

function Get-Setting([string]$Name, [string]$Default) {
    $value = [Environment]::GetEnvironmentVariable($Name, 'Process')
    if ([string]::IsNullOrWhiteSpace($value)) { return $Default }
    return $value
}

# Cherche un Python >= 3.11 : lanceur « py », puis python, puis python3.
function Find-Python {
    $candidates = @(@('py', '-3'), @('python'), @('python3'))
    foreach ($candidate in $candidates) {
        $exe = $candidate[0]
        if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
        $extra = @()
        if ($candidate.Count -gt 1) { $extra = $candidate[1..($candidate.Count - 1)] }
        try {
            $version = & $exe @extra -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
        } catch { continue }
        if ($LASTEXITCODE -ne 0 -or -not $version) { continue }
        $parts = "$version".Trim().Split('.')
        if ([int]$parts[0] -eq 3 -and [int]$parts[1] -ge 11) {
            return @{ Exe = $exe; Args = $extra; Version = "$version".Trim() }
        }
    }
    return $null
}

function Test-PortInUse([string]$HostName, [int]$Port) {
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $connect = $client.BeginConnect($HostName, $Port, $null, $null)
        if ($connect.AsyncWaitHandle.WaitOne(300) -and $client.Connected) { return $true }
        return $false
    } catch {
        return $false
    } finally {
        $client.Close()
    }
}

# Arrête un processus et ses enfants (sous Windows, le python.exe d'un venv lance un second processus).
function Stop-ProcessTree([int]$ProcessId) {
    if ($script:OnWindows) {
        & taskkill.exe /PID $ProcessId /T /F 2>$null | Out-Null
    } else {
        $children = @()
        if (Get-Command pgrep -ErrorAction SilentlyContinue) { $children = @(& pgrep -P $ProcessId 2>$null) }
        foreach ($child in $children) { if ($child) { Stop-ProcessTree ([int]$child) } }
        Stop-Process -Id $ProcessId -Force -ErrorAction SilentlyContinue
    }
}

# Vrai seulement pour un de NOS services : uvicorn lancé avec un de nos modules.
function Test-OurService([int]$ProcessId) {
    $commandLine = ''
    if ($script:OnWindows) {
        $info = Get-CimInstance Win32_Process -Filter "ProcessId = $ProcessId" -ErrorAction SilentlyContinue
        if ($info) { $commandLine = "$($info.CommandLine)" }
    } else {
        $commandLine = "$(& ps -o args= -p $ProcessId 2>$null)"
    }
    return ($commandLine -match 'uvicorn') -and
           ($commandLine -match 'fake_provider:app|dlp_engine\.api\.main:app|dlp_gateway\.app:app|dlp_admin\.app:create_app')
}

# Libère un port encore occupé par un de nos anciens services (PID perdu).
# Ne touche jamais à un programme étranger : le conflit est alors signalé par deploy.ps1.
function Stop-PortOwner([string]$Name, [int]$Port) {
    $owners = @()
    if ($script:OnWindows) {
        $owners = @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
            Select-Object -ExpandProperty OwningProcess -Unique)
    } elseif (Get-Command lsof -ErrorAction SilentlyContinue) {
        $owners = @(& lsof -t -iTCP:$Port -sTCP:LISTEN 2>$null)
    }
    foreach ($owner in $owners) {
        if (-not $owner) { continue }
        # Sous Windows, le processus qui écoute est l'enfant du python.exe du venv : on remonte au parent.
        $candidates = @([int]$owner)
        if ($script:OnWindows) {
            $parent = (Get-CimInstance Win32_Process -Filter "ProcessId = $owner" -ErrorAction SilentlyContinue).ParentProcessId
            if ($parent) { $candidates += [int]$parent }
        }
        foreach ($candidate in $candidates) {
            if (Test-OurService $candidate) {
                Stop-ProcessTree $candidate
                Write-Ok "$Name orphelin arrêté (PID $candidate)"
                break
            }
        }
    }
}

function Get-Services {
    $hostName = Get-Setting 'DLP_HOST' '127.0.0.1'
    return @(
        @{ Name = 'fake-provider'; Port = [int](Get-Setting 'DLP_FAKE_PROVIDER_PORT' '9000'); Host = $hostName },
        @{ Name = 'engine'; Port = [int](Get-Setting 'DLP_ENGINE_PORT' '8080'); Host = $hostName },
        @{ Name = 'gateway'; Port = [int](Get-Setting 'DLP_GATEWAY_PORT' '8090'); Host = $hostName },
        @{ Name = 'admin'; Port = [int](Get-Setting 'DLP_ADMIN_PORT' '8070'); Host = $hostName }
    )
}

function Stop-DlpServices {
    $stopped = 0
    if (Test-Path $PidDir) {
        foreach ($file in Get-ChildItem -Path $PidDir -Filter '*.pid') {
            $processId = [int](Get-Content $file.FullName -Raw).Trim()
            if (Get-Process -Id $processId -ErrorAction SilentlyContinue) {
                Stop-ProcessTree $processId
                Write-Ok "$($file.BaseName) arrêté (PID $processId)"
                $stopped++
            }
            Remove-Item $file.FullName -Force
        }
    }
    # Filet de sécurité : un de nos services resté attaché à un port.
    foreach ($service in Get-Services) {
        if (Test-PortInUse $service.Host $service.Port) {
            Stop-PortOwner $service.Name $service.Port
            Start-Sleep -Milliseconds 500
        }
    }
    return $stopped
}

function Start-DlpService([string]$Name, [string[]]$Arguments, [string]$WorkingDirectory) {
    $python = Get-VenvPython
    $outLog = Join-Path $LogDir "$Name.out.log"
    $errLog = Join-Path $LogDir "$Name.err.log"
    $options = @{
        FilePath = $python
        ArgumentList = $Arguments
        WorkingDirectory = $WorkingDirectory
        RedirectStandardOutput = $outLog
        RedirectStandardError = $errLog
        PassThru = $true
    }
    if ($script:OnWindows) { $options['WindowStyle'] = 'Hidden' }
    $process = Start-Process @options
    Set-Content -Path (Join-Path $PidDir "$Name.pid") -Value $process.Id -Encoding ASCII
    return $process
}

function Wait-Healthy([string]$Name, [string]$Url, $Process, [int]$TimeoutSeconds) {
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        if ($Process.HasExited) {
            Write-Fail "$Name s'est arrêté au démarrage. Fin du journal :"
            $errLog = Join-Path $LogDir "$Name.err.log"
            if (Test-Path $errLog) { Get-Content $errLog -Tail 20 | ForEach-Object { Write-Host "      $_" } }
            return $false
        }
        try {
            $response = Invoke-RestMethod -Uri $Url -TimeoutSec 2 -UseBasicParsing
            if ($response.status -eq 'ok') { return $true }
        } catch { }
        Start-Sleep -Milliseconds 500
    }
    Write-Fail "$Name ne répond pas après $TimeoutSeconds s ($Url). Voir $LogDir"
    return $false
}
