#!/usr/bin/env python3
"""Prepare only the disposable in-process IBC rehearsal checkout."""
from pathlib import Path
import shutil

root = Path(__file__).resolve().parents[2]
upstream = root / ".sandbox/cosmos-evm"
target = root / ".sandbox/yokefellow-mainnet"
prefix = target / "evmd/config/bech32.go"
assert 'Bech32Prefix = "yoke"' in prefix.read_text()
shutil.copyfile(upstream / "evmd/config/bech32.go", prefix)
assert 'Bech32Prefix = "cosmos"' in prefix.read_text()

# The upstream harness creates random test signers before InitChain.
# Populate real exchange genesis configuration from these disposable signers,
# not from production keys and not by editing the exchange store after genesis.
harness = target / "testutil/ibc/testing_app.go"
source = harness.read_text()
marker = '\tstateBytes, err := json.MarshalIndent(genesisState, "", " ")'
assert source.count(marker) == 1
fixture = '''\tif chainID == "yokefellow-1" {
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
test = target / "evmd/tests/ibc/yokefellow_rehearsal_test.go"
assert not test.exists()
shutil.copyfile(root / "rehearsal/ibc/yokefellow_rehearsal_test.go", test)
print("Disposable shared-prefix exchange genesis and test prepared.")
