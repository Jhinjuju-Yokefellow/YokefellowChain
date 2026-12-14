# Mainnet release and genesis

**Pre-genesis. Do not start a permanent node until the final genesis and release have been explicitly approved.**

## Source and evidence

Latest build evidence: [December 9 IBC-capable mainnet candidate](mainnet-candidate-ibc-2026-12-09.md). The newer candidate supersedes the earlier preparation binary for review only, not for automatic installation or launch. The earlier desktop identities remain bound to their recorded binary.

The production preparation branch introduced the mainnet profile, build preparation, genesis assembly and Linux node installer extensions. It is consolidated with the verified devnet CI correction without changing the production code. The previous local four-validator tests are retained as evidence; CI run [#10](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/actions/runs/48395722145) passed source preparation, Go tests, build and disposable genesis validation, not a live production launch.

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

Recorded December 6–7 preparation checkpoint (operator-reported; recheck artifacts before distribution):
- EVM 9653, working Cosmos identity yokefellow-1.
- Production binary and installer package prepared; recorded binary SHA-256 `ce7e52d35f04390ab6e2d4ec4cae5655c5a7dd421d84d6abd5fa7880a38b5461`. Package checksum is separate from binary checksum.
- Six node identities, four staking wallets and four signed gentxs prepared; candidate genesis validated. Recorded candidate SHA-256 `f724ead351e187fd3037b605d4fab3c7097f78be95647836c09a959893dbe4d8`. This is not the final public genesis.
- No permanent network launch or final public release confirmed. Release artifact availability, final signatures, endpoints, allocations and independent operator participation must be checked against actual deployment records, not inferred from this document.

## Genesis procedure

Keep existing prepared identities and signing state intact. Independent operators generate their own identities on their own hosts. Changing a genesis validator requires an updated agreed specification and affected gentxs, then reassembly and validation; do not copy founder keys.

Use [profile.json](../chain/mainnet/profile.json) and [genesis-input.example.json](../chain/mainnet/genesis-input.example.json) as schemas, not final allocations. The December 14 [founding independence program](founding-independence-program.md) supersedes the four direct self-bond candidate. Complete the verified identities, separate funding account, explicit allocations, equal 1 YES self-bonds and 1M YES target total stake per operator, approved commissions and UTC time. Old four-wallet gentxs and hashes are historical. The new assembler produces an unsigned funding plan and staged candidate; treasury delegations are not bonded by genesis assembly. No public launch until fully funded initialization, voting power and independent quorum are verified. No test USD or USDC at genesis.

On an already prepared host export only its public empty genesis template:
```bash
sudo cat /var/lib/yokefellow/.prepared/config/genesis.json > mainnet-empty-template.json
python3 scripts/mainnet_genesis.py template --template mainnet-empty-template.json --spec genesis-input.json --funding-plan unsigned-funding-plan.json --output unsigned-genesis.json
```
Each operator signs its own create-validator gentx with a separate staking wallet against that template. Collect only signed public transactions. Set the bash array GENTX_ARGS to one --gentx path pair per approved operator (no wildcard or unreviewed files). Assemble:
```bash
python3 scripts/mainnet_genesis.py assemble --template mainnet-empty-template.json --spec genesis-input.json --binary .sandbox/yokefellow-mainnet/build/evmd ${GENTX_ARGS[@]} --funding-plan candidate-funding-plan.json --output genesis-candidate.json
sha256sum genesis-candidate.json
```
The assembler checks identities, bonds, commission, allocations and module validation; independent agreement on the final digest and successful InitChain/consensus are separate. Do not start from an unsigned or unapproved candidate.

## Infrastructure and release coordination

Historical December 10 decision (superseded for funding and validator count): [secure bootstrap and validator onboarding](secure-bootstrap-2026-12-10.md) records the founder's conditional December 16 genesis target, fallback participation plan and read-only host preflight. Existing safety gates remain open until verified.

Preferred: independent voting operators and failure domains with protected validators, public sentries and separate HTTPS RPC. Equal four-validator voting power permits one outage, not two. A temporary founder desktop bootstrap with four distinct validator processes, a sentry and RPC is supported by the installer but constitutes one failure domain and can halt entirely. It is not a substitute for independent control. [Historical detailed desktop preparation](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/blob/ac8e6a0ae2b762e9c7d0254a23b66f3b74de37ef/docs/desktop-mainnet-bootstrap.md) is retained; never run preparation anew over existing identities.

Use the [node operator guide](../deploy/node/README.md) with final signed/attested binary and genesis digests, actual peer lists and reviewed gas configuration. Establish an authenticated release channel, operator contacts and launch window. Verify firewall/sentry access and HTTPS RPC externally. Coordinate service start only after explicit approval. Record final genesis hash, binary hash, commit and peer endpoints in the release record; do not place signing keys or live node configurations in Git. External asset integration and public financial activation are separate from genesis.

Track unresolved items in [genesis readiness issue #1](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/issues/1); use the latest verified evidence, not stale development checklists.

## IBC settlement asset preparation

The latest verified build candidate includes a typed governance-controlled IBC asset metadata path. See [IBC asset registration](ibc-asset-registration.md). The earlier December 9 binary remains historical; do not treat it as containing this change. The new candidate passed build and offline validation; live rehearsal and independent approval remain necessary before validators adopt it. USDC is not required for genesis and is never minted in the genesis template.

See [explorer and production operations](../deploy/explorer/README.md) for the separate read-only service and off-host monitoring probes. No public endpoint is provisioned.
