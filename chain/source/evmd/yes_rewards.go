package evmd

import (
 "fmt"
 "math/big"
 "time"

 sdkmath "cosmossdk.io/math"
 sdk "github.com/cosmos/cosmos-sdk/types"
 authtypes "github.com/cosmos/cosmos-sdk/x/auth/types"
 minttypes "github.com/cosmos/cosmos-sdk/x/mint/types"
 "github.com/cosmos/evm/evmd/yespolicy"
)

func (app *EVMD) validateYESRewards(ctx sdk.Context,s *yesIssuanceState,now time.Time) error {
 if len(s.ReserveStarts)!=s.IssuedThrough || s.FeeRemainder<0 || s.FeeRemainder>=5 {return fmt.Errorf("invalid YES reward ledger")}
 for i,start:=range s.ReserveStarts {
  if yespolicy.DueThrough(s.Start,start)<i+1 {return fmt.Errorf("premature YES reward tranche")}
 }
 committed,vested,err:=yespolicy.ReserveTotals(s.ReserveStarts,now)
 if err!=nil{return err}
 paid,ok:=new(big.Int).SetString(s.ReserveReleased,10)
 if !ok || paid.Sign()<0 || paid.Cmp(vested)>0 {return fmt.Errorf("invalid released YES reserve")}
 held:=app.BankKeeper.GetBalance(ctx,app.AccountKeeper.GetModuleAddress(minttypes.ModuleName),yesDenom).Amount.BigInt()
 if held.Cmp(new(big.Int).Sub(committed,paid))<0 {return fmt.Errorf("YES reserve underfunded")}
 return nil
}

// Called before Cosmos distribution. Native fees are split first, then the
// separately funded reserve release is added to the fee collector. This avoids
// taxing issuance rewards a second time. Cosmos retains its standard validator
// commission, stake-based reward accounting, withdrawals and rounding handling.
func (app *EVMD) prepareYESRewards(ctx sdk.Context) error {
 s,err:=app.readYESIssuance(ctx)
 if err!=nil || s==nil{return err}
 if err:=app.validateYESRewards(ctx,s,ctx.BlockTime());err!=nil{return err}
 // No distribution takes place at height one or without previous voting power.
 if ctx.BlockHeight()<=1 || len(ctx.VoteInfos())==0{return nil}
 var power int64
 for _,vote:=range ctx.VoteInfos(){power+=vote.Validator.Power}
 if power<=0{return nil}
 treasury,err:=app.yesTreasury(ctx,s.Treasury)
 if err!=nil{return err}
 // The approved company cut is an actual transfer, not a community tax.
 // Prevent any second tax on the 80% reward share or the 5% issuance reserve.
 params,err:=app.DistrKeeper.Params.Get(ctx)
 if err!=nil{return err}
 if !params.CommunityTax.IsZero(){
  params.CommunityTax=sdkmath.LegacyZeroDec()
  if err:=app.DistrKeeper.Params.Set(ctx,params);err!=nil{return err}
 }
 collector:=app.AccountKeeper.GetModuleAddress(authtypes.FeeCollectorName)
 fees:=app.BankKeeper.GetBalance(ctx,collector,yesDenom).Amount.BigInt()
 cut,_,carry,err:=yespolicy.FeeSplit(fees,s.FeeRemainder)
 if err!=nil{return err}
 if cut.Sign()>0 {
  if err:=app.BankKeeper.SendCoinsFromModuleToAccount(ctx,authtypes.FeeCollectorName,treasury,sdk.NewCoins(sdk.NewCoin(yesDenom,sdkmath.NewIntFromBigInt(cut))));err!=nil{return err}
 }
 _,vested,err:=yespolicy.ReserveTotals(s.ReserveStarts,ctx.BlockTime())
 if err!=nil{return err}
 paid,_:=new(big.Int).SetString(s.ReserveReleased,10)
 release:=new(big.Int).Sub(vested,paid)
 if release.Sign()>0 {
  if err:=app.MintKeeper.AddCollectedFees(ctx,sdk.NewCoins(sdk.NewCoin(yesDenom,sdkmath.NewIntFromBigInt(release))));err!=nil{return err}
  s.ReserveReleased=vested.String()
 }
 s.FeeRemainder=carry
 if err:=app.saveYESIssuance(ctx,s);err!=nil{return err}
 if fees.Sign()>0 || release.Sign()>0 {
  ctx.EventManager().EmitEvent(sdk.NewEvent("yokefellow_native_rewards",
   sdk.NewAttribute("fees_fellow",fees.String()),
   sdk.NewAttribute("treasury_fellow",cut.String()),
   sdk.NewAttribute("validator_fee_fellow",new(big.Int).Sub(fees,cut).String()),
   sdk.NewAttribute("reserve_release_fellow",release.String())))
 }
 return nil
}
