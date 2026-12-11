# Yokefellow graphical setup pilot. Windows PowerShell 5.1, trusted checkout.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[Windows.Forms.Application]::EnableVisualStyles()
$dist='Ubuntu-24.04'
$repo=$PSScriptRoot
$form=New-Object Windows.Forms.Form
$form.Text='Yokefellow Node Setup'
$form.Size=New-Object Drawing.Size(800,850)
$form.AutoScroll=$true
$form.StartPosition='CenterScreen'
function Label($text,$y){
 $c=New-Object Windows.Forms.Label
 $c.Text=$text; $c.Location=New-Object Drawing.Point(20,$y); $c.Width=740
 $form.Controls.Add($c)
}
function Field($text,$y){
 Label $text $y
 $c=New-Object Windows.Forms.TextBox
 $c.Location=New-Object Drawing.Point(20,($y+20)); $c.Width=740
 $form.Controls.Add($c); return $c
}
function Button($text,$x,$y,$w,$handler){
 $c=New-Object Windows.Forms.Button
 $c.Text=$text; $c.Location=New-Object Drawing.Point($x,$y); $c.Size=New-Object Drawing.Size($w,30)
 $c.Add_Click($handler); $form.Controls.Add($c)
}
function Confirm($message){
 [Windows.Forms.MessageBox]::Show($message,'Owner approval','YesNo','Question') -eq 'Yes'
}
function Note($message){$log.AppendText($message+[Environment]::NewLine)}
function Native([string]$exe,[string[]]$arguments){
 $out=& $exe @arguments 2>&1 | Out-String
 $code=$LASTEXITCODE
 if($code -ne 0){throw "$exe failed ($code): $out"}
 return $out
}
function Linux([string[]]$arguments){
 Native 'wsl.exe' (@('-d',$dist,'--user','root','--exec')+$arguments)
}
function Guest {
 $list=(Native 'wsl.exe' @('--list','--verbose')) -replace '\x00',''
 if($list -notmatch '(?m)^\s*\*?\s*Ubuntu-24\.04\s+\S+\s+2\s*$'){throw 'Ubuntu-24.04 must be installed under WSL 2.'}
 if((Linux @('ps','-p','1','-o','comm=')).Trim() -ne 'systemd'){throw 'Enable systemd in /etc/wsl.conf and restart the distribution. See WINDOWS.md.'}
 if((Linux @('uname','-m')).Trim() -ne 'x86_64'){throw 'Linux amd64 required.'}
}
function FilePath($path){
 if(-not(Test-Path -LiteralPath $path -PathType Leaf)){throw 'Select an existing file.'}
 (Linux @('wslpath','-a',(Resolve-Path -LiteralPath $path).Path)).Trim()
}
function Verify($path,$hash){
 if($hash -notmatch '^[0-9a-fA-F]{64}$'){throw 'Enter independently confirmed SHA-256.'}
 if((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ine $hash){throw 'Digest mismatch. Contact the coordinator.'}
}
function Guard($work){
 try{$form.Enabled=$false;$form.UseWaitCursor=$true;$form.Refresh(); & $work}
 catch{Note "ERROR: $_";[void][Windows.Forms.MessageBox]::Show([string]$_,'Setup stopped')}
 finally{$form.Enabled=$true;$form.UseWaitCursor=$false}
}
Label '1. Windows prerequisites (open PowerShell as administrator)' 10
Button 'Install WSL / Ubuntu 24.04' 20 34 240 {Guard {
 if(Confirm 'Install WSL and Ubuntu 24.04? A reboot and first-run setup may be required.'){
  Note (Native 'wsl.exe' @('--install','-d',$dist))
  Note 'Complete reboot and first-run Ubuntu setup before continuing.'
 }
}}
Button 'Check / install Linux tools' 275 34 240 {Guard {
 Guest
 if(Confirm 'Install Python, nftables and age in this distribution?'){
  Note (Linux @('apt-get','update'))
  Note (Linux @('apt-get','install','-y','python3','nftables','age'))
 }
}}
Label '2. Verified release and public identity (no staking or startup)' 80
$binary=Field 'Path to extracted Linux evmd executable' 105
$sha=Field 'Independent binary SHA-256' 155
$name=Field 'Assigned node moniker' 205
Label 'Node role' 255
$role=New-Object Windows.Forms.ComboBox
$role.Location=New-Object Drawing.Point(20,275);$role.Width=200;$role.DropDownStyle='DropDownList'
[void]$role.Items.AddRange(@('sentry','rpc','validator'));$role.SelectedIndex=0;$form.Controls.Add($role)
Button 'Prepare identity' 235 272 180 {Guard {
 Guest;Verify $binary.Text $sha.Text
 if($name.Text -notmatch '^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$'){throw 'Enter assigned moniker.'}
 if(Confirm 'Generate a new identity on this host? Existing identities will not be replaced.'){
  $script=FilePath (Join-Path $repo 'node.py')
  $bin=FilePath $binary.Text
  Note (Linux @('python3',$script,'prepare','--role',[string]$role.SelectedItem,'--moniker',$name.Text,'--binary',$bin,'--binary-sha',$sha.Text))
  Note 'Prepared. Export public enrollment and send to coordinator.'
 }
}}
Button 'Export public enrollment' 430 272 250 {Guard {
 Guest
 $identity=(Linux @('cat','/etc/yokefellow/prepared.json')) | ConvertFrom-Json
 $public=[ordered]@{}
 foreach($k in @('role','moniker','chain_id','evm_chain_id','binary_sha','node_id','consensus_address','consensus_public_key')){
  if($identity.PSObject.Properties.Name -contains $k){$public[$k]=$identity.$k}
 }
 if(-not $public.node_id -or -not $public.consensus_public_key){throw 'Incomplete public identity.'}
 $dlg=New-Object Windows.Forms.SaveFileDialog
 $dlg.Filter='JSON (*.json)|*.json';$dlg.FileName='yokefellow-enrollment.json'
 if($dlg.ShowDialog() -eq 'OK'){
  [IO.File]::WriteAllText($dlg.FileName,($public | ConvertTo-Json -Depth 8),(New-Object Text.UTF8Encoding($false)))
  Note 'Public enrollment exported. Never send the node home or wallet.'
 }
}}
Label '3. Final genesis and approved network configuration' 320
$gen=Field 'Path to final genesis.json' 345
$genSha=Field 'Independent genesis SHA-256' 395
$gas=Field 'Approved minimum gas price (yoke)' 445
$peers=Field 'Persistent peers (space separated)' 495
$extra=Field 'Validator: sentry IPv4 addresses; sentry: protected peer IDs' 545
Button 'Install approved node (stopped)' 20 600 280 {Guard {
 Guest;Verify $binary.Text $sha.Text;Verify $gen.Text $genSha.Text
 if($name.Text -notmatch '^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$'){throw 'Invalid moniker.'}
 if($gas.Text -notmatch '^[0-9]+(\.[0-9]+)?yoke$'){throw 'Invalid gas price.'}
 if(Confirm 'Install approved genesis using prepared identity? Node remains stopped pending firewall and launch approval.'){
  $script=FilePath (Join-Path $repo 'node.py')
  $bin=FilePath $binary.Text
  $g=FilePath $gen.Text
  $argsList=@('python3',$script,'install','--prepared','--role',[string]$role.SelectedItem,'--moniker',$name.Text,'--binary',$bin,'--binary-sha',$sha.Text,'--genesis',$g,'--genesis-sha',$genSha.Text,'--chain-id','yokefellow-1','--evm-chain-id','9653','--min-gas-prices',$gas.Text)
  foreach($p in ($peers.Text.Trim() -split '\s+')){if($p){$argsList+=@('--peer',$p)}}
  foreach($p in ($extra.Text.Trim() -split '\s+')){
   if($p -and $role.SelectedItem -eq 'validator'){$argsList+=@('--sentry-ip',$p)}
   if($p -and $role.SelectedItem -eq 'sentry'){$argsList+=@('--private-peer-id',$p)}
  }
  Note (Linux $argsList)
  Note 'Installed but stopped. Coordinator must review firewall and startup.'
 }
}}
Button 'Host status' 315 600 130 { Host-Control 'Status' }
Button 'Configure hosting' 455 600 150 { Host-Control 'Register' }
Button 'Remove hosting' 615 600 145 { Host-Control 'Remove' }
function Host-Control($action){
 $path=Join-Path $repo 'windows-host.ps1'
 $params=@('-NoExit','-File',('"' + $path + '"'),'-Action',$action,'-Distribution',$dist)
 if($action -eq 'Register'){
  if(Confirm 'Disable automatic sleep and hibernation while plugged in?'){$params+='-KeepAwake'}
  if(Confirm 'Start hosting before Windows sign-in? Task Scheduler requires the local account password.'){$params+='-AtBoot'}
 }
 Start-Process powershell.exe -ArgumentList $params -Verb RunAs
}
$log=New-Object Windows.Forms.TextBox
$log.Location=New-Object Drawing.Point(20,645);$log.Size=New-Object Drawing.Size(740,140)
$log.Multiline=$true;$log.ReadOnly=$true;$log.ScrollBars='Both';$form.Controls.Add($log)
[void]$form.ShowDialog()
