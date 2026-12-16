import unittest
from network_profile import NETWORKS, network_for, MIN_GAS_PRICE, GENTX_GAS, GENTX_FEE

class NetworkProfileTests(unittest.TestCase):
    def test_only_exact_pairs_are_permitted(self):
        main,test=NETWORKS["mainnet"],NETWORKS["testnet"]
        self.assertNotEqual(main.chain_id,test.chain_id)
        self.assertNotEqual(main.evm_id,test.evm_id)
        self.assertEqual(network_for(test.chain_id,test.evm_id),test)
        for chain,evm in [(main.chain_id,test.evm_id),(test.chain_id,main.evm_id),("other",9653)]:
            with self.assertRaises(ValueError):network_for(chain,evm)

    def test_fee_exact_integer_arithmetic(self):
        self.assertEqual(21000*MIN_GAS_PRICE,2_100_000_000_000_000)
        self.assertEqual(100_000*MIN_GAS_PRICE,10_000_000_000_000_000)
        self.assertEqual(GENTX_GAS*MIN_GAS_PRICE,GENTX_FEE)
        self.assertEqual(GENTX_FEE,200_000_000_000_000_000)

if __name__=="__main__":
    unittest.main()
