# Testnet-2 USDC settlement upgrade — verified design

Observed December 28, 2026: direct unordered ICS-20 transfer path between
`yokefellow-testnet-2` and `injective-888` was established with Hermes 1.13.2.
Both clients and connections were independently checked as active/open by the
relayer preflight. Source testnet asset and denom trace were confirmed with a
real 1-USDC inbound transfer and 0.5-USDC return, leaving 0.5 USDC on Yokefellow
and 19.5 USDC on the originating account. This is testnet only, no real funds.

| Field | Verified value |
| --- | --- |
| Yokefellow chain | yokefellow-testnet-2 |
| Injective chain | injective-888 |
| Source bank denom | erc20:0x0C382e685bbeeFE5d3d9C29e29E341fEE8E84C5d |
| Precision | 6 decimals |
| Yokefellow channel | channel-0 |
| Injective channel | channel-77200 |
| Yokefellow connection | connection-0 |
| Injective connection | connection-469 |
| Yokefellow client | 07-tendermint-0 |
| Injective client | 07-tendermint-566 |
| Yokefellow voucher | ibc/2547906198C60129474CC58DEA82084E5B6D39E993D29E345D83925C2B988A7F |

**Upgrade name:** `yokefellow-testnet-usdc-settlement-v1`. The source overlay
is applied only when preparing the **testnet** source tree; the mainnet source
and canonical mainnet USDC checks are unchanged. Existing maintenance proposal
and released maintenance binary are unaffected. Do not install this source
or a binary before a separately scheduled and verified governance upgrade.

The candidate retains the existing maintenance handlers and checks for
prior maintenance activation. The new handler sets a single flag in the existing
exchange store. It does not mint, transfer, or change balances. After activation,
a separate governance registration is required using the live path, six
decimals, symbol `USDC`, name `Testnet USD Coin`, and the digest of the
reviewed evidence. The original IBC registration handler still checks the
on-chain trace, open connection and channel, active light client, positive
supply, bank-backed ERC20 pair and unchanged monetary supply.
Once the asset has been approved, market 1 can use the exact registered voucher
as quote asset while the platform labels it explicitly as testnet USDC.

## Required verification before scheduling
- Keep the existing maintenance proposal, hash and release unchanged.
- Verify the branch's testnet-only source overlay and native Go tests, including
  the existing maintenance tests, with the pinned upstream toolchain.
- Verify the mainnet source output has no testnet-specific registration or
  upgrade handler. Rehearse the upgrade with multiple nodes and validate
  supply, signing, proposal execution and market functionality.
- Verify both live client states, channel/connection identity and empty packet
  backlog; capture a fresh evidence file and hash. The active local relayer
  configuration is not committed in this branch.
- Verify no conflicting prior USDC registry entry and positive vouched supply.
- Only after maintenance has activated and a second candidate binary has been
  compiled and verified, coordinate a new software-upgrade proposal and height.
- After activation, submit the separate governance asset registration; confirm
  metadata, ERC20 interface, quote market, and the isolated platform.
- Run a durable relayer on trusted infrastructure, not an unattended public
  validator API; monitor both clients, gas and packet acknowledgements.

Native and 14-validator sequential upgrade verification passed in [run 52382840907](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/actions/runs/52382840907). See [operator instructions](testnet-settlement-v1-operators.md) for the verified binary, staging and coordinated cutover. The live registration and native market test are still pending.
