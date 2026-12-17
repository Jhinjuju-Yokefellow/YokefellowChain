# Independent Linux node deployment

This is executable deployment infrastructure, not a replacement consensus protocol or a simulation. The installer supports the prepared permanent mainnet identity (working Cosmos ID yokefellow-1 / EVM 9653) as well as devnet. Mainnet is not launched; use only an explicitly approved release and final genesis. See [mainnet release](../../docs/mainnet-release.md) and [founding validators](../../docs/founding-validators.md). Do not apply a fresh install over existing WSL or prepared node homes. Prefer one voting validator per independent host. Named co-hosted roles and the explicit temporary desktop bootstrap flag are supported, but do not create independent failure domains. Ubuntu 24.04 or equivalent with systemd, Python 3.11+, nftables, age, and nginx for public RPC. Verify release provenance independently; a checksum is integrity, not identity.

## Roles and network

- Validator: signs consensus using its unique generated Ed25519 key. Two or more trusted sentries across independent failure domains are the recommended default; peer discovery off. Reviewed alternatives may use trusted shared peers or outbound-only connectivity. No EVM JSON-RPC, API or gRPC listener. Private network address, never advertise it publicly. Ideally run sentries across independent failure domains and connect over private links or WireGuard.
- Sentry: non-voting full node; public P2P, persistent links to protected validator(s) and other network peers. Hide validator node IDs using private_peer_ids. No public RPC. Firewall and cloud security group must restrict SSH to administrators.
- RPC: non-voting full node with EVM HTTP on loopback; nginx TLS proxy is the only public query/transaction endpoint. Only eth,net,web3 namespaces, no personal/debug/admin/txpool, no websocket access in initial proxy. Explicitly configure website CORS for the approved origins if cross-origin access is required. Do not expose Comet RPC or gRPC for public use. Operator CLI can reach loopback via an authenticated SSH tunnel.
- Consensus voting power, not machine count, governs safety and liveness. Keep each independent operator below one third; this is a deployment policy, not an enforced staking cap.

## Prepare and install

Copy the reviewed evmd executable, its independently verified SHA256, and **only the exact public genesis.json** to each host. Never copy node_key.json, priv_validator_key.json, priv_validator_state.json, keyrings or databases from the existing WSL devnet. Verify chain genesis checksum on each host. Gather persistent peer IDs from existing trusted peers (comet show-node-id); the installer prints new IDs. Sentries can be installed before the validator using known public peers without private IDs initially. After installing the validator (but before starting it), stop each sentry and use the sentry-peers command below to add the protected validator ID and persistent peers. Do not expose a validator while peers/firewalls are incomplete.

Prepare a founding validator on its final host (does not start a service):

The installer runs evmd setup commands as the dedicated service user from its own staging or node home, even if the administrator invokes the installer from a root-only directory. Keep successful prepared identities; do not regenerate keys to apply an installer-only correction.

~~~bash
sudo python3 deploy/node/node.py prepare --role validator --moniker my-validator --binary /tmp/evmd --binary-sha "$BINARY_SHA"
~~~

Share only `/etc/yokefellow/prepared.json` (public enrollment); preserve the prepared directory. Use `install --prepared` with that same role and moniker. For independent validators use the recommended sentry configuration or the reviewed alternative below. Example on a new RPC host after final release approval (replace placeholders with verified values):

~~~bash
sudo apt-get update
sudo apt-get install -y python3 nftables age nginx
cd YokefellowChain/deploy/node
sudo python3 node.py install \
  --role rpc --moniker rpc-east \
  --binary /tmp/evmd --binary-sha "$BINARY_SHA" \
  --genesis /tmp/genesis.json --genesis-sha "$GENESIS_SHA" \
  --chain-id yokefellow-1 --evm-chain-id 9653 \
  --min-gas-prices "$MIN_GAS_PRICES" \
  --peer "$PEER_ID@$PEER_HOST:26656"
~~~

Validator variant: --role validator, two or more --peer arguments pointing to its sentries, and corresponding --sentry-ip arguments containing the actual IPv4 source addresses seen by the validator. Reviewed alternative: `--validator-network reviewed` with at least one trusted `--peer`, optional `--sentry-ip` for explicitly allowlisted inbound sources, and no public external address. Without an inbound allowlist the validator binds P2P to loopback and rejects external inbound P2P; it initiates outbound persistent connections. The operator must demonstrate connectivity, DDoS protection, monitoring and recovery before genesis. No public RPC is required. Sentry variant: --role sentry, --peer for trusted connectivity, and --private-peer-id for each already known protected validator ID. For a newly installed validator, update each sentry before bringing that validator online:

~~~bash
sudo systemctl stop yokefellow-node.service
sudo python3 /usr/local/lib/yokefellow/node.py sentry-peers \
  --peer "$PUBLIC_PEER" --peer "$VALIDATOR_ID@$VALIDATOR_PRIVATE_IP:26656" \
  --private-peer-id "$VALIDATOR_ID"
sudo systemctl start yokefellow-node.service
~~~

Retain all other required persistent peers and private IDs in this command; it replaces the lists. Public roles may set --external-address DNS:26656. Installer refuses existing node homes, verifies binary/genesis digests, generates fresh keys, validates genesis, sets owner-only node home permissions and installs hardened systemd units. No process is started automatically. Run only after existing peers are reachable from the new host (the local WSL peers are not public bootstrap nodes). Existing installations need coordinated config maintenance, not a second install.

