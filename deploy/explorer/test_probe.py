import unittest
from probe import verify_status
class ProbeTests(unittest.TestCase):
    def test_probe_requires_current_pinned_chain_and_expected_services(self):
        h="0x"+"a"*64;c="b"*64
        cfg={"evm_first_block_hash":h,"comet_first_block_hash":c,"required_platform_flags":["indexHealthy"]}
        s={"chain_id":"yokefellow-1","evm_chain_id":9653,"status":"healthy","evm_first_block_hash":h,"comet_first_block_hash":c,"observed_at":1000,"height":10,"block_age_seconds":5,"independent_comparison":"matched","platform":{"indexHealthy":True}}
        self.assertEqual(verify_status(s,cfg,1001)["height"],10)
        for changes in [{"evm_first_block_hash":"0x"+"c"*64},{"status":"degraded"},{"observed_at":500},{"independent_comparison":"not_configured"},{"platform":None},{"block_age_seconds":100}]:
            with self.assertRaises(ValueError):verify_status({**s,**changes},cfg,1001)
