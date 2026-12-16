# Independent-node rehearsal — validator independence candidate

Status: planned, not executed. This is a disposable readiness exercise, not genesis approval. Target dates remain tentative December 27–28, 2026 rehearsal, January 5, 2027 genesis. Confirm exact UTC schedule and give operators at least seven days' notice before rehearsal. No permanent nodes or funds are authorized.

## 1. Inputs and isolation

- Select at least four genuinely independent supported operators and a separate company test validator, with one controlled signing identity per host. Same-host instances are useful for testing but not evidence of independent quorum.
- Use new disposable consensus keys, operator wallets, treasury signer, node homes, isolated peer list, firewall rules and data. Do not reuse prepared mainnet identities or keyrings. The candidate's native program is gated to yokefellow-1 / EVM 9653: the isolated rehearsal must use that identity to exercise it. Never bridge rehearsal assets, connect public mainnet peers, register external mainnet IBC channels, or advertise the rehearsal as permanent mainnet. Use private network and authenticated SSH tunnels for raw RPC.
- Distribute the exact verified candidate binary archive and checksum, agreed disposable genesis and public gentxs; each operator independently verifies them. Use the existing node installer only on new disposable hosts/instances; review actual listen addresses, peer configuration and firewall rules. No duplicate consensus keys.
- Record binary SHA256, genesis SHA256, source commit, host/provider/failure domain, public node IDs and consensus public keys, approved roster and UTC start. Share only public artifacts, not private keys, seed phrases, signing state or private endpoints.

## 2. Consensus and failure recovery

- Start only after explicit rehearsal go-ahead. Each independent operator verifies chain identity, local height, peer count, signer participation and health.
- From the coordinator, establish individually authenticated loopback SSH tunnels to raw Comet RPC, for example distinct local ports 27657, 27667, 27677, 27687 and 27697. Use scripts/verify-localnet.py --chain-id yokefellow-1 --endpoints with the actual loopback URLs to compare the same committed block hash, and independently compare app hash and validator set at the same height. Repeat after a later block to confirm progress. A successful script run alone does not establish distinct hosting or keys.
- Verify expected per-validator power and total. Stop one voting host only when the remaining verified voting power exceeds two thirds. Confirm other nodes progress, restart that same isolated signer on its latest state, confirm it catches up. Never copy or roll back a signing key/state. Test non-voting RPC restart and failover separately.
- Confirm production-grade signer custody, DDoS protection, monitoring alerts, network segregation, and independently reachable approved public endpoints. The installer uses local file-protected consensus keys; evaluate each operator's remote signing or other reviewed secure custody alternative before real-funds launch.

## 3. Native independence acceptance

Using disposable assets and signer wallets only:

1. Submit the normal authorized year-one issuance command, then fund the 1M YES company revolving reserve. Confirm supply changes only through the issuance command.
2. Create an additional validator with its own key and at least 1 YES self-bond. Record its exact live consent amount, expiry and funding pool; sign consent separately from treasury admission. Confirm the standard target and no additional issuance.
3. Submit a governance-funded admission proposal using the separately authorized governance reserve, with matching operator consent; exercise actual deposit, votes, tally and execution. Confirm governance cannot spend the company pool and protocol-owned stake is excluded from vote/quorum; owned stake and public delegation follow ordinary rules.
4. Execute operator-owned voluntary buyout. Compare principal and owned stake before/after, verify unbonding is not spendable. Verify voluntary departure, final rewards and recovery using an isolated schedule; mature only under native staking unbonding rules. Do not shorten a production genesis or manipulate live clocks. For a short rehearsal, record pending state, and verify actual maturity separately using a controlled disposable fixture or a longer-running isolated chain.
5. Verify revoked/expired consent, unauthorized transactions, replay, insufficient pool funds, duplicate enrollment and exit generation. Confirm no inappropriate state changes.
6. Review inactivity notice, cure, temporary jail and tombstone fixture evidence; do not deliberately double-sign or slash permanent validators. Test lifecycle behavior only with disposable keys and separate isolated state. The full fourteen plus seven observed days cannot be demonstrated by a two-day rehearsal.
7. Through the approved API proxy or tunnel, GET /yokefellow/independence/v1/status and compare both pools, current shares, unbonding entries, losses and available funds against native queries and independent nodes. Verify private dashboard status, identity matching, missing/invalid reports, and no signing authority.
8. Exercise external service verification and payment reconciliation with disposable awards; no provider payments or company commitments implied.

## 4. Evidence and release gates

Record dates and UTC heights, common block and app hashes, public transaction hashes, sanitized command outputs, checksums, test result, operator attestations and unresolved failures. Never publish raw secret-bearing CLI outputs, node directories, keyrings or private operational metadata. A failure blocks the affected acceptance gate; a test not executed is not a pass. Stop rehearsal services and securely retire test-only keys after evidence is collected.

Offline verification: [run 49672449314](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/actions/runs/49672449314) passed at source b0b0bd0dd8c8169520a1b1a7fd9d83a8d83e7e92. RC3 is the packaged offline-verified binary and corrected technical documentation. Independent-node rehearsal, operator agreements and explicit permanent genesis approval remain pending. RC3 supersedes RC2 for rehearsal preparation only. No independent security audit is claimed.
