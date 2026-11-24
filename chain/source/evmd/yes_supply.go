package evmd

import (
 "fmt"
 "math/big"

 sdkmath "cosmossdk.io/math"
 sdk "github.com/cosmos/cosmos-sdk/types"
 minttypes "github.com/cosmos/cosmos-sdk/x/mint/types"
 "github.com/cosmos/evm/evmd/yespolicy"
)

func (app *EVMD) reconcileYESSupply(ctx sdk.Context) error {
 s,err:=app.readYESIssuance(ctx)
 if err!=nil || s==nil{return err}
 credit,ok:=new(big.Int).SetString(s.GenesisCredit,10)
 if !ok{return fmt.Errorf("invalid YES genesis credit")}
 gross,err:=yespolicy.GrossIssued(s.IssuedThrough,credit)
 if err!=nil{return err}
 actual:=app.BankKeeper.GetSupply(ctx,yesDenom).Amount.BigInt()
 loss,err:=s.Supply.Observe(gross,actual)
 if err!=nil{return err}
 if loss.Sign()==0{return nil}
 if err:=app.saveYESIssuance(ctx,s);err!=nil{return err}
 ctx.EventManager().EmitEvent(sdk.NewEvent("yokefellow_supply_reduction",
  sdk.NewAttribute("reduced_fellow",loss.String()),
  sdk.NewAttribute("native_supply_fellow",actual.String())))
 return nil
}

// Called only by the same authenticated treasury self-transfer path as
// annual issuance, with a distinct memo. Recovered YES funds the standard
// governance-controlled community pool, not the treasury or penalized account.
func(app *EVMD) recoverYESSupply(ctx sdk.Context,s *yesIssuanceState,actual,gross *big.Int) error {
 amount,err:=s.Supply.Recover(gross,actual)
 if err!=nil{return err}
 coins:=sdk.NewCoins(sdk.NewCoin(yesDenom,sdkmath.NewIntFromBigInt(amount)))
 if err:=app.MintKeeper.MintCoins(ctx,coins);err!=nil{return err}
 if err:=app.DistrKeeper.FundCommunityPool(ctx,coins,app.AccountKeeper.GetModuleAddress(minttypes.ModuleName));err!=nil{return err}
 if err:=app.saveYESIssuance(ctx,s);err!=nil{return err}
 ctx.EventManager().EmitEvent(sdk.NewEvent("yokefellow_supply_recovery",
  sdk.NewAttribute("restored_fellow",amount.String()),
  sdk.NewAttribute("destination","community_pool")))
 return nil
}
