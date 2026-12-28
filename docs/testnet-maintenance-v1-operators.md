# Testnet-2 maintenance upgrade v1

**Binary staging only. No activation height is authorized by this document.**

- Chain: `yokefellow-testnet-2` (EVM ID 9653002).
- Upgrade plan: `yokefellow-validator-maintenance-v1`.
- Current genesis SHA-256: `59704af44b8d33eb2ae6aeddde91282dc4ea78cc8f8e2be0ceb8ea5e507764fd`.
- Prior RC.3 executable SHA-256: `5be95e41101ea9afba729f6d10fdf776a56aabecd7a5ce278f1f2d415c7fa4ad`.
- Maintenance v1 Linux AMD64 executable SHA-256: `9dec9655be3ecb7c39c9ad261a38123b70d4ed093783d13bdadaad1d0ef5967e`.
- Native source: `210bc1871349d8714749c4c2620e3a3c33eb1a9a`.
- Build: [52339501282](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/actions/runs/52339501282).
- Full process rehearsal: [52341230947](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/actions/runs/52341230947).

## What was verified

The exact released RC.3 executable initialized a disposable 14-validator chain. Actual governance passed a named software upgrade, old processes halted on the approved boundary, and the checksummed new executable resumed the same databases. All nodes agreed on finalized block/app hashes, original block one, voting power and supply. One validator with five pre-existing missed votes entered maintenance, after observed removal was stopped, and the other thirteen continued. A second pause was rejected. The first validator returned to active consensus with the same five missed votes, no change in jail status and preserved signing history. The separate native keeper suite exercised the original 18-validator fixture (including five maintenance exits), stake-weighted safety and the testnet-only rolling onboarding attestation. The multi-process test did not exercise an actual newly admitted rolling validator; that is a live testnet acceptance task. Expedited main-chain voting was not simulated by the shorter disposable ordinary vote. No mainnet activation or real token value is implied.

## Stage now (do not stop or change your live service)

```bash
mkdir -p "$HOME/yokefellow-maintenance-v1"
cd "$HOME/yokefellow-maintenance-v1"
curl -fLO https://github.com/Jhinjuju-Yokefellow/YokefellowChain/releases/download/v1.0.0-testnet.maintenance.1/yokefellow-testnet-maintenance-v1-linux-amd64.tar.gz
curl -fLO https://github.com/Jhinjuju-Yokefellow/YokefellowChain/releases/download/v1.0.0-testnet.maintenance.1/SHA256SUMS
sha256sum -c SHA256SUMS
tar -xzf yokefellow-testnet-maintenance-v1-linux-amd64.tar.gz
cd yokefellow-testnet-maintenance-v1-linux-amd64
printf '%s  evmd\n' 9dec9655be3ecb7c39c9ad261a38123b70d4ed093783d13bdadaad1d0ef5967e | sha256sum -c -
```

Report your moniker, verified new binary checksum, last finalized height and readiness. Keep RC.3 running. Do not run init, generate new consensus keys, replace your genesis, edit sign state, change peers, reset data, or start the new binary yet.

## Governance and coordinated switch

1. Independently review the proposal ID, requested height and binary hash after the coordinator publishes them, and vote with your funded operator wallet. The live x/gov parameters determine voting duration and thresholds.
2. Keep every validator running RC.3 until the on-chain proposal has passed, the plan is verified, the scheduled boundary is reached, and the old application writes `data/upgrade-info.json` with the exact approved plan and height. The installer refuses early replacement. Do not act merely on a wall-clock estimate.
3. After the actual marker exists, stop the old service and verify it is stopped. Verify the marker and staged binary hash independently. Keep the original executable, databases, config and consensus sign state intact. Never run a cloned or duplicate signer.
4. Official default installation (replace the two example shell variables with the actual agreed height and staged path):

```bash
sudo systemctl stop yokefellow-node.service
sudo cat /var/lib/yokefellow/node/data/upgrade-info.json
# Set HEIGHT from the passed on-chain plan; STAGED from the absolute staged binary path.
sudo python3 /usr/local/lib/yokefellow/node.py upgrade \
  --name yokefellow-validator-maintenance-v1 --height "$HEIGHT" \
  --binary "$STAGED" \
  --binary-sha 9dec9655be3ecb7c39c9ad261a38123b70d4ed093783d13bdadaad1d0ef5967e
sudo systemctl start yokefellow-node.service
```

   For a named instance use your existing instance name and slot (the same as the installed service). The command is `sudo python3 /usr/local/lib/yokefellow/node.py --instance "$INSTANCE" --slot "$SLOT" upgrade ...` and the service is `yokefellow-node-$INSTANCE.service`; the marker is under `/var/lib/yokefellow-instances/$INSTANCE/node/data/upgrade-info.json`. Operators with their own supervisors must ensure the old process is stopped and switch only the executable in that supervisor; preserve the exact same original home, chain identity and flags. Do not use unsafe-skip-upgrades. If anything fails, preserve logs and state and contact the coordinator; never roll back a signer to stale data or switch to RC.3 after an upgrade has committed.

5. Verify on the private local RPC with the same binary and existing node configuration: `evmd query upgrade applied yokefellow-validator-maintenance-v1 --node tcp://127.0.0.1:<your-rpc-port>`. Compare finalized height, block/app hash, original block one and active consensus power with other independent validators. Report the result. Do not use the maintenance function until the coordinator confirms the upgrade and normal block production.

## Maintenance operation after activation

Authenticated native operator-wallet commands use single 1-atomic-yoke self-transfer memos `yokefellow:maintenance:v1:report:0` and `yokefellow:maintenance:v1:resume:1` for the first maintenance cycle. The first accepted report increments generation from zero to one; the next accepted report increments from one to two, and so on. Use the recorded generation, not a guess. An accepted report is not immediately effective. Wait for the finalized `yokefellow_maintenance_accepted` and `yokefellow_maintenance_effective` events and observed removal from active consensus; merely seeing a successful transaction is insufficient. Confirm phase `maintenance` on a trusted node serving `GET /yokefellow/validator-maintenance/v1/status` (REST must be enabled on that node). The protocol rejects reports that would leave fewer than 13 active validators or fail the voting-power safety checks. Actual faults, including double-signing, remain subject to native slashing. Offline maintenance counts for participation assessment; it does not erase prior missed votes. After maintenance, start the original node with its original keys and state and wait for synchronization before requesting resume. Wait for observed recovery/active membership (or eligible standby if there is no place). This release provides the native operation and status endpoint, not a graphical button.

## Rolling admission

Testnet-2 verified onboarding can authorize a rolling candidate without mainnet's 30-day/95% qualification. The existing operator consent, reserve, funded registration, self-bond, independent identity and fault checks still apply. Mainnet requirements are unchanged. New nodes replay RC.3 and the reviewed sequential upgrade at the marker; do not create a different genesis. Do not send real assets or share any private key/recovery words.
