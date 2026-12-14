package evmd

import (
 "bytes"
 "encoding/json"
 "fmt"
 "strconv"
 "strings"
 "time"

 sdkmath "cosmossdk.io/math"
 sdk "github.com/cosmos/cosmos-sdk/types"
 banktypes "github.com/cosmos/cosmos-sdk/x/bank/types"
 minttypes "github.com/cosmos/cosmos-sdk/x/mint/types"
 stakingkeeper "github.com/cosmos/cosmos-sdk/x/staking/keeper"
 stakingtypes "github.com/cosmos/cosmos-sdk/x/staking/types"
 "github.com/cosmos/evm/evmd/yespolicy"
)

const restakeMemoPrefix="yokefellow:restake:v1:"
const foundingInterval=7*24*time.Hour
const personalInterval=24*time.Hour
var foundingLastKey=[]byte("yokefellow/founding-last/v1")
var restakePrefix=[]byte("yokefellow/restake/v1/")
var restakeEnd=[]byte("yokefellow/restake/v10")
var restakeCursor=[]byte("yokefellow/restake-cursor/v1")

type personalRestake struct {
 Owner string `json:"owner"`
 Validator string `json:"validator"`
 Percent int `json:"percent"`
 LastAttempt time.Time `json:"last_attempt"`
}

func (app *EVMD) foundingConfig(ctx sdk.Context)(*foundingGenesisConfig,error){
 raw:=ctx.KVStore(app.keys[minttypes.StoreKey]).Get(foundingRegistryKey)
 if raw==nil{return nil,nil}
 var config foundingGenesisConfig
 if err:=json.Unmarshal(raw,&config);err!=nil{return nil,err}
 return &config,nil
}

func personalKey(owner,validator string)[]byte{
 return []byte(string(restakePrefix)+owner+"/"+validator)
}

func (app *EVMD) readPersonalRestake(ctx sdk.Context,owner,validator string)(*personalRestake,error){
 raw:=ctx.KVStore(app.keys[minttypes.StoreKey]).Get(personalKey(owner,validator))
 if raw==nil{return nil,nil}
 var p personalRestake
 if err:=json.Unmarshal(raw,&p);err!=nil{return nil,err}
 return &p,nil
}

