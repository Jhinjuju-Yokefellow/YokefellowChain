# Coordinated genesis start (testnet and mainnet)

Use this procedure with the verified release and the existing template/assemble
workflow. It adds **no changes to consensus or the binary**, and no automation
which can start validators, spend YES or approve a live launch.

## Before the submission deadline

1. Confirm the exact UTC genesis time and signing/submission cutoff. Allow at
   least 24 hours between *actual publication* and genesis, with additional time
   for assembly, verification, communication and any corrective work. Preserve
   the agreed provisioning notice. Avoid committing to an unverified launch date.
2. Review the selected public roster, company identity, allocations and approved
   isolated peers. Testnet-2 uses RC.3; the mainnet candidate is separate. Export
   the correct spec from the coordinator, generate the approved unsigned
   template with mainnet_genesis.py, verify its SHA-256 independently and issue
   gentx links for that exact fingerprint. A time change alters the template
   fingerprint; re-review specs and affected gentx approvals/submissions.
3. Collect at least two independently reviewed, public non-voting sentry or
   bootstrap peer endpoints, each in `node_id@host:port` format on its own line.
   Check actual DNS/IP ownership, reachability, consent and firewall configuration
   out of band. Never publish voting-validator IPs or private sentry links.
   Public DNS syntax is not proof it resolves to a public endpoint.

## Assemble and prepare the package

After collecting approved gentxs for the exact roster, run the existing assembler
with the reviewed binary and require its module validation to pass. Verify full
signature acceptance and fully funded InitChain in an isolated non-signing
validation environment with no operator signing keys or production peer routes;
offline structural and module tests alone are insufficient.

From the reviewed chain checkout, using actual files and independently verified
checksums (all names below are placeholders):

~~~sh
python3 scripts/package_genesis.py \
  --network testnet \
  --empty-template empty-init.json \
  --unsigned-template approved-unsigned.json \
  --template-sha "$APPROVED_TEMPLATE_SHA" \
  --spec approved-testnet-spec.json \
  --genesis assembled-genesis.json \
  --binary /path/to/verified/evmd \
  --binary-sha "$APPROVED_BINARY_SHA" \
  --build-manifest /path/to/verified/manifest.json \
  --peers reviewed-public-sentries.txt \
  --public-peers-reviewed \
  --output testnet-final-package
(cd testnet-final-package && sha256sum -c SHA256SUMS)
~~~

For mainnet select `--network mainnet` and the separately approved source,
binary, genesis, signer identities and peers. The packager reconstructs the
unsigned template from the fresh initialization template and spec; compares
the actual signed-template digest; reattaches every embedded gentx through the
existing assembler and checks exact structural equality; validates the final
genesis with the reviewed binary; rejects private IP literals, direct voting
validator endpoints and fewer than two distinct public sentries. It writes only
genesis.json, peers.txt, manifest.json, STARTUP.md and SHA256SUMS to a new
directory. It does not copy signer files or the binary, verify live signatures,
or prove application initialization or live networking.

Publish the unchanged files and authenticated checksum on the agreed release
channel **at least 24 hours before genesis** with the separate verified binary
archive/link. The script enforces a minimum 24 hours at preparation; the
coordinator must confirm real publication time separately. The manifest contains
a planned target-bond roster for readiness accounting, not observed consensus power.

## Readiness and go/no-go

- Install with the same prepared testnet instance/slot (or verified separate
  mainnet identity) and exact genesis/binary fingerprints. Do not start the
  signing service, reset state or copy keys. Read the generated STARTUP.md and
  official installer guide. Run the local preflight audit, verify clock sync,
  required outbound/routes/firewall configuration and confirm availability.
- Import manifest.json into the authenticated Launch readiness tab on the
  coordinator. Record actual publication and each operator's checks, using
  verified evidence. Require fresh individual confirmations within two hours
  of the decision; record the one-hour go/no-go check. Proposed coordinator
  readiness target: 90% of planned voting weight (18/20 if 19 supported and one
  company have equal target weight), not the consensus minimum.
- CometBFT v0.39.3 sleeps before opening RPC and P2P listeners
  ([upstream code](https://github.com/cometbft/cometbft/blob/v0.39.3/node/node.go#L616-L665)).
  Don't request impossible pre-genesis live peer counts. Confirm configuration,
  clock, installation and availability before start; check actual peers after
  genesis. Arrange a common operator communication channel.
- Only after a recorded go plus explicit separately communicated launch
  authorization, instruct operators to start the exact installed service. If
  no-go, do not start. If already armed, communicate stop immediately and
  obtain confirmations before genesis. The coordinator does not control nodes.
- At genesis, verify actual initialized voting power, independent peer
  connectivity, first commits, common height/block/app hashes and continuous
  production. A block requires strictly more than two-thirds actual voting
  power. Monitor signing misses, jailing, disk, fees and external connectivity.
  Keep sufficient operator coverage; avoid planned interruptions below quorum.
- If publication is late, readiness is insufficient, or artifact changes are
  required, stop and coordinate a revised approved template/package/time.
  NEVER casually replace genesis, reset or reuse signing state once a validator
  has signed or a block has been committed. Escalate to incident recovery.

This procedure does not waive the existing testnet acceptance period (including
the seven-day service milestone and eight-day settlement observation), launch
gates, operator approvals, or mainnet review. No actual time is set here.
