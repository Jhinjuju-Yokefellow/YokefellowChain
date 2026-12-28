#!/usr/bin/env python3
"""Prepare a production source worktree, without starting a chain or generating allocations."""
import argparse
import json
from pathlib import Path
import subprocess
import shutil
import tempfile
from native_yes_devnet import fork, replace_once
from network_profile import NETWORKS, MIN_GAS_PRICE

ROOT=Path(__file__).resolve().parents[1]
PROFILE=ROOT/"chain/mainnet/profile.json"

def prepare_source(upstream, target, network=NETWORKS["mainnet"]):
    profile=json.loads(PROFILE.read_text())
    if profile["evm_chain_id"]!=9653 or profile["cosmos_chain_id"]!="yokefellow-1":
        raise ValueError("Unexpected mainnet identity")
    fork(upstream, target)
    # Production-only governance extension. Generate standard protobuf code
    # using the upstream module's pinned gogoproto generator.
    source=ROOT/"chain/source/evmd"
    for filename in ("ibc_asset_registration.go","ibc_asset_registration_test.go","founding_funding.go","founding_funding_init_test.go","founding_settlement.go","founding_settlement_integration_test.go","founding_governance.go","founding_governance_test.go","independence.go","independence_integration_test.go","independence_governance.go","independence_governance_test.go","independence_query.go","validator_maintenance.go","validator_maintenance_test.go","validator_maintenance_init_test.go"):
        dest=target/"evmd"/filename
        if dest.exists():raise ValueError("Unexpected existing asset extension: "+str(dest))
        shutil.copyfile(source/filename,dest)
    if not shutil.which("protoc"):raise RuntimeError("Install protobuf-compiler before production source preparation")
    with tempfile.TemporaryDirectory(prefix="yf-proto-") as td:
        plugin=Path(td)/"protoc-gen-gogo"
        subprocess.run(["go","build","-o",str(plugin),"github.com/cosmos/gogoproto/protoc-gen-gogo"],cwd=target/"evmd",check=True)
        proto_root=Path(td)/"proto"
        relative=Path("yokefellow/asset/v1/ibc_asset_registration.proto")
        proto_file=proto_root/relative
        proto_file.parent.mkdir(parents=True)
        shutil.copyfile(source/"ibc_asset_registration.proto",proto_file)
        generated=Path(td)/"generated"
        generated.mkdir()
        subprocess.run(["protoc","--plugin=protoc-gen-gogo="+str(plugin),"-I",str(proto_root),"--gogo_out=paths=source_relative:"+str(generated),str(proto_file)],check=True)
        shutil.copyfile(generated/relative.with_suffix(".pb.go"),target/"evmd/ibc_asset_registration.pb.go")
        relative=Path("yokefellow/independence/v1/independence_governance.proto")
        proto_file=proto_root/relative
        proto_file.parent.mkdir(parents=True)
        shutil.copyfile(source/"independence_governance.proto",proto_file)
        subprocess.run(["protoc","--plugin=protoc-gen-gogo="+str(plugin),"-I",str(proto_root),"--gogo_out=paths=source_relative:"+str(generated),str(proto_file)],check=True)
        shutil.copyfile(generated/relative.with_suffix(".pb.go"),target/"evmd/independence_governance.pb.go")
    app=target/"evmd/app.go"
    # Preserve existing native module services/migrations; only wrap the
    # actual staking, slashing, and recovery authority boundaries.
    replace_once(app,'slashing.NewAppModule(appCodec, app.SlashingKeeper, app.AccountKeeper, app.BankKeeper, app.StakingKeeper, nil, app.interfaceRegistry)', 'maintenanceSlashingModule{AppModule: slashing.NewAppModule(appCodec, app.SlashingKeeper, app.AccountKeeper, app.BankKeeper, app.StakingKeeper, nil, app.interfaceRegistry), app: app}')
    replace_once(app,'staking.NewAppModule(appCodec, app.StakingKeeper, app.AccountKeeper, app.BankKeeper, nil)', 'maintenanceStakingModule{AppModule: staking.NewAppModule(appCodec, app.StakingKeeper, app.AccountKeeper, app.BankKeeper, nil), app: app}')
    replace_once(app,'stakingtypes.NewMultiStakingHooks(app.DistrKeeper.Hooks(), app.SlashingKeeper.Hooks())','stakingtypes.NewMultiStakingHooks(app.DistrKeeper.Hooks(), maintenanceSlashingHooks{Hooks: app.SlashingKeeper.Hooks(), app: app})')
    replace_once(app,'app.RegisterUpgradeHandlers()','app.RegisterUpgradeHandlers()\napp.RegisterValidatorMaintenanceUpgrade()')
    replace_once(app,"clientCtx := apiSvr.ClientCtx",'apiSvr.Router.HandleFunc("/yokefellow/independence/v1/status", app.independenceStatusHTTP).Methods("GET")\napiSvr.Router.HandleFunc("/yokefellow/validator-maintenance/v1/status", app.maintenanceStatusHTTP).Methods("GET")\nclientCtx := apiSvr.ClientCtx')
    replace_once(app,"govkeeper.NewDefaultCalculateVoteResultsAndVotingPower(app.StakingKeeper)","foundingGovernanceTally(app.StakingKeeper)")
    replace_once(app,"app.BasicModuleManager.RegisterInterfaces(interfaceRegistry)","app.BasicModuleManager.RegisterInterfaces(interfaceRegistry)\nregisterIBCAssetCodec(interfaceRegistry, legacyAmino)\nregisterIndependenceCodec(interfaceRegistry, legacyAmino)")
    replace_once(app,"app.GovKeeper = *govKeeper.SetHooks(","govKeeper.SetLegacyRouter( govlegacy.NewRouter().AddRoute(govtypes.RouterKey,govlegacy.ProposalHandler).AddRoute(ibcAssetRoute, app.ibcAssetGovHandler).AddRoute(independenceGovRoute, app.independenceGovHandler))\napp.GovKeeper = *govKeeper.SetHooks(")
    replace_once(app,'govtypes "github.com/cosmos/cosmos-sdk/x/gov/types"','govtypes "github.com/cosmos/cosmos-sdk/x/gov/types"\ngovlegacy "github.com/cosmos/cosmos-sdk/x/gov/types/v1beta1"')
    replace_once(app,'if err := app.initExchange(ctx, genesisState[exchangeGenesisKey]); err != nil {','updates, err := app.initFoundingFunding(ctx, genesisState[foundingGenesisKey])\nif err != nil { return nil, err }\nif updates != nil { response.Validators = updates }\nif err := app.initExchange(ctx, genesisState[exchangeGenesisKey]); err != nil {')
    replace_once(app,"maccPerms := evmconfig.GetMaccPerms()","maccPerms := foundingModulePermissions(evmconfig.GetMaccPerms())")
    replace_once(app,'app.SetPostHandler(app.yesIssuancePostHandler)','app.SetPostHandler(app.rewardSettlementPostHandler)')
    replace_once(app,'app.BankKeeper = app.BankKeeper.WithObjStoreKey(oKeys[banktypes.ObjectStoreKey])','app.BankKeeper = app.BankKeeper.WithObjStoreKey(oKeys[banktypes.ObjectStoreKey])\napp.BankKeeper.AppendSendRestriction(restrictFoundingDeposits)')
    replace_once(app,'policyCtx := ctx.WithEventManager(sdk.NewEventManager())\n\tif err := app.reconcileYESSupply(policyCtx);','if err := app.recordFoundingReturns(ctx, result.Events); err != nil { return sdk.EndBlock{}, err }\npolicyCtx := ctx.WithEventManager(sdk.NewEventManager())\n\tif err := app.reconcileYESSupply(policyCtx);')
    export=target/"evmd/export.go"
    replace_once(export,'ctx := app.NewContextLegacy(true, tmproto.Header{Height: app.LastBlockHeight()})','ctx := app.NewContextLegacy(true, tmproto.Header{Height: app.LastBlockHeight()})\nfounding, err := app.foundingConfig(ctx)\nif err != nil { return servertypes.ExportedApp{}, err }\nif founding != nil { return servertypes.ExportedApp{}, fmt.Errorf("founding program requires state-preserving backups; genesis export is not supported") }')
    subprocess.run(["gofmt","-w",str(export)],check=True)
    replace_once(app,'result, err := app.ModuleManager.EndBlock(ctx)','if err := app.runRewardSettlement(ctx); err != nil { return sdk.EndBlock{}, err }; result, err := app.ModuleManager.EndBlock(ctx)')
    spot=target/"evmd/spot_exchange.go"
    # Fork formats the source before applying these exact mainnet-only patches.
    replace_once(spot,'base, quote := a[1].(string), a[2].(string)','base, quote := a[1].(string), a[2].(string)\nif ctx.ChainID() == "yokefellow-1" { if a[0].(uint64) != 1 || base != "yoke" {return nil,fmt.Errorf("mainnet market 1 is the canonical YES/USDC market")}; if err:=p.app.requireApprovedSettlementAsset(ctx,quote);err!=nil{return nil,err}; if a[4].(*big.Int).Cmp(big.NewInt(1))!=0 || a[5].(*big.Int).Cmp(big.NewInt(100000))!=0 {return nil,fmt.Errorf("mainnet market precision mismatch")} }')
    replace_once(spot,'if len(modules) != 0 {','assetIterator := store.Iterator([]byte(ibcAssetRegistryPrefix), []byte("ibcasset/v10"))\nregistered := assetIterator.Valid(); assetIterator.Close()\nif registered {return fmt.Errorf("asset registry export not supported; use state-preserving backups")}\nif len(modules) != 0 {')
    subprocess.run(["gofmt","-w",str(app),str(spot),str(target/"evmd/ibc_asset_registration.go"),str(target/"evmd/ibc_asset_registration_test.go"),str(target/"evmd/founding_funding.go"),str(target/"evmd/founding_funding_init_test.go"),str(target/"evmd/founding_settlement.go"),str(target/"evmd/founding_governance.go"),str(target/"evmd/founding_governance_test.go"),str(target/"evmd/independence.go"),str(target/"evmd/independence_integration_test.go"),str(target/"evmd/independence_governance.go"),str(target/"evmd/independence_governance_test.go"),str(target/"evmd/independence_query.go"),str(target/"evmd/validator_maintenance.go"),str(target/"evmd/validator_maintenance_test.go"),str(target/"evmd/validator_maintenance_init_test.go")],check=True)
    root=target/"evmd/cmd/evmd/cmd/root.go"
    testnet=target/"evmd/cmd/evmd/cmd/testnet.go"
    replace_once(root, 'config.InitAppConfig("yoke", 84532026)', 'config.InitAppConfig("yoke", 9653)')
    replace_once(testnet, 'evm.EVMChainID = 84532026', 'evm.EVMChainID = 9653')
    subprocess.run(["gofmt","-w",str(root),str(testnet)],check=True)
    # Testnet uses the same source, with an explicit separate identity compiled in.
    # Do not broaden the production runtime gates to arbitrary chain IDs.
    if network.name=="testnet":
        gate_counts={
            "founding_funding.go":1, "founding_settlement.go":3,
            "founding_funding_init_test.go":1, "independence.go":1,
            "independence_governance.go":1, "independence_query.go":1,
            "infrastructure_fees.go":3, "spot_exchange.go":1,
            # Keep the production self-chain exclusion and also reject testnet self.
            "ibc_asset_registration.go":1,
        }
        for filename,count in gate_counts.items():
            path=target/"evmd"/filename
            if filename=="ibc_asset_registration.go":
                replace_once(path, 'ctx.ChainID() != "yokefellow-1"', f'ctx.ChainID() != "{network.chain_id}"')
                replace_once(path, 'p.SourceChainId == "yokefellow-1"', f'p.SourceChainId == "yokefellow-1" || p.SourceChainId == "{network.chain_id}"')
            else:
                replace_once(path, '"yokefellow-1"', f'"{network.chain_id}"', count=count)
        # Testnet-only settlement activation. These files and replacements are
        # deliberately absent from the mainnet build and do not alter the
        # previously distributed maintenance release.
        for filename in ("testnet_settlement.go", "testnet_settlement_test.go"):
            shutil.copyfile(source/filename, target/"evmd"/filename)
        asset=target/"evmd/ibc_asset_registration.go"
        replace_once(asset, 'if p.Symbol == "USDC" && (', 'if p.Symbol == "USDC" && !isApprovedTestnetUSDC(p) && (')
        replace_once(asset, 'return p.metadata().Validate()', 'if err := validateTestnetUSDCProposal(p); err != nil { return err }\nreturn p.metadata().Validate()')
        replace_once(asset, 'cache, write := ctx.CacheContext()', 'if err := app.validateTestnetSettlementRegistration(ctx,p); err != nil { return err }\ncache, write := ctx.CacheContext()')
        replace_once(asset, 'func (app *EVMD) requireApprovedSettlementAsset(ctx sdk.Context, denom string) error {', 'func (app *EVMD) requireApprovedSettlementAsset(ctx sdk.Context, denom string) error {\nif app.testnetSettlementEnabled(ctx) && denom != testnetSettlementVoucher { return fmt.Errorf("Testnet-2 market requires the verified Injective testnet USDC voucher") }')
        replace_once(app, 'app.RegisterValidatorMaintenanceUpgrade()', 'app.RegisterValidatorMaintenanceUpgrade()\napp.RegisterTestnetSettlementUpgrade()')
        subprocess.run(["gofmt","-w",str(asset),str(app),str(target/"evmd/testnet_settlement.go"),str(target/"evmd/testnet_settlement_test.go")],check=True)
        replace_once(target/"evmd/founding_funding_init_test.go", "g.ChainID, 9653", f"g.ChainID, {network.evm_id}")
        replace_once(root, 'config.InitAppConfig("yoke", 9653)', f'config.InitAppConfig("yoke", {network.evm_id})')
        replace_once(testnet, 'evm.EVMChainID = 9653', f'evm.EVMChainID = {network.evm_id}')
    # Fail closed on a wrong chain at genesis, and on a mismatched EVM ID at app creation.
    replace_once(root, 'chainID, err := getChainIDFromOpts(appOpts)\n\tif err != nil {\n\t\tpanic(err)\n\t}',
         f'chainID, err := getChainIDFromOpts(appOpts)\nif err != nil {{ panic(err) }}\nif chainID != "{network.chain_id}" || cast.ToUint64(appOpts.Get(srvflags.EVMChainID)) != {network.evm_id} {{ panic("wrong network identity for this build") }}')
    replace_once(app, 'func (app *EVMD) InitChainer(ctx sdk.Context, req *abci.RequestInitChain) (*abci.ResponseInitChain, error) {',
         f'func (app *EVMD) InitChainer(ctx sdk.Context, req *abci.RequestInitChain) (*abci.ResponseInitChain, error) {{\nif req.ChainId != "{network.chain_id}" {{ return nil, fmt.Errorf("wrong Cosmos chain ID for this build") }}')
    # CLI-generated testnet config also uses the reviewed node gas admission price.
    replace_once(testnet, 'fmt.Sprintf("0.000006%s", TEST_DENOM)', f'fmt.Sprintf("{MIN_GAS_PRICE}%s", TEST_DENOM)')
    subprocess.run(["gofmt","-w",str(app),str(root),str(testnet),*[str(target/"evmd"/name) for name in (gate_counts if network.name=="testnet" else {})]],check=True)
    if network.name=="testnet":
        profile=json.loads((ROOT/"chain/testnet/profile.json").read_text())
    profile.update(cosmos_chain_id=network.chain_id,evm_chain_id=network.evm_id)
    (target/".yokefellow-mainnet-profile").write_text(json.dumps(profile,indent=2)+"\n")
    print("Production source prepared. No genesis created; no node started.")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--upstream",type=Path,default=ROOT/".sandbox/cosmos-evm")
    p.add_argument("--network",choices=NETWORKS,default="mainnet")
    p.add_argument("--target",type=Path)
    a=p.parse_args()
    target=a.target or ROOT/".sandbox"/f"yokefellow-{a.network}"
    prepare_source(a.upstream.resolve(),target.resolve(),NETWORKS[a.network])

if __name__=="__main__":
    main()
