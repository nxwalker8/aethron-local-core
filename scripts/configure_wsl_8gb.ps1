$ErrorActionPreference = 'Stop'
$path = Join-Path $env:USERPROFILE '.wslconfig'
$content = @'
[wsl2]
memory=6GB
swap=12GB
processors=4
localhostForwarding=true
'@
if (Test-Path $path) {
    $backup = "$path.aethron-backup-$(Get-Date -Format yyyyMMddHHmmss)"
    Copy-Item $path $backup
    Write-Host "Backed up existing WSL settings to $backup"
}
Set-Content -Path $path -Value $content -Encoding ascii
Write-Host "Configured WSL2: 6 GB RAM cap, 12 GB swap, 4 processors."
Write-Host "Run 'wsl --shutdown' in PowerShell, then reopen Ubuntu."
Write-Host "Windows may become memory-constrained while WSL is busy; close other applications."
