package evmd

import (
 "context"
 "encoding/hex"
 "encoding/json"
 "fmt"
 "math/big"
 "strings"

 sdkmath "cosmossdk.io/math"
 sdk "github.com/cosmos/cosmos-sdk/types"
 authtypes "github.com/cosmos/cosmos-sdk/x/auth/types"
 banktypes "github.com/cosmos/cosmos-sdk/x/bank/types"
 minttypes "github.com/cosmos/cosmos-sdk/x/mint/types"
 "github.com/cosmos/evm/evmd/yespolicy"
)

const infrastructureModule = "yokefellow_infrastructure"
const infrastructurePayoutPrefix = "yokefellow:infra:v1:"
const infrastructureAwardPrefix = "yokefellow/infrastructure/award/v1/"

// Only the fee collector can credit the no-signer reserve. Any unexpected
// balance is not counted as available fees or exposed to the payout route.
func restrictInfrastructureDeposits(_ context.Context,from,to sdk.AccAddress,coins sdk.Coins)(sdk.AccAddress,error){
 if to.Equals(authtypes.NewModuleAddress(infrastructureModule)) &&
  (!from.Equals(authtypes.NewModuleAddress(authtypes.FeeCollectorName)) || len(coins)!=1 || coins[0].Denom!=yesDenom) {
  return nil,fmt.Errorf("infrastructure reserve accepts only native fee collector credits")
 }
 return to,nil
}

func infrastructureAmount(value string)(*big.Int,error){
 if value=="" {return new(big.Int),nil}
 n,ok:=new(big.Int).SetString(value,10)
 if !ok||n.Sign()<0||n.BitLen()>256||n.String()!=value {return nil,fmt.Errorf("invalid infrastructure amount")}
 return n,nil
}

func (app *EVMD) infrastructureAvailable(ctx sdk.Context,s *yesIssuanceState)(collected,paid,available *big.Int,err error){
 collected,err=infrastructureAmount(s.InfrastructureCollected)
 if err!=nil{return nil,nil,nil,err}
 paid,err=infrastructureAmount(s.InfrastructurePaid)
 if err!=nil{return nil,nil,nil,err}
 available=new(big.Int).Sub(collected,paid)
 addr:=app.AccountKeeper.GetModuleAddress(infrastructureModule)
 if addr==nil||available.Sign()<0||app.BankKeeper.GetBalance(ctx,addr,yesDenom).Amount.BigInt().Cmp(available)<0{
  return nil,nil,nil,fmt.Errorf("infrastructure custody does not cover collected minus paid fees")
 }
 return collected,paid,available,nil
}

// Mainnet enables the selected 60/20/20 split. Legacy disposable development
// chains retain their original 80/20 reward fixture and cannot spend the pool.
// The separately vested annual issuance reserve is released only AFTER this.
func (app *EVMD) routeYESNativeFees(ctx sdk.Context,s *yesIssuanceState,fees *big.Int)(treasuryCut,infrastructure,validators *big.Int,err error){
 treasury,err:=app.yesTreasury(ctx,s.Treasury)
 if err!=nil{return nil,nil,nil,err}
 var carry int64
 infrastructure=new(big.Int)
 if ctx.ChainID()=="yokefellow-1" {
  treasuryCut,infrastructure,validators,carry,err=yespolicy.InfrastructureFeeSplit(fees,s.FeeRemainder)
 }else{
  treasuryCut,validators,carry,err=yespolicy.FeeSplit(fees,s.FeeRemainder)
 }
 if err!=nil{return nil,nil,nil,err}
 if ctx.ChainID()=="yokefellow-1" {
  collected,_,_,err:=app.infrastructureAvailable(ctx,s)
  if err!=nil{return nil,nil,nil,err}
  if infrastructure.Sign()>0 {
   if err:=app.BankKeeper.SendCoinsFromModuleToModule(ctx,authtypes.FeeCollectorName,infrastructureModule,sdk.NewCoins(sdk.NewCoin(yesDenom,sdkmath.NewIntFromBigInt(infrastructure))));err!=nil{return nil,nil,nil,err}
   s.InfrastructureCollected=new(big.Int).Add(collected,infrastructure).String()
  }
 }
 if treasuryCut.Sign()>0{
  if err:=app.BankKeeper.SendCoinsFromModuleToAccount(ctx,authtypes.FeeCollectorName,treasury,sdk.NewCoins(sdk.NewCoin(yesDenom,sdkmath.NewIntFromBigInt(treasuryCut))));err!=nil{return nil,nil,nil,err}
 }
 s.FeeRemainder=carry
 return treasuryCut,infrastructure,validators,nil
}

