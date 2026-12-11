# Windows node hosting (pilot)

Use the existing Linux installer inside a dedicated WSL 2 Ubuntu distribution. The Windows companion manages only the host lifecycle. It does not enroll a validator, install a binary, enable a service or open firewall ports. Run only on a computer whose owner has agreed to host a node.

## Owner setup

1. Enable hardware virtualization, install WSL 2 and Ubuntu 24.04 LTS, enable systemd and confirm it starts as PID 1. Keep the host updated, use Ethernet and disk encryption where available. Do not store node keys on Windows shared mounts. See the [Linux node guide](README.md).
2. Use a reviewed checkout of this repository. In PowerShell under the account that owns the WSL distribution, run:

~~~powershell
.\deploy\node\windows-host.ps1 -Action Check -Distribution Ubuntu-24.04
~~~

Use the actual distribution name from wsl -l -v. Verify hardware capacity and available physical disk space. Do not confuse virtual Linux disk capacity with free host storage.

3. A network operator must supply the reviewed release and independent checksums, exact genesis when approved, role-specific peers, network and firewall plan. For a founding validator, prepare a fresh identity on its final host using the Linux guide; do not copy founder keys. Complete enrollment before startup. A public RPC or sentry also needs verified external reachability. WSL NAT, Windows firewall, router configuration and IPv6 must be checked separately; this companion makes no network changes.
4. After the operator reviews configuration and firewall, enable the intended Linux node service and health timer as documented in the Linux guide.
5. Open an administrator PowerShell window as the same Windows account and register the visible Windows scheduled task. Optional KeepAwake creates a separate power plan that prevents automatic AC sleep/hibernation. Optional AtBoot uses Windows Task Scheduler's local credential prompt and storage; without it, the task starts only after the owner signs in. Neither option is implicit.

~~~powershell
.\deploy\node\windows-host.ps1 -Action Register -Distribution Ubuntu-24.04 -KeepAwake -AtBoot
.\deploy\node\windows-host.ps1 -Action Status -Distribution Ubuntu-24.04
~~~

The owner must type YES. No credentials are sent to Yokefellow. Windows Hello PIN is not the account password. If unattended execution fails, check task history and account policy; do not run WSL under SYSTEM or a different user. Screen timeout and battery policy remain inherited; laptop lid behavior is unchanged. Keep the laptop ventilated and plugged in. Explicit sleep, shutdown and updates can still interrupt service.

The task runs a foreground WSL keepalive, rather than relying on systemd alone to keep WSL alive. Linux service recovery remains bounded and respects approved upgrade guards. Windows task restarts are also bounded.

## Owner status and removal

Status reports Windows task state, CPU/core count, RAM, physical storage, Linux resource usage and node service status. Use Linux node.py health for chain identity, height, synchronization, peers and voting power. No telemetry is sent. Arrange off-host monitoring separately.

~~~powershell
.\deploy\node\windows-host.ps1 -Action Remove -Distribution Ubuntu-24.04
~~~

Removal unregisters the companion task and removes its dedicated power plan, restoring the previous plan if the hosting plan is still active. It preserves the distribution, node services, chain state and consensus keys. Coordinate retirement and quorum before stopping an active validator. Never delete or restore validator signing state casually. A partial registration can also be removed using this command; if the power plan was not created, manual cleanup may be required.

## Acceptance (not yet performed)

Test on a disposable WSL 2 host before enrolling real validators: WSL version and systemd checks; consent cancellation; register without power changes; power plan creation and restoration; no-login boot and actual Windows update/reboot; task recovery; Linux service recovery and upgrade guard; host and guest resource usage; external connectivity; removal and partial failure cleanup. Verify sustained node synchronization and independent failure domains. This pilot is not a production release or one-click chain installer. No CI run is required for this documentation change.
