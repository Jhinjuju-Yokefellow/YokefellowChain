# Production direct IBC relayer

Prepared, not activated. The independent two-chain rehearsal passed [run 48469386008](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/actions/runs/48469386008), with Hermes 1.13.2+65c4cf8, yoke/cosmos address interoperability, restart and timeout recovery. Actual Injective interoperability is unverified. Per founder direction, no permanent testnet is required; defer the external-network acceptance gate to after genesis, before real USDC market activation.

## Prepare offline

Use Python 3.11+ on the intended Linux/WSL relayer host. No GitHub Actions required.

```bash
python3 -m unittest discover -s chain/mainnet/relayer -p 'test_*.py' -v
```

Install Hermes 1.13.2 from a reviewed, authenticated release or reviewed source at ~/.local/bin/hermes. Independently authenticate the executable checksum; the previous workflow archive hash is not proof of authenticity. Copy only the following public configuration templates, not any disposable rehearsal state:

```bash
umask 077
mkdir -p ~/.config/yokefellow-relayer ~/.local/lib/yokefellow-relayer ~/.local/state/yokefellow-relayer/keys ~/.config/systemd/user
cp -n chain/mainnet/relayer/profile.example.json ~/.config/yokefellow-relayer/profile.json
cp chain/mainnet/relayer/manage.py ~/.local/lib/yokefellow-relayer/
cp chain/mainnet/relayer/*.service chain/mainnet/relayer/*.timer ~/.config/systemd/user/
```

The example deliberately leaves endpoints, signer addresses, minimum balances, Injective fee and signing parameters, checksum and permanent path identifiers unfilled. Confirm the actual Injective gas price (atomic inj), signing protobuf type, unbonding/trusting period and live RPC/gRPC/WebSocket transport before filling them. Use two new dedicated accounts, never treasury, exchange authority, validator keys or rehearsal keys. Keep mnemonics and private key files offline and local; do not paste them into chat, commit them or include them in logs. Hermes stores private keys on disk: use a dedicated OS account, 0700 directories, 0600 files, encrypted storage and restricted backups.

After filling bootstrap parameters locally, render:

```bash
python3 ~/.local/lib/yokefellow-relayer/manage.py render \
  --profile ~/.config/yokefellow-relayer/profile.json \
  --config ~/.config/yokefellow-relayer/hermes.toml \
  --keydir ~/.local/state/yokefellow-relayer/keys
```

Bootstrap disables all automatic relaying and channel creation workers. Rendering refuses to overwrite an existing file. Review the exact account and parameters before manually importing each dedicated local signer using Hermes keys add; Ethereum derivation uses m/44'/60'/0'/0/0. Do not use JSON keys list in a terminal or logs because it can include private keys. The preflight consumes it privately in memory, returning only the public signer comparison. Never enable any service or fund an account without the founder's approval.

## After genesis

Confirm production finality, independently review RPC endpoints, fund only the authorized relayer gas accounts, then run preflight:

```bash
python3 ~/.local/lib/yokefellow-relayer/manage.py preflight \
  --profile ~/.config/yokefellow-relayer/profile.json \
  --config ~/.config/yokefellow-relayer/hermes.toml \
  --hermes ~/.local/bin/hermes
```

Review full Hermes health-check output as well as the script report. Review existing clients/connections/channels before approving any transaction; use the independent rehearsal runbook for manual channel creation. Record chain IDs, both client/connection/channel IDs, open unordered ICS-20 channel states, and evidence hash. Do not assume channel-0. Set mode=active and fill path fields and evidence SHA-256 only after explicit approval. Archive the bootstrap config to a restricted directory; render a new config at its original location. Preflight independently checks both directions of the configured path, active clients, latest block age, public signers and gas reserves. Verify the recorded path and evidence manually as well; the evidence hash field is a declaration, not automatic evidence retrieval or proof validation.

## Start only after path approval and successful live preflight

On a Linux/WSL host with a functioning systemd user manager (verify first), the provided units give bounded automatic restart and a five-minute monitoring timer. The service refuses bootstrap profiles; flock prevents two local service processes, not competing signers on different hosts.

```bash
systemctl --user daemon-reload
systemctl --user start yokefellow-hermes.service
systemctl --user start yokefellow-hermes-monitor.service
systemctl --user enable --now yokefellow-hermes-monitor.timer
journalctl --user -u yokefellow-hermes.service -u yokefellow-hermes-monitor.service
```

Enable the relayer at boot only after successful live operation and verify the intended user's lingering/systemd lifecycle. Telemetry is bound to 127.0.0.1:39001; monitoring reports local endpoint reachability, RPC freshness, signer balance, active clients, path consistency and backlog. Nonzero status marks a failed check in the journal. No remote notification destination or alert collector is configured; provision one and test alert delivery before unattended operation. Also review Hermes telemetry for transaction errors and proactive client expiry warnings; the monitor currently detects inactive clients, not time-to-expiry. JSON response shapes and service units have not been validated against actual Injective or the production host.

For outages, stop the service before failover, confirm the backup RPC is on the same chain and has the required historical proofs, regenerate a reviewed config and rerun preflight. Never operate simultaneous relayers with the same signing sequence. Clear only the approved channel; expired/frozen clients require reviewed recovery, not blind resets. Verify a minimal approved real USDC transfer and return, issuer provenance, supply and canonical registration through governance before enabling market trading.

References: https://hermes.informal.systems/documentation/configuration/description.html ; https://hermes.informal.systems/documentation/commands/keys/index.html ; https://hermes.informal.systems/documentation/commands/queries/channel.html ; https://hermes.informal.systems/documentation/commands/queries/packet.html
