package evmd

import (
 "bytes"
 "context"
 abci "github.com/cometbft/cometbft/abci/types"
 authtypes "github.com/cosmos/cosmos-sdk/x/auth/types"
 distrtypes "github.com/cosmos/cosmos-sdk/x/distribution/types"
 "encoding/json"
 "errors"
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
const buyoutMemoPrefix="yokefellow:buyout:v1:"
const foundingInterval=7*24*time.Hour
const personalInterval=24*time.Hour
var foundingReturnsKey=[]byte("yokefellow/founding-returns/v1")
var foundingGovReturnsKey=[]byte("yokefellow/founding-gov-returns/v1")
var foundingReturnHeightKey=[]byte("yokefellow/founding-return-height/v1")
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
 lifecycle,err:=app.independenceState(ctx,e.ValidatorAddress)
 if err!=nil{return err};if lifecycle.Phase!="active"{return nil}
 fund,err:=app.foundingFund(ctx,config.FundingAccount)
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
 if errors.Is(err,stakingtypes.ErrNoDelegation){return nil} // fully replaced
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
 released,err:=app.replaceFoundingPrincipal(ctx,config,e,owner,replacement)
 if err!=nil{return err}
 ctx.EventManager().EmitEvent(sdk.NewEvent("yokefellow_founding_buyout",
 sdk.NewAttribute("validator",e.ValidatorAddress),sdk.NewAttribute("net_yoke",net.String()),sdk.NewAttribute("compensation_yoke",p.Compensation.String()),sdk.NewAttribute("replacement_yoke",replacement.String()),sdk.NewAttribute("unbonding_yoke",released.String())))
 return nil
}

// Replacement is funded only by the operator, never by a third-party delegation.
// Caller must use a cache (or the transaction's atomic state).
func (app *EVMD) replaceFoundingPrincipal(ctx sdk.Context,config *foundingGenesisConfig,e foundingGenesisEntry,owner string,amount sdkmath.Int)(sdkmath.Int,error){
 fail:=func(err error)(sdkmath.Int,error){return sdkmath.ZeroInt(),err}
 fund,err:=app.foundingFund(ctx,config.FundingAccount)
 if err!=nil{return fail(err)}
 raw,err:=app.StakingKeeper.ValidatorAddressCodec().StringToBytes(e.ValidatorAddress)
 if err!=nil{return fail(err)}
 val:=sdk.ValAddress(raw)
 operator,err:=app.yesTreasury(ctx,owner)
 if err!=nil{return fail(err)}
 if !bytes.Equal(operator,raw)||!amount.IsPositive(){return fail(fmt.Errorf("buyout requires positive operator-owned capital"))}
 before,err:=app.StakingKeeper.GetValidator(ctx,val)
 if err!=nil{return fail(err)}
 if !before.IsBonded()||before.Jailed{return fail(fmt.Errorf("founding validator not active"))}
 delegation,err:=app.StakingKeeper.GetDelegation(ctx,fund,val)
 if err!=nil{return fail(err)}
 if amount.GT(before.TokensFromShares(delegation.Shares).TruncateInt()){return fail(fmt.Errorf("buyout exceeds remaining principal"))}
 supply:=app.BankKeeper.GetSupply(ctx,yesDenom).Amount
 if _,err:=stakingkeeper.NewMsgServerImpl(app.StakingKeeper).Delegate(ctx,&stakingtypes.MsgDelegate{DelegatorAddress:owner,ValidatorAddress:e.ValidatorAddress,Amount:sdk.NewCoin(yesDenom,amount)});err!=nil{return fail(err)}
 after,err:=app.StakingKeeper.GetValidator(ctx,val)
 if err!=nil{return fail(err)}
 if after.Tokens.LT(before.Tokens.Add(amount)){return fail(fmt.Errorf("replacement bond not credited"))}
 shares,err:=app.StakingKeeper.ValidateUnbondAmount(ctx,fund,val,amount)
 if err!=nil{return fail(err)}
 if !shares.IsPositive(){return fail(fmt.Errorf("replacement too small for share precision"))}
 _,released,err:=app.StakingKeeper.Undelegate(ctx,fund,val,shares)
 if err!=nil{return fail(err)}
 final,err:=app.StakingKeeper.GetValidator(ctx,val)
 if err!=nil{return fail(err)}
 if !released.IsPositive()||released.GT(amount)||final.Tokens.LT(before.Tokens)||!app.BankKeeper.GetSupply(ctx,yesDenom).Amount.Equal(supply){return fail(fmt.Errorf("unsafe principal replacement"))}
 return released,nil
}