Review /etc/yokefellow/firewall.nft; it is a narrow additional nftables filter, not a replacement firewall. Check it with `sudo nft -c -f /etc/yokefellow/firewall.nft` then apply once with `sudo nft -f /etc/yokefellow/firewall.nft`. Make this table persistent using the host's firewall management without flushing other rules. Validate both cloud firewall and host firewall from another machine: validator TCP 26656 allowed only from sentry IPs, public roles TCP 26656 allowed for peers, RPC host HTTPS 443 allowed, SSH restricted to admin addresses, all raw RPC/admin/metrics ports denied externally. The generated table does not manage SSH or cloud security groups. Avoid public IPv6 bypasses; validator peer allowlist is IPv4 only.

~~~bash
sudo systemctl enable --now yokefellow-node.service yokefellow-health.timer
sudo journalctl -u yokefellow-node.service -n 80 --no-pager
sudo -u yokefellow python3 /usr/local/lib/yokefellow/node.py health
~~~

For RPC install nginx-rpc.conf after substituting DNS/certificate paths and provisioning TLS; run nginx -t before reload. Add a second independent RPC host and load balancer when ready. Verify JSON-RPC chain ID and genesis fingerprint from the client, compare a fixed finalized block/app hash with another independent trusted node. Do not trust only matching chain IDs. Historical sync starts from genesis, no untrusted snapshot/state sync by default; keep old release binaries to replay earlier upgrades.

## Validator enrollment and keys

Consensus keys (on validator) are distinct from the funded operator wallet used for staking/governance. No operator wallet is installed on the validator. The current installer uses filesystem-protected local consensus keys, not an HSM; remote signing with independent anti-double-sign state must be evaluated and implemented before a real-funds launch. One consensus key on exactly one host. Do not clone validator disks or start a backup under the same key. Disable VM snapshots that can roll back live sign state. Use full-disk encryption and dedicated host access; don't expose the private keys. The service user is unprivileged and the binary and release config are root-owned. Host compromise can still steal the consensus key.

Once synchronized and independently verified, generate the **public** unsigned registration file:

~~~bash
sudo -u yokefellow python3 /usr/local/lib/yokefellow/node.py validator-file \
  --moniker my-validator --amount 100000000000000000000yoke \
  --commission-rate 0.10 --commission-max 0.20 --commission-change 0.01 \
  --min-self-delegation 1 > validator.json
~~~

The amounts and commissions above are test examples, not new mainnet policy. Transfer only validator.json to the operator's separate wallet machine. Verify the consensus public key fingerprint over a trusted channel. Use the operator account with a secure local keyring or supported hardware signer (verify signing compatibility), not the devnet test keyring. Use evmd tx staking create-validator validator.json with explicit chain ID, a trusted RPC via tunnel, funded operator account, reviewed gas/fee and user confirmation. Confirm finalized code 0 and bonded status plus active voting power at the same height on independent nodes. No automatic stake or transaction broadcast is performed by this installer.

## Monitoring, upgrades and recovery

The systemd timer checks local chain identity, synchronization, block freshness, peers, voting power and disk headroom once per minute. Prometheus on loopback can be scraped through a private authenticated tunnel/agent. Journal failures are local signals, not external alert delivery; deploy off-host alerting and monitor cross-node height/app hash agreement, signing misses, slashing/jailing, disk trends, certificate expiry and endpoint availability. A validator with zero power may be waiting for enrollment; zero power after enrollment needs investigation. Disk usage grows with archive retention; size actual capacity before launch.

The service restarts on ordinary process failures, bounded by systemd start limits. It holds a process lock for its node home and validates genesis and binary checksums. At an upgrade, the old SDK writes data/upgrade-info.json. The next supervisor attempt refuses to restart with an unapproved plan (exit 78); no auto-download or unsafe skip. When governance and the actual marker agree, stop the node, verify reviewed release checksum independently, then:

~~~bash
sudo python3 /usr/local/lib/yokefellow/node.py upgrade \
  --name yokefellow-spot-public-queries-v1 --height 21117 \
  --binary /tmp/evmd-new --binary-sha "$NEW_SHA"
sudo systemctl start yokefellow-node.service
~~~

The height above is a historical devnet example only; use actual approved plan on the distributed network. All validators must coordinate; this command does not itself confirm governance passage from an independent RPC. Release metadata remains root-controlled; approval is an explicit operator action, and old binary remains intact. Do not switch ahead of the marker or restore old executable after a committed upgrade. If a node missed historical upgrades, use the correct sequential releases during replay.

For a consistent encrypted offline backup, explicitly stop **one** node at a time only if quorum remains safe (do not take down enough voting power to halt consensus). Save to a distinct encrypted/controlled destination using an age public recipient whose decryption key is held separately offline:

~~~bash
sudo systemctl stop yokefellow-node.service
sudo python3 /usr/local/lib/yokefellow/node.py backup \
  --recipient "$AGE_PUBLIC_RECIPIENT" --output /mnt/backup/node.tar.age
sudo systemctl start yokefellow-node.service
~~~

Verify backup checksums, test decryption and restore **on an isolated offline machine**, and store copies securely. A validator backup contains its private consensus key and sign state: it is never an automatic failover image. Never restore an old sign state for a key that may have signed more recent blocks. For disaster recovery, fence the failed host/signer definitively; recover proven latest signing state with operator-approved procedure or start a new full node with fresh consensus key and register/retire the lost validator through staking. Non-validator RPC/sentry nodes can generally be rebuilt from genesis without keys. The process lock is local only, not distributed fencing. No automated validator restoration is included because it cannot safely establish exclusive key ownership after a host failure.

## Acceptance before mainnet

Deploy independent hosts, confirm all peer and firewall paths including IPv6, exercise join and signed registration, confirm agreement and voting power, simulate loss of one host without quorum loss, recover a non-validator from a backup or genesis, verify restart guard with a scheduled upgrade, and audit consensus-signing custody, network access, RPC load limits and failure modes. These are deployment acceptance criteria, not claims of tests already passed. No modification to the pending local upgrade or existing WSL node state.
