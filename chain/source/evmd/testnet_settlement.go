// Copyright Yokefellow Inc. Licensed under Apache-2.0.
// Copied into testnet builds only by scripts/mainnet_prepare.py.
package evmd

import (
    "context"
    "fmt"
    "strings"

    sdk "github.com/cosmos/cosmos-sdk/types"
    "github.com/cosmos/cosmos-sdk/types/module"
    minttypes "github.com/cosmos/cosmos-sdk/x/mint/types"
    upgradetypes "github.com/cosmos/cosmos-sdk/x/upgrade/types"
)

const testnetSettlementUpgrade = "yokefellow-testnet-usdc-settlement-v1"
const testnetSettlementChain = "yokefellow-testnet-2"
const testnetSettlementSourceChain = "injective-888"
const testnetSettlementSourceDenom = "erc20:0x0C382e685bbeeFE5d3d9C29e29E341fEE8E84C5d"
const testnetSettlementVoucher = "ibc/2547906198C60129474CC58DEA82084E5B6D39E993D29E345D83925C2B988A7F"
var testnetSettlementActivationKey = []byte("yokefellow/testnet-usdc-settlement/active/v1")

// Preserve the canonical symbol and six-decimal interface for platform parity,
// but accept only the precise testnet route observed in the live round trip.
// Bank denominations and IBC provenance are case-sensitive.
func isApprovedTestnetUSDC(p *RegisterIBCAssetProposal) bool {
    return p != nil && p.Symbol == "USDC" && p.Decimals == 6 &&
        p.Name == "Testnet USD Coin" &&
        p.SourceChainId == testnetSettlementSourceChain &&
        p.SourceDenom == testnetSettlementSourceDenom &&
        p.LocalChannelId == "channel-0" &&
        p.SourceChannelId == "channel-77200" &&
        p.ConnectionId == "connection-0" &&
        p.ClientId == "07-tendermint-0" &&
        p.DestinationDenom == testnetSettlementVoucher
}

// Do not allow the verified test asset to occupy a different symbol or be
// registered through a different channel, case alias, or decimal count.
func validateTestnetUSDCProposal(p *RegisterIBCAssetProposal) error {
    if p == nil { return fmt.Errorf("nil asset proposal") }
    if p.SourceChainId == testnetSettlementSourceChain &&
        strings.EqualFold(p.SourceDenom, testnetSettlementSourceDenom) &&
        !isApprovedTestnetUSDC(p) {
        return fmt.Errorf("testnet USDC requires the verified direct route and Testnet USD Coin metadata")
    }
    return nil
}

func validateTestnetSettlementRegistration(activated bool, p *RegisterIBCAssetProposal) error {
    if err := validateTestnetUSDCProposal(p); err != nil { return err }
    if isApprovedTestnetUSDC(p) && !activated {
        return fmt.Errorf("testnet settlement upgrade has not activated")
    }
    if activated && p.Symbol == "USDC" && !isApprovedTestnetUSDC(p) {
        return fmt.Errorf("Testnet-2 settlement requires verified Injective testnet USDC")
    }
    return nil
}

func (app *EVMD) testnetSettlementEnabled(ctx sdk.Context) bool {
    return ctx.ChainID() == testnetSettlementChain &&
        ctx.KVStore(app.keys[exchangeStoreKey]).Has(testnetSettlementActivationKey)
}

func (app *EVMD) validateTestnetSettlementRegistration(ctx sdk.Context, p *RegisterIBCAssetProposal) error {
    if ctx.ChainID() != testnetSettlementChain { return fmt.Errorf("wrong testnet identity") }
    return validateTestnetSettlementRegistration(app.testnetSettlementEnabled(ctx), p)
}

// Only the Testnet-2 build registers this new handler. The upgrade changes
// one flag in the existing exchange store; registration still requires a
// separate successful governance proposal and the existing live IBC,
// positive voucher supply, metadata and bank-backed interface checks.
func (app *EVMD) RegisterTestnetSettlementUpgrade() {
    app.UpgradeKeeper.SetUpgradeHandler(testnetSettlementUpgrade,
        func(c context.Context, plan upgradetypes.Plan, fromVM module.VersionMap) (module.VersionMap, error) {
            ctx := sdk.UnwrapSDKContext(c)
            if ctx.ChainID() != testnetSettlementChain || plan.Name != testnetSettlementUpgrade ||
                plan.Height != ctx.HeaderInfo().Height { return nil, fmt.Errorf("wrong Testnet-2 settlement upgrade") }
            if !ctx.KVStore(app.keys[minttypes.StoreKey]).Has(validatorMaintenanceActivationKey) {
                return nil, fmt.Errorf("validator maintenance must activate first")
            }
            store := ctx.KVStore(app.keys[exchangeStoreKey])
            if !store.Has(exchangeConfigKey) || store.Has(testnetSettlementActivationKey) {
                return nil, fmt.Errorf("unexpected exchange activation state")
            }
            // Avoid activating over a previously approved conflicting market asset.
            if store.Has(assetSymbolKey("USDC")) {
                return nil, fmt.Errorf("unexpected existing USDC registry entry; review before scheduling")
            }
            toVM, err := app.ModuleManager.RunMigrations(c, app.Configurator(), fromVM)
            if err != nil { return nil, err }
            store.Set(testnetSettlementActivationKey, []byte{1})
            ctx.EventManager().EmitEvent(sdk.NewEvent("yokefellow_testnet_usdc_settlement_activated",
                sdk.NewAttribute("denom", testnetSettlementVoucher),
                sdk.NewAttribute("source_chain", testnetSettlementSourceChain),
                sdk.NewAttribute("source_denom", testnetSettlementSourceDenom)))
            return toVM, nil
        })
    app.RegisterTestnetCombinedUpgrade()
}


