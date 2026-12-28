#!/usr/bin/env python3
"""Prepare only the disposable positive-path fixture after candidate compilation."""
from pathlib import Path
import shutil
root = Path(__file__).resolve().parents[2]
upstream = root / ".sandbox/cosmos-evm"
target = root / ".sandbox/yokefellow-testnet"
prefix = target / "evmd/config/bech32.go"
assert 'Bech32Prefix = "yoke"' in prefix.read_text()
shutil.copyfile(upstream / "evmd/config/bech32.go", prefix)
assert 'Bech32Prefix = "cosmos"' in prefix.read_text()
harness = target / "testutil/ibc/testing_app.go"
source = harness.read_text()
marker = '\tstateBytes, err := json.MarshalIndent(genesisState, "", " ")'
assert source.count(marker) == 1
fixture = '''\tif chainID == "yokefellow-testnet-2" {
\t\tfixture, err := json.Marshal(map[string]interface{}{
\t\t\t"Config": map[string]string{
\t\t\t\t"authority": genAccs[0].GetAddress().String(),
\t\t\t\t"treasury": genAccs[2].GetAddress().String(),
\t\t\t},
\t\t})
\t\trequire.NoError(tb, err)
\t\tgenesisState["yokefellow_exchange"] = fixture
\t}
'''
harness.write_text(source.replace(marker, fixture + marker))
test = target / "evmd/tests/ibc/testnet_combined_test.go"
assert not test.exists()
shutil.copyfile(root / "rehearsal/ibc/testnet_combined_test.go", test)
print("Disposable Testnet-2 registration fixture prepared.")
