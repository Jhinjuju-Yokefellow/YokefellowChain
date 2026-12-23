# Mainnet release and genesis

**Pre-genesis. Do not start a permanent node until the final genesis and release have been explicitly approved.**

## Source and evidence

The archived RC3 prerelease supports the former program and must not be used for the revised 19-operator, 750,000 YES genesis. RC4 is pending verification and release. RC3 previously packaged the exact Linux amd64 binary from [RC3 offline verification](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/actions/runs/49672449314) (source `b0b0bd0dd8c8169520a1b1a7fd9d83a8d83e7e92`). All eight supported genesis configurations, keeper and signed transaction regressions, fee policy, governance codec, build and installer tests passed. The release is for isolated rehearsal, not permanent genesis. Download the archive and checksums from the [RC3 pre-release](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/releases/tag/v1.0.0-rc.3); follow the [onboarding guide](founding-validator-package.md).

Production source overlays: `chain/source/evmd/`. Upstream pin: `b700a9e3c674efde774304da7528bc75c6652582`. Build:
```bash
sudo apt-get install -y protobuf-compiler
bash scripts/bootstrap-upstream.sh
python3 scripts/mainnet_prepare.py
cd .sandbox/yokefellow-mainnet
make build
sha256sum build/evmd
```
This builds an isolated production worktree; no chain starts.

## Genesis procedure

Keep existing prepared identities and signing state intact. Independent operators generate their own identities on their own hosts. Changing a genesis validator requires an updated agreed specification and affected gentxs, then reassembly and validation; do not copy founder keys.

Use [profile.json](../chain/mainnet/profile.json) and [genesis-input.example.json](../chain/mainnet/genesis-input.example.json) as schemas, not final allocations. The [founding independence program](founding-independence-program.md) defines the candidate allocations. Complete the verified identities, fixed protocol funding module account, explicit allocations, 1 YES supported self-bonds, 750,000 YES company self-bond and 750,000 YES total initial stake per validator, approved commissions and UTC time. The assembler produces a candidate and public funding plan. The production binary executes the treasury delegations during InitChain; the RC4 candidate must pass the expanded-size verification. No public launch until fully funded initialization, voting power and independent quorum are verified. No test USD or USDC at genesis.

For isolated rehearsal use a freshly prepared disposable host and export only its public empty genesis template:
```bash
sudo cat /var/lib/yokefellow/.prepared/config/genesis.json > mainnet-empty-template.json
python3 scripts/mainnet_genesis.py template --template mainnet-empty-template.json --spec genesis-input.json --funding-plan unsigned-funding-plan.json --output unsigned-genesis.json
```
Each operator signs its own create-validator gentx with a separate staking wallet against that template. Collect only signed public transactions. Set the bash array GENTX_ARGS to one --gentx path pair per approved operator (no wildcard or unreviewed files). Assemble:
```bash
python3 scripts/mainnet_genesis.py assemble --template mainnet-empty-template.json --spec genesis-input.json --binary ./evmd ${GENTX_ARGS[@]} --funding-plan candidate-funding-plan.json --output genesis-candidate.json
sha256sum genesis-candidate.json
```
The assembler checks identities, bonds, commission, allocations and module validation; independent agreement on the final digest and successful InitChain/consensus are separate. Do not start from an unsigned or unapproved candidate.

## Recovery and state preservation

The founding program requires state-preserving node backups, including application state, the original genesis and separately secured signing state. Genesis export and zero-height restart are disabled for initialized founding-program state until a complete export/import implementation is reviewed. Do not use genesis export as a disaster recovery procedure. Ordinary wallet transfers to the founding module are not supported; actual matured program principal is reconciled and credited into its originating restricted revolving reserve.

## Infrastructure and release coordination

Use independently operated voting validators with protected peer connectivity, public sentries and separate HTTPS RPC. A multi-process single-host setup is not independent quorum. Preserve existing signing identities and state; never copy live signing keys.

Use the [node operator guide](../deploy/node/README.md) with final signed/attested binary and genesis digests, actual peer lists and reviewed gas configuration. Establish an authenticated release channel, operator contacts and launch window. Verify firewall/sentry access and HTTPS RPC externally. Coordinate service start only after explicit approval. Record final genesis hash, binary hash, commit and peer endpoints in the release record; do not place signing keys or live node configurations in Git. External asset integration and public financial activation are separate from genesis.

Track unresolved items in [genesis readiness issue #1](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/issues/1); use the latest verified evidence, not stale development checklists.

## IBC settlement asset preparation

The latest verified build candidate includes a typed governance-controlled IBC asset metadata path. See [IBC asset registration](ibc-asset-registration.md). Use the current approved release rather than earlier preparation binaries. The new candidate passed build and offline validation; live rehearsal and independent approval remain necessary before validators adopt it. USDC is not required for genesis and is never minted in the genesis template.

See [explorer and production operations](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/blob/validator-independence-native/deploy/explorer/README.md) for the separate read-only service and off-host monitoring probes. No public endpoint is provisioned.

For final genesis packaging, readiness tracking and the timed startup procedure, see [coordinated genesis start](coordinated-genesis-launch.md).