// The authenticated operator may use their own liquid YES to accelerate
// replacement. Settle outstanding founding rewards first so the delegation
// change cannot bypass the 50/50 split via a distribution hook.
func (app *EVMD) voluntaryFoundingBuyout(ctx sdk.Context,owner string,amount sdkmath.Int)error{
 config,err:=app.foundingConfig(ctx)
 if err!=nil{return err}
 if config==nil{return fmt.Errorf("founding program unavailable")}
 operator,err:=app.yesTreasury(ctx,owner)
 if err!=nil{return err}
 val,err:=app.StakingKeeper.ValidatorAddressCodec().BytesToString(operator)
 if err!=nil{return err}
 for _,entry:=range config.Delegations{
  if entry.ValidatorAddress!=val{continue}
  lifecycle,err:=app.independenceState(ctx,val);if err!=nil{return err};if lifecycle.Phase!="active"{return fmt.Errorf("program allocation is exiting")}
  cache,write:=ctx.CacheContext()
  if err:=app.settleFoundingValidator(cache,config,entry);err!=nil{return err}
  released,err:=app.replaceFoundingPrincipal(cache,config,entry,owner,amount)
  if err!=nil{return err}
  cache.EventManager().EmitEvent(sdk.NewEvent("yokefellow_voluntary_buyout",sdk.NewAttribute("validator",val),sdk.NewAttribute("bonded_yoke",amount.String()),sdk.NewAttribute("unbonding_yoke",released.String())))
  write()
  return nil
 }
 return fmt.Errorf("only a supported founding operator may buy out their own delegation")
}

func (app *EVMD) setVoluntaryBuyout(ctx sdk.Context,tx sdk.Tx)(sdk.Context,error){
 if ctx.ChainID()!="yokefellow-1"{return ctx,fmt.Errorf("buyout unavailable")}
 memo,ok:=tx.(sdk.TxWithMemo)
 if !ok{return ctx,fmt.Errorf("missing buyout memo")}
 arg:=strings.TrimPrefix(memo.GetMemo(),buyoutMemoPrefix)
 amount,ok:=sdkmath.NewIntFromString(arg)
 if !ok||!amount.IsPositive()||amount.String()!=arg{return ctx,fmt.Errorf("buyout amount must be positive canonical atomic YES")}
 msgs:=tx.GetMsgs()
 if len(msgs)!=1{return ctx,fmt.Errorf("buyout requires one signed self-transfer")}
 msg,ok:=msgs[0].(*banktypes.MsgSend)
 if !ok||msg.FromAddress!=msg.ToAddress||len(msg.Amount)!=1||msg.Amount[0].Denom!=yesDenom||!msg.Amount[0].Amount.Equal(sdkmath.OneInt()){return ctx,fmt.Errorf("invalid buyout authorization")}
 return ctx,app.voluntaryFoundingBuyout(ctx,msg.FromAddress,amount)
}

// Ordinary transfers to the program account are not a funding operation.
// Distribution must still be able to pay rewards, and staking's native
// undelegation path releases principal directly from its not-bonded pool.
func restrictFoundingDeposits(ctx context.Context,from,to sdk.AccAddress,coins sdk.Coins)(sdk.AccAddress,error){
 if to.Equals(authtypes.NewModuleAddress(foundingModuleName)) &&
  !from.Equals(authtypes.NewModuleAddress(distrtypes.ModuleName)) &&
  !from.Equals(authtypes.NewModuleAddress(stakingtypes.NotBondedPoolName)) &&
  !allowedIndependenceDeposit(ctx,from,coins){
  return nil,fmt.Errorf("founding module does not accept ordinary deposits")
 }
 return to,nil
}

func (app *EVMD) foundingReturns(ctx sdk.Context)(sdkmath.Int,error){return app.foundingReturnsFor(ctx,foundingReturnsKey)}
func (app *EVMD) foundingReturnsFor(ctx sdk.Context,key []byte)(sdkmath.Int,error){
 raw:=ctx.KVStore(app.keys[minttypes.StoreKey]).Get(key)
 if raw==nil{return sdkmath.ZeroInt(),nil}
 amount,ok:=sdkmath.NewIntFromString(string(raw))
 if !ok||amount.IsNegative(){return sdkmath.ZeroInt(),fmt.Errorf("invalid founding return ledger")}
 return amount,nil
}

