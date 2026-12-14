package evmd

import (
 "testing"
 sdkmath "cosmossdk.io/math"
 sdk "github.com/cosmos/cosmos-sdk/types"
 authtypes "github.com/cosmos/cosmos-sdk/x/auth/types"
)

// This test-only method is called on the initialized production fixture.
// No private key, live stake, minting or external node is used.
func (app *EVMD) CheckFoundingReplacementFixture(t *testing.T,ctx sdk.Context){
 t.Helper()
 config,err:=app.foundingConfig(ctx)
 if err!=nil||config==nil{t.Fatalf("missing founding config: %v",err)}
 fund:=authtypes.NewModuleAddress(foundingModuleName)
 if app.AccountKeeper.GetModuleAddress(foundingModuleName)==nil{t.Fatal("unregistered module")}
 account,ok:=app.AccountKeeper.GetAccount(ctx,fund).(sdk.ModuleAccountI)
 if !ok||account.GetName()!=foundingModuleName||len(account.GetPermissions())!=0{t.Fatal("fund not controlled by module")}
 if !app.BankKeeper.GetBalance(ctx,fund,yesDenom).Amount.IsZero(){t.Fatal("genesis reserve not fully bonded")}
 entry:=config.Delegations[0]
 raw,err:=app.StakingKeeper.ValidatorAddressCodec().StringToBytes(entry.ValidatorAddress)
 if err!=nil{t.Fatal(err)}
 owner,err:=app.AccountKeeper.AddressCodec().BytesToString(raw)
 if err!=nil{t.Fatal(err)}
 val:=sdk.ValAddress(raw)
 amount:=sdkmath.NewInt(1_000_000_000_000_000_000)
 before,err:=app.StakingKeeper.GetValidator(ctx,val)
 if err!=nil{t.Fatal(err)}
 supply:=app.BankKeeper.GetSupply(ctx,yesDenom).Amount
 // Exercise actual staking keeper delegation and unbonding using the
 // operator's genesis operating balance. Test cache is discarded afterward.
 cache,_:=ctx.CacheContext()
 if err:=app.voluntaryFoundingBuyout(cache,owner,amount);err!=nil{t.Fatal(err)}
 after,err:=app.StakingKeeper.GetValidator(cache,val)
 if err!=nil||!after.Tokens.Equal(before.Tokens){t.Fatalf("voting stake changed: %v",err)}
 owned,err:=app.StakingKeeper.GetDelegation(cache,sdk.AccAddress(raw),val)
 if err!=nil||!after.TokensFromShares(owned.Shares).TruncateInt().Equal(amount.MulRaw(2)){t.Fatalf("operator stake not credited: %v",err)}
 delegation,err:=app.StakingKeeper.GetDelegation(cache,fund,val)
 if err!=nil||!after.TokensFromShares(delegation.Shares).TruncateInt().Equal(before.Tokens.Sub(amount.MulRaw(2))){t.Fatalf("principal mismatch: %v",err)}
 pending,err:=app.StakingKeeper.GetUnbondingDelegation(cache,fund,val)
 if err!=nil||len(pending.Entries)!=1||!pending.Entries[0].Balance.Equal(amount){t.Fatalf("unbonding mismatch: %v",err)}
 if !app.BankKeeper.GetBalance(cache,fund,yesDenom).Amount.IsZero()||!app.BankKeeper.GetSupply(cache,yesDenom).Amount.Equal(supply){t.Fatal("early release or supply change")}
 companyRaw,err:=app.StakingKeeper.ValidatorAddressCodec().StringToBytes(config.CompanyValidator)
 if err!=nil{t.Fatal(err)}
 company,err:=app.AccountKeeper.AddressCodec().BytesToString(companyRaw)
 if err!=nil{t.Fatal(err)}
 if err:=app.voluntaryFoundingBuyout(cache,company,amount);err==nil{t.Fatal("company buyout accepted")}
 if err:=app.voluntaryFoundingBuyout(cache,owner,before.Tokens);err==nil{t.Fatal("overbuyout accepted")}
 if err:=app.voluntaryFoundingBuyout(cache,owner,sdkmath.ZeroInt());err==nil{t.Fatal("zero buyout accepted")}
 t.Log("module custody, real keeper replacement, equal voting stake, pending unbonding and rejected buyouts verified")
}
