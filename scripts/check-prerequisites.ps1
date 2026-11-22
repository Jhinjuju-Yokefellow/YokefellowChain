$ErrorActionPreference = 'Stop'
Write-Host 'YokefellowChain experimental prerequisites (no changes made)' -ForegroundColor Cyan
foreach ($name in @('git','wsl.exe','docker.exe','go.exe')) {
    $cmd = Get-Command $name -ErrorAction SilentlyContinue
    if ($cmd) { Write-Host "Available: $name -> $($cmd.Source)" }
    else { Write-Warning "Not on Windows PATH: $name (it may be installed inside WSL)" }
}
Write-Host 'Use WSL/Linux for upstream Cosmos EVM Go/Docker workflows.'
Write-Host 'Never use production keys or existing Yokefellow database connections.'
