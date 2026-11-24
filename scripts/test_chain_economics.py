import unittest
from chain_economics import yes, receipt_fee, power_summary


class ChainEconomicsTests(unittest.TestCase):
    def test_native_units(self):
        self.assertEqual(yes(10**18),'1')
        self.assertEqual(yes(200000),'0.0000000000002')
        self.assertEqual(yes(4000*10**18),'4000')

    def test_receipt_uses_actual_gas_and_price(self):
        receipt={'gasUsed':'0x5208','effectiveGasPrice':'0x3'}
        self.assertEqual(receipt_fee(receipt,{'gasPrice':'0x5'}),63000)
        self.assertEqual(receipt_fee({'gasUsed':'0x5208'},{'gasPrice':'0x2'}),42000)
        with self.assertRaises(ValueError):
            receipt_fee({'gasUsed':'0x5208'})

    def test_power_threshold_is_not_headcount(self):
        result=power_summary([{'voting_power':str(n)} for n in (100,100,101,100)])
        self.assertEqual(result['active_validators'],4)
        self.assertEqual(result['quorum_power'],268)
        self.assertEqual(result['blocking_power'],134)
        self.assertEqual(result['minimum_largest_validators_to_block'],2)
        result=power_summary([{'voting_power':str(n)} for n in (70,10,10,10)])
        self.assertEqual(result['minimum_largest_validators_to_block'],1)
        with self.assertRaises(ValueError):
            power_summary([])


if __name__=='__main__':
    unittest.main()