type infrastructureAwardReceipt struct {
 Recipient string `json:"recipient"`
 Amount string `json:"amount_yoke"`
 Height int64 `json:"height"`
}

// Payouts require a standard signed treasury self-transfer of one atomic yoke.
// The memo binds a unique accepted-service award digest, recipient and amount.
// This is manual treasury-authorized settlement, not automated SLA verification.
// A new ID cannot substitute for off-chain duplicate-service review; the chain
// enforces one payout per ID and available collected fees.
func (app *EVMD) infrastructurePayout(ctx sdk.Context,tx sdk.Tx)(sdk.Context,error){
 if ctx.ChainID()!="yokefellow-1"{return ctx,fmt.Errorf("infrastructure payouts require the mainnet candidate")}
 memo,ok:=tx.(sdk.TxWithMemo)
 if !ok||!strings.HasPrefix(memo.GetMemo(),infrastructurePayoutPrefix){return ctx,fmt.Errorf("missing infrastructure award memo")}
 args:=strings.Split(strings.TrimPrefix(memo.GetMemo(),infrastructurePayoutPrefix),":")
 if len(args)!=3||len(args[0])!=64||strings.ToLower(args[0])!=args[0]{return ctx,fmt.Errorf("invalid infrastructure award identifier")}
 if _,err:=hex.DecodeString(args[0]);err!=nil{return ctx,fmt.Errorf("invalid infrastructure award identifier")}
 amount,err:=infrastructureAmount(args[2])
 if err!=nil||amount.Sign()<=0{return ctx,fmt.Errorf("invalid infrastructure payment amount")}
 cache,write:=ctx.CacheContext()
 s,err:=app.readYESIssuance(cache)
 if err!=nil{return ctx,err}
 if s==nil{return ctx,fmt.Errorf("YES issuance is not configured")}
 msgs:=tx.GetMsgs()
 if len(msgs)!=1{return ctx,fmt.Errorf("award requires exactly one signed treasury self-transfer")}
 msg,ok:=msgs[0].(*banktypes.MsgSend)
 if !ok||msg.FromAddress!=s.Treasury||msg.ToAddress!=s.Treasury||len(msg.Amount)!=1||msg.Amount[0].Denom!=yesDenom||!msg.Amount[0].Amount.Equal(sdkmath.OneInt()){
  return ctx,fmt.Errorf("award requires a signed one-atomic-yoke treasury self-transfer")
 }
 if args[1]==s.Treasury{return ctx,fmt.Errorf("infrastructure reserve cannot pay the ordinary treasury")}
 recipient,err:=app.yesTreasury(cache,args[1])
 if err!=nil{return ctx,err}
 store:=cache.KVStore(app.keys[minttypes.StoreKey])
 key:=[]byte(infrastructureAwardPrefix+args[0])
 if store.Has(key){return ctx,fmt.Errorf("infrastructure award already paid")}
 _,paid,available,err:=app.infrastructureAvailable(cache,s)
 if err!=nil{return ctx,err}
 if amount.Cmp(available)>0{return ctx,fmt.Errorf("infrastructure award exceeds collected available fees")}
 if err:=app.BankKeeper.SendCoinsFromModuleToAccount(cache,infrastructureModule,recipient,sdk.NewCoins(sdk.NewCoin(yesDenom,sdkmath.NewIntFromBigInt(amount))));err!=nil{return ctx,err}
 s.InfrastructurePaid=new(big.Int).Add(paid,amount).String()
 if _,_,_,err:=app.infrastructureAvailable(cache,s);err!=nil{return ctx,err}
 if err:=app.saveYESIssuance(cache,s);err!=nil{return ctx,err}
 receipt,err:=json.Marshal(infrastructureAwardReceipt{Recipient:args[1],Amount:amount.String(),Height:ctx.BlockHeight()})
 if err!=nil{return ctx,err}
 store.Set(key,receipt)
 cache.EventManager().EmitEvent(sdk.NewEvent("yokefellow_infrastructure_award",sdk.NewAttribute("award_id",args[0]),sdk.NewAttribute("recipient",args[1]),sdk.NewAttribute("amount_yoke",amount.String()),sdk.NewAttribute("available_yoke",new(big.Int).Sub(available,amount).String())))
 write()
 return ctx,nil
}
