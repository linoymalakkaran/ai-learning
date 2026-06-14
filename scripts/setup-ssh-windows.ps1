# Set up passwordless SSH from this Windows laptop to the k3s server.
#
# What this does:
#   1. Verifies the OpenSSH client is installed (built into Windows 10/11).
#   2. Generates an ed25519 keypair at $HOME\.ssh\id_ed25519_k3s (no passphrase).
#   3. Writes a $HOME\.ssh\config entry so 'ssh k3s' becomes a shortcut.
#   4. Prints the one-line command that uploads the public key to the server.
#      You run that command ONCE and enter the SSH password (last time you ever
#      need to type it).
#
# Run from PowerShell:
#   .\scripts\setup-ssh-windows.ps1
#
# Then upload the public key (the script prints the exact command).

[CmdletBinding()]
param(
    [string]$K3sHost = "10.0.99.51",
    [string]$K3sUser = "dockeroot",
    [string]$KeyName = "id_ed25519_k3s",
    [string]$HostAlias = "k3s"
)

$ErrorActionPreference = "Stop"

function Write-Section($msg) {
    Write-Host ""
    Write-Host "==> $msg" -ForegroundColor Cyan
}

Write-Section "Checking OpenSSH client"
$ssh = Get-Command ssh -ErrorAction SilentlyContinue
if (-not $ssh) {
    Write-Host "OpenSSH client not found. Install via:" -ForegroundColor Yellow
    Write-Host "  Add-WindowsCapability -Online -Name OpenSSH.Client~~~~0.0.1.0"
    Write-Host "  (run PowerShell as Administrator)"
    throw "OpenSSH client missing"
}
ssh -V

$sshDir = Join-Path $HOME ".ssh"
if (-not (Test-Path $sshDir)) {
    New-Item -ItemType Directory -Path $sshDir | Out-Null
}

$keyPath = Join-Path $sshDir $KeyName
$pubPath = "$keyPath.pub"

Write-Section "Generating keypair at $keyPath"
if (Test-Path $keyPath) {
    Write-Host "Keypair already exists, reusing." -ForegroundColor Yellow
} else {
    # -N "" => no passphrase. Quoting is finicky in PowerShell; use the call operator.
    & ssh-keygen -t ed25519 -f $keyPath -N """" -C "$env:USERNAME@$env:COMPUTERNAME -> k3s"
}

Write-Section "Writing $HOME\.ssh\config entry for alias '$HostAlias'"
$configPath = Join-Path $sshDir "config"
$block = @"
Host $HostAlias
    HostName $K3sHost
    User $K3sUser
    IdentityFile $keyPath
    IdentitiesOnly yes
    StrictHostKeyChecking accept-new
    ServerAliveInterval 30
"@

if (Test-Path $configPath) {
    $current = Get-Content $configPath -Raw
    if ($current -match "(?m)^Host\s+$HostAlias\s*$") {
        Write-Host "Existing 'Host $HostAlias' entry left untouched." -ForegroundColor Yellow
    } else {
        Add-Content -Path $configPath -Value "`n$block"
        Write-Host "Appended to $configPath"
    }
} else {
    Set-Content -Path $configPath -Value $block
    Write-Host "Created $configPath"
}

Write-Section "Public key"
Get-Content $pubPath

Write-Section "ONE-TIME upload command (enter the password 'dockeroot' once)"
$pub = (Get-Content $pubPath -Raw).Trim()
$uploadCmd = "ssh ${K3sUser}@${K3sHost} `"mkdir -p ~/.ssh && chmod 700 ~/.ssh && echo '${pub}' >> ~/.ssh/authorized_keys && sort -u ~/.ssh/authorized_keys -o ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys`""
Write-Host $uploadCmd -ForegroundColor Green

Write-Section "After running the upload, test"
Write-Host "ssh $HostAlias 'hostname && id'"
Write-Host "(should NOT prompt for a password)"

Write-Section "For Azure Pipelines SSH service connection"
Write-Host "Use this private key file (no passphrase):"
Write-Host "  $keyPath"
Write-Host "Public key (already in the file above) goes into dockeroot@${K3sHost}:~/.ssh/authorized_keys."
