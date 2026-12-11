# Package the reviewed local installer source. No downloads, no signing.
param([string]$Output=(Join-Path $PSScriptRoot 'Yokefellow-Node-Setup.zip'))
$ErrorActionPreference='Stop'
$names=@('Launch-Node-Setup.cmd','windows-setup.ps1','windows-host.ps1','node.py','preflight.py','yokefellow-node.service','yokefellow-health.service','yokefellow-health.timer','README.md','WINDOWS.md','WINDOWS-SETUP.md')
$paths=@($names | ForEach-Object { Join-Path $PSScriptRoot $_ })
foreach($p in $paths){if(-not(Test-Path -LiteralPath $p -PathType Leaf)){throw "Missing $p"}}
if(Test-Path -LiteralPath $Output){throw 'Choose a new output path.'}
Compress-Archive -LiteralPath $paths -DestinationPath $Output
Get-FileHash -LiteralPath $Output -Algorithm SHA256
