# Two-chain IBC rehearsal

Run manually in the public YokefellowChain repository, Actions → Two-chain IBC rehearsal → Run workflow. Standard public Linux runner, one job, no binary artifact upload, no private repository runs. This is an integration test candidate, not verified until the actual run succeeds.

The test uses two in-memory applications, the pinned upstream SDK simulation app named injective-1 and the prepared Yokefellow consensus implementation named yokefellow-1. It uses the standard upstream EVM test configuration and fixture yoke bank balance, not the final EVM 9653 genesis. Both in-memory apps share the SDK's process-global Bech32 configuration, so the rehearsal restores the upstream cosmos address prefix only in its disposable prepared checkout. Production yoke addresses and the production release are unchanged; cross-prefix interoperability requires a separate-process rehearsal. No real USDC, production keys or network connection. It performs real ICS-20 handshake and proof relay through the harness, signed SDK transactions and governance voting, tests rejection of direct privileged execution and invalid/duplicate proposals, checks the ERC20 symbol/decimals, bank-backed balance transfer, and return transfer with exact escrow and supply reconciliation. No production code is changed by adding the test.

This first test deliberately does not claim full market creation/trading, timeout/expired client coverage, external Hermes compatibility, or actual Injective software equivalence. Those are follow-up acceptance stages. The production binary must remain the verified release candidate until consensus changes are independently approved; the test is copied only into the disposable test checkout.

Local alternative (Linux, same pinned Go toolchain and protobuf compiler):
```bash
bash scripts/bootstrap-upstream.sh
python3 scripts/mainnet_prepare.py
# Test-only: restore the shared upstream address configuration.
cp .sandbox/cosmos-evm/evmd/config/bech32.go .sandbox/yokefellow-mainnet/evmd/config/bech32.go
cp rehearsal/ibc/yokefellow_rehearsal_test.go .sandbox/yokefellow-mainnet/evmd/tests/ibc/
cd .sandbox/yokefellow-mainnet/evmd
go test -tags=test ./tests/ibc -run '^TestYokefellowIBCRehearsal$' -count=1 -v -timeout 15m
```

Do not run on a production checkout or against live RPC. Preserve actual GitHub test evidence and diagnose failures before authorizing USDC.
