# Upstream attribution and modifications

Pinned upstream: [Cosmos EVM b700a9e3c674efde774304da7528bc75c6652582](https://github.com/cosmos/evm/tree/b700a9e3c674efde774304da7528bc75c6652582). Upstream's Apache-2.0 license and NOTICE are reproduced at the root. The chain is assembled by overlaying Yokefellow source onto the pinned upstream checkout. The overlay contains changed upstream files and additional native issuance, rewards, supply, exchange and randomness code. Do not discard upstream notices when distributing the resulting source or binary.

Direct comparison confirmed modifications to:
- `chain/source/evmd/app.go`
- `chain/source/evmd/cmd/evmd/cmd/root.go`
- `chain/source/evmd/cmd/evmd/cmd/testnet.go`
- `chain/source/evmd/config/bech32.go`
- `chain/source/evmd/export.go`
- `chain/source/evmd/upgrades.go`

Retain original copyright notices and mark modified upstream files in the final distributable source. This attribution note does not establish legal ownership of third-party material or grant a separate license for original Yokefellow works.
