package evmd

import (
	"context"
	"fmt"

	"github.com/ethereum/go-ethereum/common"
	erc20types "github.com/cosmos/evm/x/erc20/types"

	storetypes "github.com/cosmos/cosmos-sdk/store/v2/types"
	sdk "github.com/cosmos/cosmos-sdk/types"
	"github.com/cosmos/cosmos-sdk/types/module"
	upgradetypes "github.com/cosmos/cosmos-sdk/x/upgrade/types"
)

// UpgradeName defines the on-chain upgrade name for the sample EVMD upgrade
// from v0.6.0 to v0.7.0.
//
// NOTE: This upgrade defines a reference implementation of what an upgrade
// could look like when an application is migrating from EVMD version
// v0.6.x to v0.7.0.
const UpgradeName = "v0.6.0-to-v0.7.0"

// Never reuse an applied release name. All later binaries must retain previous
// handlers so the SDK can reject accidental downgrades after activation.
const YokefellowSpotPublicQueriesUpgrade = "yokefellow-spot-public-queries-v1"

// Disposable bank tUSD, not an ERC20 mint or a USDC bridge. The existing
// bank denomination remains the single source of balances and supply.
const YokefellowTestUSDInterfaceUpgrade = "yokefellow-test-usd-interface-v1"
const YokefellowAtomicYESUpgrade = "yokefellow-spot-atomic-yes-v1"
var yokefellowTestUSDAddress = common.HexToAddress("0x0000000000000000000000000000000000000901")

