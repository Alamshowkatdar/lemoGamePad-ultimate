# Adds inbound firewall rules so phones can reach lemoGamePad-server.
# Run in PowerShell as Administrator:
#   powershell -ExecutionPolicy Bypass -File .\allow_firewall.ps1
# If you use vpad_server.py instead of the .exe, pass its path:
#   .\allow_firewall.ps1 -Program "C:\Path\To\python.exe"
#
# Rules use -Profile Any on purpose: Windows often classifies a USB-tethering
# (RNDIS) interface as "Public", and a Private-only rule silently blocks it.

param(
    [string]$Program = "",
    [ValidateRange(1, 65534)]
    [int]$Port = 9876,
    # Control port + 1 by default; pass -VideoPort 0 to skip the screen rule.
    [ValidateRange(0, 65535)]
    [int]$VideoPort = 0,
    # Control port + 2 by default; pass -WebPort 0 to skip the browser pad rule.
    [ValidateRange(-1, 65535)]
    [int]$WebPort = -1,
    # Web port + 1 by default; pass -WebPlainPort 0 to skip the second browser rule.
    [ValidateRange(-1, 65535)]
    [int]$WebPlainPort = -1
)

if ($Port -lt 1 -or $Port -gt 65534) {
    Write-Host "Port must be between 1 and 65534 (the video port is Port + 1)." -ForegroundColor Red
    exit 1
}

$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host "This script needs Administrator rights (right-click > Run as administrator)." -ForegroundColor Yellow
    exit 1
}

# Prefer the shipped EXE in release\, then the Cargo output in dist\.
if ([string]::IsNullOrWhiteSpace($Program)) {
    $candidates = @(
        (Join-Path $PSScriptRoot "lemoGamePad-server.exe"),
        (Join-Path (Split-Path -Parent $PSScriptRoot) "release\lemoGamePad-server.exe"),
        (Join-Path $PSScriptRoot "dist\lemoGamePad-server.exe")
    )
    foreach ($candidate in $candidates) {
        if (Test-Path $candidate) {
            $Program = $candidate
            break
        }
    }
    if ([string]::IsNullOrWhiteSpace($Program)) {
        $Program = $candidates[0]
    }
}

if (-not (Test-Path $Program)) {
    Write-Host "Program not found: $Program" -ForegroundColor Red
    Write-Host "Build it with pc\build_exe.ps1, or pass -Program <path>." -ForegroundColor Red
    exit 1
}

$Program = (Resolve-Path $Program).Path

# The PC screen preview uses TCP on the control port + 1, so 65535 is not a
# valid control port. -VideoPort 0 disables the second rule entirely.
$withVideo = $false
if ($VideoPort -eq 0 -and $Port -lt 65535) {
    $VideoPort = $Port + 1
}
if ($VideoPort -gt 0) {
    if ($VideoPort -lt 1 -or $VideoPort -gt 65535 -or $VideoPort -eq $Port) {
        Write-Host "Invalid -VideoPort $VideoPort." -ForegroundColor Red
        exit 1
    }
    $withVideo = $true
}

$withWeb = $false
if ($WebPort -eq -1 -and $Port -le 65533) {
    $WebPort = $Port + 2
}
if ($WebPort -gt 0) {
    if ($WebPort -lt 1 -or $WebPort -gt 65535 -or $WebPort -eq $Port -or $WebPort -eq $VideoPort) {
        Write-Host "Invalid -WebPort $WebPort." -ForegroundColor Red
        exit 1
    }
    $withWeb = $true
}

$withWebPlain = $false
if ($WebPlainPort -eq -1) {
    $WebPlainPort = 0
    if ($WebPort -gt 0 -and $WebPort -lt 65535) {
        $WebPlainPort = $WebPort + 1
    }
}
if ($WebPlainPort -gt 0) {
    if ($WebPlainPort -lt 1 -or $WebPlainPort -gt 65535 -or $WebPlainPort -eq $Port -or $WebPlainPort -eq $VideoPort -or $WebPlainPort -eq $WebPort) {
        Write-Host "Invalid -WebPlainPort $WebPlainPort." -ForegroundColor Red
        exit 1
    }
    $withWebPlain = $true
}

function Add-Rule {
    param([string]$Name, [string]$Protocol, [int]$LocalPort)

    Get-NetFirewallRule -DisplayName $Name -ErrorAction SilentlyContinue | Remove-NetFirewallRule
    New-NetFirewallRule `
        -DisplayName $Name `
        -Direction Inbound `
        -Action Allow `
        -Protocol $Protocol `
        -LocalPort $LocalPort `
        -Program $Program `
        -Profile Any | Out-Null
}

Add-Rule "lemoGamePad ultimate (UDP $Port)" "UDP" $Port
# The PC screen preview uses TCP on the control port + 1.
if ($withVideo) {
    Add-Rule "lemoGamePad ultimate (TCP $VideoPort)" "TCP" $VideoPort
}
# The browser pad uses TCP on the control port + 2.
if ($withWeb) {
    Add-Rule "lemoGamePad ultimate (TCP $WebPort)" "TCP" $WebPort
}
# The second browser pad (Android/HTTPS with its own certificate) uses web port + 1.
if ($withWebPlain) {
    Add-Rule "lemoGamePad ultimate (TCP $WebPlainPort)" "TCP" $WebPlainPort
}

Write-Host "Firewall rules added for:" -ForegroundColor Green
Write-Host "  $Program"
if ($withVideo) {
    Write-Host "  UDP $Port (controller)  +  TCP $VideoPort (PC screen preview)"
} else {
    Write-Host "  UDP $Port (controller)"
}
if ($withWeb) {
    Write-Host "  TCP $WebPort (browser pad)"
}
if ($withWebPlain) {
    Write-Host "  TCP $WebPlainPort (second browser pad)"
}
Write-Host "  Profile: Any (Wi-Fi and USB tethering)"