func (app *EVMD) setPersonalRestake(ctx sdk.Context,tx sdk.Tx)(sdk.Context,error){
 memoTx,ok:=tx.(sdk.TxWithMemo)
 if !ok || !strings.HasPrefix(memoTx.GetMemo(),restakeMemoPrefix){return ctx,nil}
 if ctx.ChainID()!="yokefellow-1"{return ctx,fmt.Errorf("restaking only enabled on Yokefellow mainnet")}
 config,err:=app.foundingConfig(ctx)
 if err!=nil{return ctx,err}
 if config==nil{return ctx,fmt.Errorf("restaking unavailable without founding configuration")}
 args:=strings.Split(strings.TrimPrefix(memoTx.GetMemo(),restakeMemoPrefix),":")
 if len(args)!=2{return ctx,fmt.Errorf("use restake memo with validator and percentage")}
 percent,err:=strconv.Atoi(args[1])
 if err!=nil || percent<0 || percent>100 || strconv.Itoa(percent)!=args[1]{return ctx,fmt.Errorf("restaking percentage must be 0 through 100")}
 msgs:=tx.GetMsgs()
 if len(msgs)!=1{return ctx,fmt.Errorf("restaking requires one signed self-transfer")}
 msg,ok:=msgs[0].(*banktypes.MsgSend)
 if !ok || msg.FromAddress!=msg.ToAddress || len(msg.Amount)!=1 || msg.Amount[0].Denom!=yesDenom || !msg.Amount[0].Amount.Equal(sdkmath.OneInt()) || msg.FromAddress==config.FundingAccount{return ctx,fmt.Errorf("invalid restaking authorization")}
 owner,err:=app.yesTreasury(ctx,msg.FromAddress)
 if err!=nil{return ctx,err}
 val,err:=app.StakingKeeper.ValidatorAddressCodec().StringToBytes(args[0])
 if err!=nil{return ctx,err}
 canonical,err:=app.StakingKeeper.ValidatorAddressCodec().BytesToString(val)
 if err!=nil || canonical!=args[0]{return ctx,fmt.Errorf("invalid validator")}
 store:=ctx.KVStore(app.keys[minttypes.StoreKey])
 key:=personalKey(msg.FromAddress,canonical)
 if percent==0{store.Delete(key);return ctx,nil}
 if _,err:=app.StakingKeeper.GetDelegation(ctx,owner,sdk.ValAddress(val));err!=nil{return ctx,err}
 // Never override an independently selected distribution withdrawal address.
 // Opt-in requires rewards to be sent to the owner's own account.
 withdraw,err:=app.DistrKeeper.GetDelegatorWithdrawAddr(ctx,owner)
 if err!=nil{return ctx,err}
 if !bytes.Equal(withdraw,owner){return ctx,fmt.Errorf("restaking requires your own reward withdrawal address")}
 previous,err:=app.readPersonalRestake(ctx,msg.FromAddress,canonical)
 if err!=nil{return ctx,err}
 p:=personalRestake{Owner:msg.FromAddress,Validator:canonical,Percent:percent,LastAttempt:ctx.BlockTime()}
 if previous!=nil{p.LastAttempt=previous.LastAttempt}
 raw,err:=json.Marshal(p)
 if err!=nil{return ctx,err}
 store.Set(key,raw)
 ctx.EventManager().EmitEvent(sdk.NewEvent("yokefellow_restake_setting",sdk.NewAttribute("owner",p.Owner),sdk.NewAttribute("validator",p.Validator),sdk.NewAttribute("percent",strconv.Itoa(percent))))
 return ctx,nil
}

func (app *EVMD) settleFoundingValidator(ctx sdk.Context,config *foundingGenesisConfig,e foundingGenesisEntry)error{
 fund,err:=app.yesTreasury(ctx,config.FundingAccount)
 if err!=nil{return err}
 raw,err:=app.StakingKeeper.ValidatorAddressCodec().StringToBytes(e.ValidatorAddress)
 if err!=nil{return err}
 val:=sdk.ValAddress(raw)
 operator:=sdk.AccAddress(raw)
 owner,err:=app.AccountKeeper.AddressCodec().BytesToString(raw)
 if err!=nil{return err}
 withdraw,err:=app.DistrKeeper.GetDelegatorWithdrawAddr(ctx,fund)
 if err!=nil{return err}
 if !bytes.Equal(withdraw,fund){return fmt.Errorf("funding withdrawal address changed")}
 v,err:=app.StakingKeeper.GetValidator(ctx,val)
 if err!=nil{return err}
 if !v.IsBonded() || v.Jailed{return fmt.Errorf("founding validator not active")}
 d,err:=app.StakingKeeper.GetDelegation(ctx,fund,val)
 if err!=nil{return err}
 principal:=v.TokensFromShares(d.Shares).TruncateInt()
 if !principal.IsPositive(){return nil}
 rewards,err:=app.DistrKeeper.WithdrawDelegationRewards(ctx,fund,val)
 if err!=nil{return err}
 net:=rewards.AmountOf(yesDenom)
 if !net.IsPositive(){return nil}
 p,err:=yespolicy.PlanFoundingBuyout(net.BigInt(),principal.BigInt())
 if err!=nil{return err}
 replacement:=sdkmath.NewIntFromBigInt(p.ReplacementBond)
 // Compensation and replacement funds come only from the rewards just
 // collected. The operator receives both, then bonds the replacement.
 if err:=app.BankKeeper.SendCoins(ctx,fund,operator,sdk.NewCoins(sdk.NewCoin(yesDenom,net)));err!=nil{return err}
 if !replacement.IsPositive(){return nil}
 server:=stakingkeeper.NewMsgServerImpl(app.StakingKeeper)
 before,err:=app.StakingKeeper.GetValidator(ctx,val)
 if err!=nil{return err}
 if _,err:=server.Delegate(ctx,&stakingtypes.MsgDelegate{DelegatorAddress:owner,ValidatorAddress:e.ValidatorAddress,Amount:sdk.NewCoin(yesDenom,replacement)});err!=nil{return err}
 after,err:=app.StakingKeeper.GetValidator(ctx,val)
 if err!=nil{return err}
 if after.Tokens.LT(before.Tokens.Add(replacement)){return fmt.Errorf("replacement bond not credited")}
 // Determine the real amount unbonded via SDK share conversion. A cache
 // rollback prevents releasing excess or reducing validator total stake.
 shares,err:=app.StakingKeeper.ValidateUnbondAmount(ctx,fund,val,replacement)
 if err!=nil{return err}
 if !shares.IsPositive(){return fmt.Errorf("replacement too small for share precision")}
 _,released,err:=app.StakingKeeper.Undelegate(ctx,fund,val,shares)
 if err!=nil{return err}
 final,err:=app.StakingKeeper.GetValidator(ctx,val)
 if err!=nil{return err}
 if !released.IsPositive() || released.GT(replacement) || final.Tokens.LT(before.Tokens){return fmt.Errorf("unsafe treasury principal release")}
 ctx.EventManager().EmitEvent(sdk.NewEvent("yokefellow_founding_buyout",
 sdk.NewAttribute("validator",e.ValidatorAddress),sdk.NewAttribute("net_yoke",net.String()),sdk.NewAttribute("compensation_yoke",p.Compensation.String()),sdk.NewAttribute("replacement_yoke",replacement.String()),sdk.NewAttribute("unbonding_yoke",released.String())))
 return nil
}

