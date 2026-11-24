# Native spot exchange

The exchange is consensus-executed by a Cosmos KV-backed engine at EVM precompile `0x0000000000000000000000000000000000000900`. This is a new chain binary and a new store. Do not run it against existing validator databases without a coordinated store migration. Existing Solidity exchange balances are not migrated or touched.

## Rules

- Multiple independent spot markets; unique unordered asset pairs.
- Best bid/ask selected directly from lexicographically ordered active keys (price descending for bids, ascending for asks, then monotonically increasing order ID). No scan of historical orders.
- Limit order executes at resting prices and locks only the remainder. Market orders accept a price bound, quantity cap and payment budget; optional minimum immediate fill. A market request never rests.
- 2% taker fee in the paid asset, rounded up cumulatively per incoming order; zero maker fee. The treasury receives available credit. Self-match reverts; cancel the resting order first.
- 64 maker fills per transaction and 1,000 open orders per owner are initial development bounds, not benchmarked production settings. A limit order that would leave a crossed book after reaching the match cap reverts. Market orders can partially fill.
- Integer price ticks and quantity lots. Lot is base atoms per lot. Tick is quote atoms per lot per price tick. Therefore quote atoms = lots × priceTicks × tickAtoms, with no division or rounding in consideration. Minimum notional applies to new requests at their price bound. Residual orders remain executable/cancelable.
- Custody is a blocked bank module account with no mint/burn permission. Engine available/locked balances are claims against its holdings. Explicit deposits/withdrawals and signed-budget wallet shortfall funding are supported. EVM stateful precompile snapshot handles rollback.
- Market admission is restricted to the genesis-configured authority; only existing bank denominations can be admitted. ERC-20/bridge conversion and redemption have not been implemented or proven. The development quote asset is unbacked, not USDC.
- EVM logs for fills, order posts/cancels, deposits and withdrawals provide a finalized-event index input. The Network and website are not yet wired to this ABI.

## Local build

From the YokefellowChain checkout, use a new fork target:

```bash
python3 scripts/native_yes_devnet.py fork --upstream "$HOME/cosmos-evm" --target .sandbox/yokefellow-exchange
cd .sandbox/yokefellow-exchange/evmd
go test ./exchange
cd ..
make build
```

Only after successful compilation, create a separate disposable genesis with `--enable-test-exchange`. It uses the existing devnet ports and identity; never start it concurrently on those ports or point existing clients at it without updating their chain fingerprint. Production upgrades, export/reimport of active exchange state, custody adapter for external ERC-20s, full EVM integration tests and execution benchmarks remain required. Active state export deliberately fails rather than silently lose funds or orders.

The public ABI is in `chain/abi/spot-exchange.json`. Example development market: base `fellow`, quote `tusd`, lot 1000000000000000000 (one YES), tick 1 (0.000001 tUSD per YES), minimum notional 100000 (0.10 tUSD). Values are development defaults, not final production policy.
