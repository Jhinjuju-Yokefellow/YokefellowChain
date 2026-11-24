package evmd

import (
	"context"
	"fmt"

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