// A new, independently named proposal is required. Never reuse the old
// maintenance proposal with a different binary or silently change its scope.
const testnetCombinedUpgrade = "yokefellow-testnet-maintenance-settlement-v1"
const testnetRegistrationInfoPrefix = "yokefellow-testnet-usdc-evidence-sha256="

// The new governance proposal explicitly authorizes this single asset using
// its evidence digest in the scheduled plan. It cannot select another token,
// channel, name, symbol, precision, or mint arbitrary balances.
func testnetCombinedRegistrationProposal(info string) (*RegisterIBCAssetProposal, error) {
    digest, ok := strings.CutPrefix(info, testnetRegistrationInfoPrefix)
    if !ok || !ibcAssetHashPattern.MatchString(digest) || digest == strings.Repeat("0",64) {
        return nil, fmt.Errorf("no valid explicitly approved testnet USDC evidence digest")
    }
    p := &RegisterIBCAssetProposal{
        Title: "Register verified Testnet-2 USDC",
        Description: "Approved by the combined Testnet-2 software upgrade; requires live IBC provenance and positive voucher supply.",
        DestinationDenom: testnetSettlementVoucher,
        SourceChainId: testnetSettlementSourceChain,
        LocalChannelId: "channel-0",
        SourceChannelId: "channel-77200",
        SourceDenom: testnetSettlementSourceDenom,
        ConnectionId: "connection-0",
        ClientId: "07-tendermint-0",
        Name: "Testnet USD Coin",
        Symbol: "USDC",
        Decimals: 6,
        EvidenceSha256: digest,
    }
    if err := p.ValidateBasic(); err != nil { return nil, err }
    return p, nil
}

func (app *EVMD) RegisterTestnetCombinedUpgrade() {
    app.UpgradeKeeper.SetUpgradeHandler(testnetCombinedUpgrade,
        func(c context.Context, plan upgradetypes.Plan, fromVM module.VersionMap) (module.VersionMap, error) {
            ctx := sdk.UnwrapSDKContext(c)
            if ctx.ChainID() != testnetSettlementChain || plan.Name != testnetCombinedUpgrade ||
                plan.Height != ctx.HeaderInfo().Height { return nil, fmt.Errorf("wrong Testnet-2 combined upgrade") }
            mintStore := ctx.KVStore(app.keys[minttypes.StoreKey])
            exchangeStore := ctx.KVStore(app.keys[exchangeStoreKey])
            // RC.3 -> combined only; keep the earlier sequential plans intact.
            if mintStore.Has(validatorMaintenanceActivationKey) || mintStore.Has(maintenanceStateKey) ||
                !exchangeStore.Has(exchangeConfigKey) || exchangeStore.Has(testnetSettlementActivationKey) {
                return nil, fmt.Errorf("unexpected pre-combined-upgrade state")
            }
            if exchangeStore.Has(assetSymbolKey("USDC")) {
                return nil, fmt.Errorf("existing USDC registry entry; review before scheduling")
            }
            toVM, err := app.ModuleManager.RunMigrations(c, app.Configurator(), fromVM)
            if err != nil { return nil, err }
            mintStore.Set(validatorMaintenanceActivationKey, []byte{1})
            exchangeStore.Set(testnetSettlementActivationKey, []byte{1})
            maintenanceEvent(ctx, "yokefellow_maintenance_upgrade_activated", "", 0, "testnet-only maintenance and onboarding")
            ctx.EventManager().EmitEvent(sdk.NewEvent("yokefellow_testnet_usdc_settlement_activated",
                sdk.NewAttribute("denom", testnetSettlementVoucher),
                sdk.NewAttribute("source_chain", testnetSettlementSourceChain),
                sdk.NewAttribute("source_denom", testnetSettlementSourceDenom)))

            // Existing governance registration handler independently checks the
            // live trace, open path, active client, supply, ERC20 and metadata.
            // Its cached write is atomic. If any check fails, the new features
            // still activate and the ledger continues. Registration is then
            // deferred to a separate regular governance action, not bypassed.
            p, registrationErr := testnetCombinedRegistrationProposal(plan.Info)
            if registrationErr == nil {
                registrationErr = app.ibcAssetGovHandler(ctx, p)
            }
            if registrationErr != nil {
                ctx.EventManager().EmitEvent(sdk.NewEvent("yokefellow_testnet_usdc_registration_deferred",
                    sdk.NewAttribute("denom", testnetSettlementVoucher),
                    sdk.NewAttribute("reason", registrationErr.Error())))
            } else {
                ctx.EventManager().EmitEvent(sdk.NewEvent("yokefellow_testnet_usdc_registration_combined",
                    sdk.NewAttribute("denom", testnetSettlementVoucher),
                    sdk.NewAttribute("evidence_sha256", p.EvidenceSha256)))
            }
            return toVM, nil
        })
}
