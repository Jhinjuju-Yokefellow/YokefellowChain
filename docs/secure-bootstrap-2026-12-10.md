# December 16 genesis: validator participation and secure bootstrap

**Historical December 10 configuration. Superseded for founding count and funding by the [December 14 independence program](founding-independence-program.md). Do not use the four direct-grant candidate for launch.**

Status: December 10, 2026. December 16 is the founder's target for genesis execution, conditional on final readiness and explicit go/no-go. Earlier enrollment instructions used December 16 as a collection target; a third-party validator must complete enrollment, signing and verification before the actual launch window. No external operator commitment is assumed.

## Participation decision

After December 10, plan using only confirmed operators. If independent participation is insufficient, retain the four already prepared validator identities for founder-operated bootstrap; replace only slots that an independent operator can actually prepare and sign in time, with a reviewed specification and fresh affected gentxs. Never transfer founder private keys to external operators. The four equal-bond configuration remains; the approved founding security bond is 1,000,000 YES per seat (4,000,000 YES total). The existing annual issuance and reward rules are unchanged. Regenerate all four gentxs against the updated allocation template without regenerating identities. External principal ownership requires explicit agreement; the founding self-bond is not a universal validator entry minimum. No genesis reset is required for later independent validator registration.

Four local validators are one controlling operator, not four independent operators. Four equal voting shares require three online for consensus. A single desktop is one failure domain; a two-plus-two arrangement across two computers still halts when either computer fails. Publish actual voting power, custody and failure-domain concentration; do not claim decentralization on the basis of node count. Existing independent failure-domain and production-readiness gates remain open unless supported by evidence and an explicitly approved risk decision.

## Host preflight — no CI or network startup

On each intended Linux/WSL host, from a current trusted checkout:

```bash
sudo python3 deploy/node/preflight.py
```

The audit identifies prepared and installed default/named node instances, checks key file metadata without reading key contents, detects standard node-home keyring directories, and checks installed binary/genesis hashes and selected listener configuration. It prints only findings, not keys or wallet balances. Exit 1 indicates missing instances or failed checks. A pass does not certify a host. Prepared instances do not yet have final installed listener settings. Never rerun preparation, regenerate identities or delete a wallet to make a finding pass.

Before startup, separately verify:
- Actual Windows/WSL or Linux administrator access, updates, disk encryption and power/network resilience; no validator keys or backups on shared Windows mounts or cloud-synced folders.
- Treasury, authority and operator spending wallets stored separately from network nodes, with independently protected backups. The standard keyring directory test cannot establish actual wallet custody.
- Effective firewall rules and external IPv4/IPv6 reachability; validator traffic restricted to designated peers, public RPC restricted to reviewed TLS endpoint, no public raw administrative RPC, SSH restricted.
- Consensus key and signing-state custody. Local filesystem permissions do not protect against root or Windows host compromise. Implement and verify remote signing in a separate trust boundary before real-funds operation per node deployment guide; a second process on the same host does not solve root compromise. No remote signer has been installed by this change.
- Exact approved release transition for existing prepared identities, four valid gentxs, final genesis digest, live InitChain and consensus acceptance, service restart and quorum recovery. Never start two signers for the same key.
- Off-host monitoring, tested encrypted backups and recovery. Record evidence against issue #1; do not close gates based on this checklist alone.

## After genesis

Independent validators can synchronize from the public chain, create their own signing and staking identities, and register using normal staking transactions. Publish approved release/checksum, genesis hash, peer/RPC information and the [node guide](../deploy/node/README.md). No company approval is required by the standard staking protocol, although active voting status depends on bonded stake and protocol parameters. Publish the actual operator and voting-power distribution. Reduce concentration as independent operators enter; do not treat additional node processes under common control as decentralization.

USDC connectivity, contracts, executors and financial activation remain separate gates. Do not activate real-value services until their custody, interoperability and operational checks pass.