func (app *EVMD) settlePersonalRestake(ctx sdk.Context,p personalRestake)error{
 owner,err:=app.yesTreasury(ctx,p.Owner)
 if err!=nil{return err}
 withdraw,err:=app.DistrKeeper.GetDelegatorWithdrawAddr(ctx,owner)
 if err!=nil{return err}
 if !bytes.Equal(withdraw,owner){return fmt.Errorf("reward withdrawal address changed")}
 raw,err:=app.StakingKeeper.ValidatorAddressCodec().StringToBytes(p.Validator)
 if err!=nil{return err}
 val:=sdk.ValAddress(raw)
 v,err:=app.StakingKeeper.GetValidator(ctx,val)
 if err!=nil{return err}
 if !v.IsBonded() || v.Jailed{return fmt.Errorf("restaking validator not active")}
 rewards,err:=app.DistrKeeper.WithdrawDelegationRewards(ctx,owner,val)
 if err!=nil{return err}
 net:=rewards.AmountOf(yesDenom)
 // Self-delegating validators can include their own commission.
 if bytes.Equal(owner,val){
  commission,err:=app.DistrKeeper.GetValidatorAccumulatedCommission(ctx,val)
  if err!=nil{return err}
  if !commission.Commission.IsZero(){
   collected,err:=app.DistrKeeper.WithdrawValidatorCommission(ctx,val)
   if err!=nil{return err}
   net=net.Add(collected.AmountOf(yesDenom))
  }
 }
 if !net.IsPositive(){return nil}
 bond,liquid,err:=yespolicy.PlanRestake(net.BigInt(),p.Percent)
 if err!=nil{return err}
 amount:=sdkmath.NewIntFromBigInt(bond)
 if amount.IsPositive(){
  if _,err:=stakingkeeper.NewMsgServerImpl(app.StakingKeeper).Delegate(ctx,&stakingtypes.MsgDelegate{DelegatorAddress:p.Owner,ValidatorAddress:p.Validator,Amount:sdk.NewCoin(yesDenom,amount)});err!=nil{return err}
 }
 ctx.EventManager().EmitEvent(sdk.NewEvent("yokefellow_personal_restake",sdk.NewAttribute("owner",p.Owner),sdk.NewAttribute("validator",p.Validator),sdk.NewAttribute("bonded_yoke",bond.String()),sdk.NewAttribute("liquid_yoke",liquid.String())))
 return nil
}

