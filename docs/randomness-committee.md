# Sovereign randomness committee — candidate operating design

Use the maintained drand v2.1.8 implementation for DKG, threshold signing and resharing, with scheme bls-unchained-g1-rfc9380. Run a separate daemon alongside each selected validator (not the CometBFT signing key). This is Yokefellow's own beacon ID and group key, not a dependency on League of Entropy production randomness. Drand provides the key-share protocol; Yokefellow's native verifier authenticates the result.

## Committee

Initial disposable four-validator committee: 3-of-4, one unavailable node tolerated, three shares can predict all future rounds. Candidate threshold for larger groups: floor(2n/3)+1. This is one independent member/share, not proportional to consensus voting power. Do not treat four processes under one administrator as four independent operators. Candidate development cadence 3 seconds, request delay 15 seconds, confirmation floor 3; measure actual finality and clock skew before approval.

Committee selection uses eligible active validators with independently authenticated beacon identities and common-control assessment. Validator consensus keys are never reused as beacon keys. No share or backup is copied to the release repository, Network, other validators or a common administrator. DKG requires explicit participant agreement on roster and configuration; use upstream authenticated identity/proof-of-possession and TLS/operator authentication. Merely matching a public roster is not proof of independent ownership.

## Bring-up (only when the new devnet is authorized)

Pin and verify the drand v2.1.8 release binary checksums; each member owns its local daemon home and control interface. Generate a unique identity with `drand generate-keypair --folder ABSOLUTE_HOME --id yokefellow --scheme bls-unchained-g1-rfc9380 PEER_ADDRESS`. Start the daemon with the same home and a private local control port. For disposable nodes on the same machine use distinct homes and ports; do not use that topology as production decentralization evidence.

Use `drand dkg generate-proposal` with the reviewed joining peer addresses to build the public proposal. The designated leader initiates `drand dkg init --id yokefellow --scheme bls-unchained-g1-rfc9380 --period 3s --threshold 3 --proposal proposal.toml --genesis-delay 2m` on its own control interface. Each participant reviews the proposal, joins using `drand dkg join --id yokefellow`, and the leader executes `drand dkg execute --id yokefellow` after the required participants agree. Add each daemon's actual `--control` flag. Confirm the pinned CLI help before execution.

Export only the resulting public group TOML; compare it across nodes. Authenticate the mapping from active validator identities to their beacon public keys and endpoint addresses. Record a reviewed public roster JSON with beacon_id "yokefellow", drand_version "2.1.8", and members containing address, validator_id, control_domain and beacon_public_key (96-byte G2 hex without 0x). No secrets belong in that file.

`python3 scripts/randomness_committee.py --group public-group.toml --roster reviewed-roster.json --mode development --delay-seconds 15 --confirmations 3 --output committee.json`

The importer checks group/roster identity matching, unique members, threshold, scheme, polynomial shape and schedule, and emits exact NativeRandomnessCoordinator constructor parameters. Output is deliberately marked release_approved=false. Production mode rejects duplicate declared control domains but cannot establish those claims itself. Verify authenticated participant identity signatures and independent control out of band, then verify actual group proofs with the native verifier. A public group import alone does not authorize deployment.

## Rotation, failures and compensation

Use drand resharing to change membership without changing the collective key or genesis schedule; compare the public group and previous manifest via --previous. This preserves already committed requests. Never rotate to a different public key within an existing coordinator. Membership/reshare approval, transition and retired-share destruction require reviewed governance and operational procedure. If the group key is compromised, stop new requests and use an explicitly approved new coordinator for future requests; old unresolved outcomes require a precommitted cancellation/refund policy, not a reroll. Keep the old key generation available for outstanding requests wherever safe.

A valid aggregate signature proves threshold authorization under the group key; it does not identify every contributing member. Do not pay or slash individual validators based solely on aggregate output or missing relayed proofs. Add attributable signed contribution/availability evidence and a dispute window before monetary penalties. No reward rate or additional issuance allocation has been selected; do not change the existing YES annual validator reserve. Normal publication/delivery can use sponsored relays, any relayer can publish valid proofs.

## Verification boundary

The previously unverified quicknet round 42 fixture has been replaced by the upstream drand-client walkthrough round 38 RFC9380 known-answer fixture, pinned to commit a9c24d4c58e6bb90e198ed25c17fdaece65387ae. The replacement test has not yet run. This is an independent interoperability vector, not the selected production key. Group import tests exercise structural policy only, not cryptography. No DKG ceremony has run, no daemon or chain has started, no new genesis is activated, and no monetary policy changed. Actual four-node DKG, one-node outage, resharing, proof verification and EVM callback tests remain required.

Sources: https://docs.drand.love/operator/drand-cli/ ; https://docs.drand.love/docs/specification/ ; https://github.com/drand/drand/releases/tag/v2.1.8 .