// Consume only the staking module's successful EndBlock completion events.
// Transaction events and arbitrary bank balances are not return evidence.
// SDK emits the actual post-slash released amount, not the original bond.
func (app *EVMD) recordFoundingReturns(ctx sdk.Context,events []abci.Event)error{
 config,err:=app.foundingConfig(ctx)
 if err!=nil||config==nil{return err}
 returned:=sdkmath.ZeroInt();govReturned:=sdkmath.ZeroInt()
 for _,event:=range events{
  if event.Type!=stakingtypes.EventTypeCompleteUnbonding{continue}
  var delegator,validator,amount string
  for _,a:=range event.Attributes{
   switch a.Key{
   case stakingtypes.AttributeKeyDelegator:delegator=a.Value
   case stakingtypes.AttributeKeyValidator:validator=a.Value
   case sdk.AttributeKeyAmount:amount=a.Value
   }
  }
  if delegator!=config.FundingAccount{continue}
  found:=false
  for _,entry:=range config.Delegations{if entry.ValidatorAddress==validator{found=true;break}}
  if !found{return fmt.Errorf("unrecognized founding unbonding validator")}
  if amount==""{continue}
  coins,err:=sdk.ParseCoinsNormalized(amount)
  if err!=nil{return err}
  lifecycle,err:=app.independenceState(ctx,validator);if err!=nil{return err}
  if lifecycle.Pool==governancePool{govReturned=govReturned.Add(coins.AmountOf(yesDenom))}else{returned=returned.Add(coins.AmountOf(yesDenom))}
 }
 if !returned.IsPositive()&&!govReturned.IsPositive(){return nil}
 govPrior,err:=app.foundingReturnsFor(ctx,foundingGovReturnsKey);if err!=nil{return err}
 govTotal:=govPrior.Add(govReturned)
 prior,err:=app.foundingReturns(ctx)
 if err!=nil{return err}
 fund,err:=app.foundingFund(ctx,config.FundingAccount)
 if err!=nil{return err}
 total:=prior.Add(returned)
 available,err:=app.independenceAvailable(ctx);if err!=nil{return err}
 if app.BankKeeper.GetBalance(ctx,fund,yesDenom).Amount.LT(total.Add(govTotal).Add(available)){return fmt.Errorf("founding return ledger exceeds unreserved liquid principal")}
 store:=ctx.KVStore(app.keys[minttypes.StoreKey]);if raw:=store.Get(foundingReturnHeightKey);raw!=nil{height,err:=strconv.ParseInt(string(raw),10,64);if err!=nil||height>=ctx.BlockHeight(){return fmt.Errorf("duplicate or nonmonotonic return evidence")}}
 store.Set(foundingReturnsKey,[]byte(total.String()));store.Set(foundingGovReturnsKey,[]byte(govTotal.String()));store.Set(foundingReturnHeightKey,[]byte(strconv.FormatInt(ctx.BlockHeight(),10)))
 return nil
}

// Credit only recorded matured principal to the treasury-owned revolving
// reserve. Unrelated balances are never treated as a recovered bond. Keep
// the return ledger until the reserve credit succeeds.
func (app *EVMD) sweepFoundingReturns(ctx sdk.Context,config *foundingGenesisConfig)error{
 for _,entry:=range []struct{pool string;key []byte}{{treasuryPool,foundingReturnsKey},{governancePool,foundingGovReturnsKey}}{
  amount,err:=app.foundingReturnsFor(ctx,entry.key);if err!=nil{return err}
  if amount.IsPositive(){if err:=app.creditIndependenceReturn(ctx,config,amount,entry.pool);err!=nil{return err}}
  ctx.KVStore(app.keys[minttypes.StoreKey]).Delete(entry.key)
 }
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
 // Matured unbondings arrive after staking EndBlock; return on the next block.
 cache,write:=ctx.CacheContext()
 if err:=app.sweepFoundingReturns(cache,config);err==nil{write()}else{ctx.EventManager().EmitEvent(sdk.NewEvent("yokefellow_founding_return_skipped"))}
 lifecycleCache,lifecycleWrite:=ctx.CacheContext()
 if err:=app.runIndependenceLifecycle(lifecycleCache,config);err!=nil{return err};lifecycleWrite()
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
 cache,write=ctx.CacheContext()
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
 if ok&&strings.HasPrefix(memo.GetMemo(),buyoutMemoPrefix){return app.setVoluntaryBuyout(ctx,tx)}
 if ok&&strings.HasPrefix(memo.GetMemo(),validatorMaintenancePrefix){return app.maintenanceCommand(ctx,tx)}
 if ok&&strings.HasPrefix(memo.GetMemo(),independencePrefix){return app.independenceCommand(ctx,tx)}
 if ok&&strings.HasPrefix(memo.GetMemo(),infrastructurePayoutPrefix){return app.infrastructurePayout(ctx,tx)}
 return app.yesIssuancePostHandler(ctx,tx,simulate,success)
}