func (app EVMD) RegisterUpgradeHandlers() {
	app.UpgradeKeeper.SetUpgradeHandler(
		UpgradeName,
		func(ctx context.Context, _ upgradetypes.Plan, fromVM module.VersionMap) (module.VersionMap, error) {
			sdkCtx := sdk.UnwrapSDKContext(ctx)
			sdkCtx.Logger().Debug("this is a debug level message to test that verbose logging mode has properly been enabled during a chain upgrade")
			return app.ModuleManager.RunMigrations(ctx, app.Configurator(), fromVM)
		},
	)

	app.UpgradeKeeper.SetUpgradeHandler(
		YokefellowSpotPublicQueriesUpgrade,
		func(ctx context.Context, plan upgradetypes.Plan, fromVM module.VersionMap) (module.VersionMap, error) {
			sdkCtx := sdk.UnwrapSDKContext(ctx)
			if plan.Name != YokefellowSpotPublicQueriesUpgrade || plan.Height != sdkCtx.HeaderInfo().Height {
				return nil, fmt.Errorf("unexpected Yokefellow upgrade plan or height")
			}
			// This release adds one versioned flag in an existing store. It does
			// not rewrite accounts, issuance, staking, orders, balances or EVM state.
			store := sdkCtx.KVStore(app.keys[exchangeStoreKey])
			if !store.Has(exchangeConfigKey) {
				return nil, fmt.Errorf("native exchange is not initialized")
			}
			if store.Has(exchangePublicQueriesKey) {
				return nil, fmt.Errorf("public query release already activated")
			}
			toVM, err := app.ModuleManager.RunMigrations(ctx, app.Configurator(), fromVM)
			if err != nil {
				return nil, err
			}
			store.Set(exchangePublicQueriesKey, []byte{1})
			sdkCtx.Logger().Info("Yokefellow native spot public queries activated", "height", plan.Height)
			return toVM, nil
		},
	)

	app.UpgradeKeeper.SetUpgradeHandler(
		YokefellowTestUSDInterfaceUpgrade,
		func(ctx context.Context, plan upgradetypes.Plan, fromVM module.VersionMap) (module.VersionMap, error) {
			sdkCtx := sdk.UnwrapSDKContext(ctx)
			if plan.Name != YokefellowTestUSDInterfaceUpgrade || plan.Height != sdkCtx.HeaderInfo().Height || sdkCtx.ChainID() != "yokefellow-dev-1" {
				return nil, fmt.Errorf("test USD interface upgrade restricted to the disposable devnet")
			}
			store := sdkCtx.KVStore(app.keys[exchangeStoreKey])
			if !store.Has(exchangeConfigKey) || !store.Has(exchangePublicQueriesKey) {
				return nil, fmt.Errorf("expected existing native exchange release")
			}
			metadata, found := app.BankKeeper.GetDenomMetaData(sdkCtx, "tusd")
			if !found || metadata.Base != "tusd" || metadata.Display != "tUSD" || metadata.Symbol != "tUSD" || metadata.Name != "Test USD (unbacked)" {
				return nil, fmt.Errorf("unexpected disposable tUSD metadata")
			}
			validDecimals := false
			for _, unit := range metadata.DenomUnits {
				if unit != nil && unit.Denom == metadata.Display && unit.Exponent == 6 {
					validDecimals = true
				}
			}
			if !validDecimals || !app.BankKeeper.GetSupply(sdkCtx, "tusd").Amount.IsPositive() {
				return nil, fmt.Errorf("missing existing six-decimal tUSD supply")
			}
			toVM, err := app.ModuleManager.RunMigrations(ctx, app.Configurator(), fromVM)
			if err != nil {
				return nil, err
			}
			k := &app.Erc20Keeper
			if !k.IsERC20Enabled(sdkCtx) || k.IsDenomRegistered(sdkCtx, "tusd") ||
				k.IsERC20Registered(sdkCtx, yokefellowTestUSDAddress) ||
				k.IsNativePrecompileAvailable(sdkCtx, yokefellowTestUSDAddress) ||
				k.IsDynamicPrecompileAvailable(sdkCtx, yokefellowTestUSDAddress) ||
				app.EVMKeeper.GetAccount(sdkCtx, yokefellowTestUSDAddress) != nil ||
				len(app.BankKeeper.GetAllBalances(sdkCtx, sdk.AccAddress(yokefellowTestUSDAddress.Bytes()))) != 0 {
				return nil, fmt.Errorf("test USD interface collision or unavailable ERC20 module")
			}
			for _, address := range app.EVMKeeper.GetParams(sdkCtx).ActiveStaticPrecompiles {
				if common.HexToAddress(address) == yokefellowTestUSDAddress {
					return nil, fmt.Errorf("test USD interface collides with static precompile")
				}
			}
			pair := erc20types.NewTokenPair(yokefellowTestUSDAddress, "tusd", erc20types.OWNER_MODULE)
			if err := pair.Validate(); err != nil {
				return nil, err
			}
			if err := k.SetToken(sdkCtx, pair); err != nil {
				return nil, err
			}
			if err := k.EnableDynamicPrecompile(sdkCtx, yokefellowTestUSDAddress); err != nil {
				return nil, err
			}
			sdkCtx.Logger().Info("Existing bank tUSD ERC20 interface activated", "address", yokefellowTestUSDAddress.Hex(), "height", plan.Height)
			return toVM, nil
		},
	)

	app.UpgradeKeeper.SetUpgradeHandler(
		YokefellowAtomicYESUpgrade,
		func(ctx context.Context, plan upgradetypes.Plan, fromVM module.VersionMap) (module.VersionMap, error) {
			sdkCtx := sdk.UnwrapSDKContext(ctx)
			if plan.Name != YokefellowAtomicYESUpgrade || plan.Height != sdkCtx.HeaderInfo().Height {
				return nil, fmt.Errorf("unexpected atomic YES upgrade plan")
			}
			store := sdkCtx.KVStore(app.keys[exchangeStoreKey])
			if !store.Has(exchangeConfigKey) || !store.Has(exchangePublicQueriesKey) || store.Has(exchangeAtomicYESKey) {
				return nil, fmt.Errorf("unexpected native exchange release state")
			}
			toVM, err := app.ModuleManager.RunMigrations(ctx, app.Configurator(), fromVM)
			if err != nil { return nil, err }
			engine, _, err := app.exchangeEngine(sdkCtx)
			if err != nil { return nil, err }
			if err := engine.EnableAtomicYES(); err != nil { return nil, err }
			store.Set(exchangeAtomicYESKey, []byte{1})
			sdkCtx.Logger().Info("Native YES atomic order quantities activated", "height", plan.Height)
			return toVM, nil
		},
	)

	upgradeInfo, err := app.UpgradeKeeper.ReadUpgradeInfoFromDisk()
	if err != nil {
		panic(err)
	}

	// A release that adds or renames stores must explicitly list those stores
	// here, and its handler must migrate their contents. This release mounts
	// the same stores as its predecessor, so the standard loader is sufficient.
	if upgradeInfo.Name == UpgradeName && !app.UpgradeKeeper.IsSkipHeight(upgradeInfo.Height) {
		storeUpgrades := storetypes.StoreUpgrades{
			Added: []string{},
		}
		// configure store loader that checks if version == upgradeHeight and applies store upgrades
		app.SetStoreLoader(upgradetypes.UpgradeStoreLoader(upgradeInfo.Height, &storeUpgrades))
	}
}
