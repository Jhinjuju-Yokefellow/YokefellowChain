import copy
import unittest
from randomness_committee import read_committee, validate_reshare, threshold, SCHEME, BEACON_ID, DRAND_VERSION


def sample():
    nodes = []
    members = []
    for i in range(4):
        key = f"{i+1:0192x}"
        address = f"127.0.0.1:{9000+i}"
        nodes.append({"Address": address, "Key": key, "Signature": f"{i+1:096x}",
                      "SchemeName": SCHEME, "Index": i})
        members.append({"address": address, "validator_id": f"validator-{i}", "control_domain": f"owner-{i}",
                        "beacon_public_key": key})
    group = {"ID": BEACON_ID, "SchemeID": SCHEME, "Threshold": 3, "Nodes": nodes,
             "Period": "3s", "GenesisTime": 1000, "TransitionTime": 1000,
             "PublicKey": {"Coefficients": [f"{i+10:0192x}" for i in range(3)]}}
    roster = {"beacon_id": BEACON_ID, "drand_version": DRAND_VERSION, "members": members}
    return group, roster


class CommitteeTests(unittest.TestCase):
    def check(self, group, roster, mode="development"):
        return read_committee(group, roster, 15, 3, mode)

    def test_supermajority_and_constructor_parameters(self):
        g, r = sample()
        c = self.check(g, r)
        self.assertEqual((threshold(4), c["maximum_unavailable"]), (3, 1))
        self.assertEqual(c["coordinator_parameters"]["publicKey"], "0x" + g["PublicKey"]["Coefficients"][0])
        self.assertFalse(c["release_approved"])

    def test_rejects_wrong_threshold_scheme_and_roster(self):
        for field, value in (("Threshold", 2), ("SchemeID", "pedersen-bls-chained")):
            g, r = sample()
            g[field] = value
            with self.assertRaises(ValueError):
                self.check(g, r)
        g, r = sample()
        r["members"][1]["beacon_public_key"] = "ab" * 96
        with self.assertRaises(ValueError):
            self.check(g, r)

    def test_rejects_common_control_for_production(self):
        g, r = sample()
        r["members"][1]["control_domain"] = r["members"][0]["control_domain"]
        self.assertEqual(self.check(g, r)["distinct_declared_control_domains"], 3)
        with self.assertRaises(ValueError):
            self.check(g, r, "production")

    def test_reshare_retains_key_and_schedule(self):
        g, r = sample()
        before = self.check(g, r)
        g["TransitionTime"] = 1300
        after = self.check(g, r)
        validate_reshare(before, after)
        broken = copy.deepcopy(after)
        broken["coordinator_parameters"]["publicKey"] = "0x" + "ab" * 96
        with self.assertRaises(ValueError):
            validate_reshare(before, broken)


if __name__ == "__main__":
    unittest.main()
