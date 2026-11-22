# Architecture boundaries

## Proposed stack (evaluation, not final selection)

1. **Consensus/network:** CometBFT + independent validator nodes.
2. **State and economics:** Cosmos SDK modules for accounts, bank, staking, slashing, governance, and rewards, subject to actual version compatibility.
3. **EVM execution:** Cosmos EVM to retain Solidity contracts and Ethereum-style JSON-RPC/tooling.
4. **Yokefellow contract layer:** The *unchanged* current pinned contracts first; any required adaptations live in an explicit compatibility branch.
5. **Network service layer:** Operator-authorized execution planners, sponsorship, verified receipts, event indexing, and Bucket billing.
6. **Website:** Current wallet/Network UX should continue; chain switching is an environment selection, not a visible operator product.

## Economic principles

- YES is the only **required infrastructure currency**. It must be the native base denomination, not just an ERC-20 with an identical ticker.
- Contract code that expects ERC-20 YES may need a **wrapped native YES** interface or carefully reviewed native-currency adapter.
- USDC remains optional external liquidity for YES/USDC exchange. Real USDC availability is a separate issuer/bridge and liquidity problem.
- Bucket operators fund defined operating expenses; the Network may sponsor participant gas and debit authorized operator budgets. Buckets must not automatically pay for App-user-funded Pool stakes.
- Validator staking, rewards, fee accounting, emission, slashing, and network governance require a separately audited design and transparent rules.

## Safety/integrity

- A private three- or four-node network is a compatibility experiment, **not proof** of decentralized security.
- Independence means no mandatory parent chain for consensus/finality; software reuse is allowed.
- Verify genesis, chain ID, state roots, contract addresses, deployed bytecode, receipts, and indexed effects. Do not silently permit a mismatched graph.
- Use explicit chain-specific identities for signing; prevent cross-environment replay.
- Never use production funds, existing private keys, live YES, or public USDC in prototype tests.

## Base reference behavior

- Local Anvil: chain ID `31337`, RPC port `18545`, Network port `3001`.
- Base Sepolia: chain ID `84532`.
- Both are **external reference environments**, not to be altered by this repository.
- Existing Network deployment verification currently rejects unknown chain IDs. Add experimental support only in an isolated integration path, not by weakening checks in `main`.
