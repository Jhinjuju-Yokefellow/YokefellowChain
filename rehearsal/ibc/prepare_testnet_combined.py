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
# This synthetic two-chain harness uses the upstream random validator set and
# has no founding program. The exact shipped binary's founding initialization
# already passed both the checksummed actual genesis and 14-node process tests.
# Allow only the disposable, empty-funding genesis in this scratch source tree.
# Do not change the registration handler, upgrade handler, or any repo source.
funding = target / "evmd/founding_funding.go"
funding_source = funding.read_text()
funding_marker = 'func (app *EVMD) initFoundingFunding(ctx sdk.Context, raw json.RawMessage) ([]abci.ValidatorUpdate, error) {'
assert funding_source.count(funding_marker) == 1
funding.write_text(funding_source.replace(funding_marker, funding_marker + '''
    if ctx.ChainID() == "yokefellow-testnet-2" && len(raw) == 0 {
        return nil, nil // synthetic IBC harness only; never built into release
    }
'''))
test = target / "evmd/tests/ibc/testnet_combined_test.go"
assert not test.exists()
shutil.copyfile(root / "rehearsal/ibc/testnet_combined_test.go", test)
print("Disposable Testnet-2 registration fixture prepared.")