// Called before staking EndBlock so normal validator set update logic sees
// changes. Never panic or halt consensus on a single failed settlement.
// Every operation has its own cache; unsuccessful operations are discarded.
func (app *EVMD) runRewardSettlement(ctx sdk.Context)error{
 if ctx.ChainID()!="yokefellow-1"{return nil}
 config,err:=app.foundingConfig(ctx)
 if err!=nil{return err}
 if config==nil{return nil}
 store:=ctx.KVStore(app.keys[minttypes.StoreKey])
 last:=time.Time{}
 if raw:=store.Get(foundingLastKey);raw!=nil{
  if err:=last.UnmarshalText(raw);err!=nil{return err}
 }else{
  state,err:=app.readYESIssuance(ctx)
  if err!=nil{return err}
  if state==nil{return fmt.Errorf("missing issuance state")}
  last=state.Start
 }
 if !ctx.BlockTime().Before(last.Add(foundingInterval)){
  for _,entry:=range config.Delegations{
   cache,write:=ctx.CacheContext()
   if err:=app.settleFoundingValidator(cache,config,entry);err==nil{write()}else{
    ctx.EventManager().EmitEvent(sdk.NewEvent("yokefellow_founding_settlement_skipped",sdk.NewAttribute("validator",entry.ValidatorAddress)))
   }
  }
  raw,err:=ctx.BlockTime().UTC().MarshalText()
  if err!=nil{return err}
  store.Set(foundingLastKey,raw)
 }
 // Bounded round-robin: at most one opt-in per block. No full-table scan.
 start:=restakePrefix
 if cursor:=store.Get(restakeCursor);cursor!=nil{start=append(append([]byte{},cursor...),0)}
 iter:=store.Iterator(start,restakeEnd)
 if !iter.Valid(){iter.Close();store.Delete(restakeCursor);return nil}
 key:=append([]byte{},iter.Key()...)
 raw:=append([]byte{},iter.Value()...)
 iter.Close()
 store.Set(restakeCursor,key)
 var p personalRestake
 if err:=json.Unmarshal(raw,&p);err!=nil{return err}
 if p.Percent<1||p.Percent>100{return fmt.Errorf("invalid stored restaking percent")}
 if ctx.BlockTime().Before(p.LastAttempt.Add(personalInterval)){return nil}
 cache,write:=ctx.CacheContext()
 if err:=app.settlePersonalRestake(cache,p);err==nil{write()}else{
  ctx.EventManager().EmitEvent(sdk.NewEvent("yokefellow_restake_skipped",sdk.NewAttribute("owner",p.Owner),sdk.NewAttribute("validator",p.Validator)))
 }
 p.LastAttempt=ctx.BlockTime()
 raw,err=json.Marshal(p)
 if err!=nil{return err}
 store.Set(key,raw)
 return nil
}

// Preserve the existing issuance post-handler and only accept an opt-in from
// a successfully authenticated standard SDK transaction.
func (app *EVMD) rewardSettlementPostHandler(ctx sdk.Context,tx sdk.Tx,simulate,success bool)(sdk.Context,error){
 if !success{return app.yesIssuancePostHandler(ctx,tx,simulate,success)}
 memo,ok:=tx.(sdk.TxWithMemo)
 if ok&&strings.HasPrefix(memo.GetMemo(),restakeMemoPrefix){return app.setPersonalRestake(ctx,tx)}
 return app.yesIssuancePostHandler(ctx,tx,simulate,success)
}
