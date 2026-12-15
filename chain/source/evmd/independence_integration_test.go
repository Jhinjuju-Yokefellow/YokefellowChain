package evmd

import (
 "errors"
 "strconv"
 "strings"
 "testing"
 "time"

 "cosmossdk.io/collections"
 sdkmath "cosmossdk.io/math"
 sdk "github.com/cosmos/cosmos-sdk/types"
 banktypes "github.com/cosmos/cosmos-sdk/x/bank/types"
 v1 "github.com/cosmos/cosmos-sdk/x/gov/types/v1"
 stakingtypes "github.com/cosmos/cosmos-sdk/x/staking/types"
 "github.com/cosmos/evm/evmd/yespolicy"
)

// Actual keeper fixture, entirely inside a discarded cache. The post-handler
// calls here test authorization logic after ante; signed ante tests are separate.
func(app *EVMD) CheckIndependenceFixture(t *testing.T,ctx sdk.Context){
 t.Helper()
 cache,_:=ctx.CacheContext()
 cfg,err:=app.foundingConfig(cache);if err!=nil||cfg==nil{t.Fatalf("missing founding configuration: %v",err)}
 state,err:=app.readYESIssuance(cache);if err!=nil||state==nil{t.Fatalf("missing issuance: %v",err)}
 treasury,err:=app.yesTreasury(cache,state.Treasury);if err!=nil{t.Fatal(err)}
 fund,err:=app.foundingFund(cache,cfg.FundingAccount);if err!=nil{t.Fatal(err)}
 valName:=cfg.Delegations[0].ValidatorAddress
 val,err:=app.independenceValidator(cache,valName);if err!=nil{t.Fatal(err)}
 operator:=sdk.AccAddress(val)
 owner,err:=app.AccountKeeper.AddressCodec().BytesToString(operator);if err!=nil{t.Fatal(err)}
 atom:=sdkmath.NewInt(1_000_000_000_000_000_000)
 coins:=sdk.NewCoins(sdk.NewCoin(yesDenom,sdkmath.OneInt()))
 command:=func(c sdk.Context,from,memo string,want bool){
  t.Helper()
  b:=app.GetTxConfig().NewTxBuilder()
  if err:=b.SetMsgs(&banktypes.MsgSend{FromAddress:from,ToAddress:from,Amount:coins});err!=nil{t.Fatal(err)}
  b.SetMemo(independencePrefix+memo)
  _,err:=app.independenceCommand(c,b.GetTx())
  if (err==nil)!=want{t.Fatalf("command %s success=%t want=%t: %v",memo,err==nil,want,err)}
 }
 // Use the real due-issuance keeper logic on disposable fixture state to fund
 // the reserve. No extra minting is performed by independence commands.
 b:=app.GetTxConfig().NewTxBuilder()
 if err:=b.SetMsgs(&banktypes.MsgSend{FromAddress:state.Treasury,ToAddress:state.Treasury,Amount:coins});err!=nil{t.Fatal(err)}
 b.SetMemo(yesIssuanceMemo)
 if _,err:=app.yesIssuancePostHandler(cache,b.GetTx(),false,true);err!=nil{t.Fatal(err)}
 supply:=app.BankKeeper.GetSupply(cache,yesDenom).Amount
 seed:=atom.MulRaw(1_000_000)
 fundingID:=strings.Repeat("a",64)
 if err:=app.BankKeeper.SendCoins(cache,treasury,fund,coins);err==nil{t.Fatal("ordinary transfer to protected module accepted")}
 command(cache,owner,"fund:"+fundingID+":"+seed.String(),false)
 command(cache,state.Treasury,"fund:"+fundingID+":1",false)
 command(cache,state.Treasury,"fund:"+fundingID+":"+seed.String(),true)
 command(cache,state.Treasury,"fund:"+fundingID+":"+seed.String(),false)
 reserve,err:=app.independenceReserve(cache);if err!=nil||reserve.Available!=seed.String(){t.Fatalf("seed mismatch: %v",err)}
 if !app.BankKeeper.GetBalance(cache,fund,yesDenom).Amount.Equal(seed){t.Fatal("seed not escrowed")}
 // A voluntary exit is restricted to the operator's current generation.
 command(cache,owner,"exit:"+strings.Repeat("b",64),false)
 command(cache,owner,"exit:genesis",true)
 command(cache,owner,"exit:genesis",false)
 if err:=app.voluntaryFoundingBuyout(cache,owner,atom);err==nil{t.Fatal("buyout during exit accepted")}
 s,err:=app.independenceState(cache,valName);if err!=nil||s.Phase!="exit_requested"{t.Fatalf("exit not requested: %v",err)}
 if err:=app.settleIndependenceExit(cache,cfg,cfg.Delegations[0],s);err!=nil{t.Fatal(err)}
 if _,err:=app.StakingKeeper.GetDelegation(cache,fund,val);!errors.Is(err,stakingtypes.ErrNoDelegation){t.Fatal("protocol principal not unbonded")}
 own,err:=app.StakingKeeper.GetDelegation(cache,operator,val);if err!=nil{t.Fatal(err)}
 v,err:=app.StakingKeeper.GetValidator(cache,val);if err!=nil||!v.TokensFromShares(own.Shares).TruncateInt().Equal(atom){t.Fatalf("operator-owned stake changed: %v",err)}
 u,err:=app.StakingKeeper.GetUnbondingDelegation(cache,fund,val);if err!=nil||len(u.Entries)!=1{t.Fatalf("missing pending exit: %v",err)}
 principal:=atom.MulRaw(999999)
 if !u.Entries[0].Balance.Equal(principal){t.Fatal("unexpected principal")}
 before,err:=app.independenceReserve(cache);if err!=nil||before!=reserve{t.Fatal("pending unbonding became spendable")}
 // Mature only through native staking EndBlock, then record and reconcile.
 mature:=cache.WithBlockHeight(cache.BlockHeight()+1).WithBlockTime(u.Entries[0].CompletionTime.Add(time.Second)).WithEventManager(sdk.NewEventManager())
 if _,err:=app.StakingKeeper.EndBlocker(mature);err!=nil{t.Fatal(err)}
 if err:=app.recordFoundingReturns(mature,mature.EventManager().ABCIEvents());err!=nil{t.Fatal(err)}
 if err:=app.sweepFoundingReturns(mature,cfg);err!=nil{t.Fatal(err)}
 after,err:=app.independenceReserve(mature);if err!=nil||after.Available!=seed.Add(principal).String(){t.Fatalf("returned principal not available: %v",err)}
 if err:=app.runIndependenceLifecycle(mature,cfg);err!=nil{t.Fatal(err)}
 if _,ok:=independenceEntry(cfg,valName);ok{t.Fatal("matured allocation still blocks fresh review")}
 // Reapply after closure with the smaller support amount. Consent alone
 // cannot debit the reserve, and expired/revoked/replayed IDs cannot admit.
 id:=strings.Repeat("c",64)
 amount,err:=app.independenceAdmissionAmount(mature,val);if err!=nil||amount!="99999000000000000000000"{t.Fatalf("wrong admission amount: %s %v",amount,err)}
 expiry:=strconv.FormatInt(mature.BlockTime().Add(time.Hour).Unix(),10)
 command(mature,state.Treasury,"admit:"+id+":"+valName,false)
 command(mature,owner,"consent:"+id+":1:"+expiry,false)
 command(mature,owner,"consent:"+id+":"+amount+":"+expiry,true)
 command(mature,owner,"admit:"+id+":"+valName,false)
 command(mature,state.Treasury,"admit:"+id+":"+valName,true)
 command(mature,state.Treasury,"admit:"+id+":"+valName,false)
 d,err:=app.StakingKeeper.GetDelegation(mature,fund,val);if err!=nil{t.Fatal(err)}
 v,err=app.StakingKeeper.GetValidator(mature,val);if err!=nil||v.TokensFromShares(d.Shares).TruncateInt().String()!=amount{t.Fatalf("new delegation mismatch: %v",err)}
 n,_:=sdkmath.NewIntFromString(amount)
 after,err=app.independenceReserve(mature);if err!=nil||after.Available!=seed.Add(principal).Sub(n).String()||after.Deployed!=amount{t.Fatalf("recycled budget mismatch: %v",err)}
 if !app.BankKeeper.GetSupply(mature,yesDenom).Amount.Equal(supply){t.Fatal("independence changed total supply")}
 // New module delegation must not contribute to legislative chain tally.
 // When bonded, the operator has only its own 1 YES of eligible power.
 if v.IsBonded(){
  proposal:=v1.Proposal{Id:99}
  if err:=app.GovKeeper.Votes.Set(mature,collections.Join(proposal.Id,operator),v1.NewVote(proposal.Id,operator,v1.NewNonSplitVoteOption(v1.OptionYes),""));err!=nil{t.Fatal(err)}
  power,_,results,err:=foundingGovernanceTally(app.StakingKeeper)(mature,app.GovKeeper,proposal)
  expected:=sdkmath.LegacyNewDecFromInt(atom)
  if err!=nil||!power.Equal(expected)||!results[v1.OptionYes].Equal(expected){t.Fatalf("new admission governance exclusion failed: %v",err)}
 }else{t.Fatal("fixture validator should remain bonded")}
 t.Log("real keeper seed, voluntary recovery, matured revolving credit, reapplication, consent, treasury authorization, supply and governance checks")
}
