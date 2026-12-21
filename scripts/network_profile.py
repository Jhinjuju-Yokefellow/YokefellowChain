"""Explicit launch-candidate identities and proposed fee floor (atomic yoke/gas).

Test assets have no mainnet value. The parameter is an acceptance candidate,
not authorization to launch or a promise of revenue.
"""
from dataclasses import dataclass

@dataclass(frozen=True)
class Network:
    name: str
    chain_id: str
    evm_id: int
    max_supported_validators: int

NETWORKS = {
    "mainnet": Network("mainnet", "yokefellow-1", 9653, 19),
    "testnet": Network("testnet", "yokefellow-testnet-2", 9653002, 19),
}
MIN_GAS_PRICE = 100_000_000_000
MIN_GAS_PRICE_DEC = f"{MIN_GAS_PRICE}.000000000000000000"
GENTX_GAS = 2_000_000
GENTX_FEE = GENTX_GAS * MIN_GAS_PRICE

def network_for(chain_id, evm_id):
    for network in NETWORKS.values():
        if (chain_id, evm_id) == (network.chain_id, network.evm_id):
            return network
    raise ValueError("Unrecognized or mismatched Yokefellow chain identity")
