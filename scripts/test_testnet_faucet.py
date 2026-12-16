import sqlite3
import unittest
from testnet_faucet import reserve,address,DAILY_LIMIT

class FaucetTests(unittest.TestCase):
    def test_persistent_daily_budget(self):
        with sqlite3.connect(":memory:") as db:
            reserve(db,"a",1)
            with self.assertRaises(sqlite3.IntegrityError): reserve(db,"a",2)
            for i in range(DAILY_LIMIT-1): reserve(db,str(i),3)
            with self.assertRaises(ValueError): reserve(db,"b",3)
            reserve(db,"a",86400)
    def test_bad_wallet(self):
        for wallet in ("0x"+40*"0","cosmos1"+"a"*38,"yoke1"+"q"*38):
            with self.assertRaises(ValueError): address(wallet)
