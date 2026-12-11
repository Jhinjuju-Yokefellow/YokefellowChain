# Windows host companion for the existing Linux node installer.
# Run as the Windows account that owns the WSL distribution.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)]
    [ValidateSet('Check','Register','Status','Remove')]
    [string]$Action,
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$')]
    [string]$Distribution = 'Ubuntu',
    [switch]$KeepAwake,
    [switch]$AtBoot
)
$ErrorActionPreference = 'Stop'
$TaskName = "Yokefellow-Host-$Distribution"
$StateDir = Join-Path $env:LOCALAPPDATA 'YokefellowHost'
$StatePath = Join-Path $StateDir "$Distribution.json"
$Owner = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
function Invoke-Native {
    param([string]$File,[string[]]$Arguments)
    $result = & $File @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$File failed (exit $LASTEXITCODE)." }
    $result
}
function Assert-Admin {
    $p = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
    if (-not $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw 'Open PowerShell as administrator using the same Windows account that owns the distribution.'
    }
}
function Check-Host {
    $listing = (Invoke-Native wsl.exe @('--list','--verbose') | Out-String) -replace '\x00',''
    Write-Host $listing
    $pattern = '(?m)^\s*\*?\s*' + [regex]::Escape($Distribution) + '\s+\S+\s+2\s*$'
    if ($listing -notmatch $pattern) { throw 'The selected distribution must be installed under WSL 2.' }
    $init = (Invoke-Native wsl.exe @('-d',$Distribution,'--exec','ps','-p','1','-o','comm=') | Out-String).Trim()
    if ($init -ne 'systemd') { throw 'systemd must be enabled and running in the WSL distribution.' }
    Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors
    Get-CimInstance Win32_ComputerSystem | Select-Object @{n='RAMGiB';e={[math]::Round($_.TotalPhysicalMemory/1GB,1)}}
    Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3' | Select-Object DeviceID,@{n='FreeGiB';e={[math]::Round($_.FreeSpace/1GB,1)}}
    Invoke-Native wsl.exe @('-d',$Distribution,'--exec','free','-h')
    Invoke-Native wsl.exe @('-d',$Distribution,'--exec','df','-h','/')
}
function Restore-Power($state) {
    if (-not $state.PowerPlan) { return }
    $active = (Invoke-Native powercfg.exe @('/getactivescheme') | Out-String)
    if ($active -match [regex]::Escape($state.PowerPlan)) {
        Invoke-Native powercfg.exe @('/setactive',$state.OriginalPlan) | Out-Null
    }
    Invoke-Native powercfg.exe @('/delete',$state.PowerPlan) | Out-Null
}
function Save-State($state) {
    New-Item -ItemType Directory -Force -Path $StateDir | Out-Null
    $state | ConvertTo-Json | Set-Content -Encoding UTF8 -Path $StatePath
}
switch ($Action) {
    'Check' { Check-Host }
    'Status' {
        Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue | Select-Object TaskName,State
        Get-ScheduledTaskInfo -TaskName $TaskName -ErrorAction SilentlyContinue | Select-Object LastRunTime,LastTaskResult,NextRunTime
        Check-Host
        & wsl.exe -d $Distribution --exec systemctl list-units 'yokefellow-node*.service' --all --no-pager
        & wsl.exe -d $Distribution --exec sh -c 'uptime; free -h; df -h /; ps -eo pid,comm,pcpu,pmem,rss --sort=-rss | head -n 15'
        if (Test-Path $StatePath) { Get-Content $StatePath }
        Write-Host 'For per-node synchronization and voting power use the existing Linux node.py health command.'
    }
    'Register' {
        Assert-Admin
        Check-Host
        if ((Test-Path $StatePath) -or (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue)) {
            throw 'Existing host registration detected. Review Status or Remove before registering again.'
        }
        Write-Host 'This registers a visible scheduled task to keep the selected WSL distribution alive.'
        Write-Host 'It does not install a chain, enable validator services, change networking, or copy keys.'
        if ($KeepAwake) { Write-Host 'AC sleep and hibernation will be disabled in a new power plan. Battery and screen settings remain inherited.' }
        if ($AtBoot) { Write-Host 'Unattended startup uses the distribution owner account and Windows Task Scheduler credential storage.' }
        if ((Read-Host 'Computer owner: type YES to approve these changes') -cne 'YES') { throw 'Cancelled.' }
        $state = [ordered]@{Owner=$Owner; Distribution=$Distribution; OriginalPlan=$null; PowerPlan=$null; AtBoot=[bool]$AtBoot}
        Save-State $state
        try {
            if ($KeepAwake) {
                $active = (Invoke-Native powercfg.exe @('/getactivescheme') | Out-String)
                $guidPattern = '[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}'
                $state.OriginalPlan = [regex]::Match($active,$guidPattern).Value
                if (-not $state.OriginalPlan) { throw 'Could not identify active power plan.' }
                $state.PowerPlan = [guid]::NewGuid().ToString()
                Save-State $state
                Invoke-Native powercfg.exe @('/duplicatescheme',$state.OriginalPlan,$state.PowerPlan) | Out-Null
                Invoke-Native powercfg.exe @('/changename',$state.PowerPlan,'Yokefellow Node Hosting') | Out-Null
                Invoke-Native powercfg.exe @('/setacvalueindex',$state.PowerPlan,'SUB_SLEEP','STANDBYIDLE','0') | Out-Null
                Invoke-Native powercfg.exe @('/setacvalueindex',$state.PowerPlan,'SUB_SLEEP','HIBERNATEIDLE','0') | Out-Null
                Invoke-Native powercfg.exe @('/setactive',$state.PowerPlan) | Out-Null
            }
            $exe = Join-Path $env:SystemRoot 'System32\wsl.exe'
            $taskAction = New-ScheduledTaskAction -Execute $exe -Argument "-d $Distribution --exec /bin/sleep infinity"
            $logon = New-ScheduledTaskTrigger -AtLogOn -User $Owner
            $settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -MultipleInstances IgnoreNew -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
            if ($AtBoot) {
                $boot = New-ScheduledTaskTrigger -AtStartup
                $credential = Get-Credential -UserName $Owner -Message 'Windows account password (not PIN). Required by Task Scheduler for unattended boot.'
                if (-not $credential -or $credential.UserName -ine $Owner) { throw 'Use the same Windows distribution owner account.' }
                Register-ScheduledTask -TaskName $TaskName -Action $taskAction -Trigger @($boot,$logon) -Settings $settings -User $Owner -Password ($credential.GetNetworkCredential().Password) -RunLevel Limited -Description 'Owner-approved Yokefellow WSL host keepalive' | Out-Null
                Remove-Variable credential
            } else {
                $principal = New-ScheduledTaskPrincipal -UserId $Owner -LogonType Interactive -RunLevel Limited
                Register-ScheduledTask -TaskName $TaskName -Action $taskAction -Trigger $logon -Settings $settings -Principal $principal -Description 'Owner-approved Yokefellow WSL host keepalive' | Out-Null
            }
            Start-ScheduledTask -TaskName $TaskName
            Write-Host 'Registered. Verify Status and perform an actual reboot acceptance test.'
        } catch {
            Write-Warning "Registration did not complete: $_"
            Write-Warning 'Run Remove to undo any partial task or power-plan changes.'
            throw
        }
    }
    'Remove' {
        Assert-Admin
        if (-not (Test-Path $StatePath)) { throw 'No owned registration record found. No changes made.' }
        $state = Get-Content $StatePath -Raw | ConvertFrom-Json
        if ($state.Owner -ine $Owner -or $state.Distribution -cne $Distribution) { throw 'Registration ownership mismatch.' }
        Write-Host 'This removes the host keepalive and restores the original power plan if the hosting plan is active.'
        Write-Host 'It preserves WSL, Linux services, node data and all signing keys. It does not stop an active validator.'
        if ((Read-Host 'Computer owner: type YES to remove') -cne 'YES') { throw 'Cancelled.' }
        if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
            Stop-ScheduledTask -TaskName $TaskName
            Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        }
        Restore-Power $state
        Remove-Item $StatePath
        Write-Host 'Host companion removed. Coordinate validator retirement separately before stopping or deleting a node.'
    }
}
