# Two-chain IBC rehearsal

Run manually in the public YokefellowChain repository, Actions → Two-chain IBC rehearsal → Run workflow. Standard public Linux runner, one job, no binary artifact upload, no private repository runs. The initial receive/registration/return rehearsal passed in [run 48462402097](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/actions/runs/48462402097). The expanded market and recovery rehearsal is not verified until a new run succeeds.

The test uses two in-memory applications, the pinned upstream SDK simulation app named injective-1 and the prepared Yokefellow consensus implementation named yokefellow-1. It uses the standard upstream EVM test configuration and fixture yoke bank balance, not the final EVM 9653 genesis. Both in-memory apps share the SDK's process-global Bech32 configuration, so the rehearsal restores the upstream cosmos address prefix only in its disposable prepared checkout. Production yoke addresses and the production release are unchanged; cross-prefix interoperability requires a separate-process rehearsal. No real USDC, production keys or network connection. It performs real ICS-20 handshake and proof relay through the harness, signed SDK transactions and governance voting, tests rejection of direct privileged execution and invalid/duplicate proposals, checks the ERC20 symbol/decimals, bank-backed balance transfer, and return transfer with exact escrow and supply reconciliation. No production code is changed by adding the test.

The expanded test initializes exchange configuration in the disposable genesis with the generated authority and treasury signers, rejects market creation before asset approval and rejects unauthorized/noncanonical market creation, verifies a fractional atomic YES partial fill including maker/taker fees, cancellation, withdrawal and exact custody reconciliation. It also checks proof-based timeouts in both directions, error-acknowledgement refunds, packet commitment cleanup and supply conservation. Expired-client recovery, external Hermes compatibility, cross-prefix interoperability and actual Injective software equivalence remain follow-up acceptance stages. The production binary must remain the verified release candidate until consensus changes are independently approved; the test is copied only into the disposable test checkout.

Local alternative (Linux, same pinned Go toolchain and protobuf compiler):
```bash
bash scripts/bootstrap-upstream.sh
python3 scripts/mainnet_prepare.py
python3 rehearsal/ibc/prepare.py
gofmt -w .sandbox/yokefellow-mainnet/testutil/ibc/testing_app.go .sandbox/yokefellow-mainnet/evmd/tests/ibc/yokefellow_rehearsal_test.go
cd .sandbox/yokefellow-mainnet/evmd
go test -tags=test ./tests/ibc -run '^TestYokefellowIBCRehearsal$' -count=1 -v -timeout 15m
```

Do not run on a production checkout or against live RPC. Preserve actual GitHub test evidence and diagnose failures before authorizing USDC.
