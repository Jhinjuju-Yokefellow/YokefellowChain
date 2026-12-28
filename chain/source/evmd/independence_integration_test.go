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
 minttypes "github.com/cosmos/cosmos-sdk/x/mint/types"
 v1 "github.com/cosmos/cosmos-sdk/x/gov/types/v1"
 stakingtypes "github.com/cosmos/cosmos-sdk/x/staking/types"
 codectypes "github.com/cosmos/cosmos-sdk/codec/types"
 govkeeper "github.com/cosmos/cosmos-sdk/x/gov/keeper"
 distrtypes "github.com/cosmos/cosmos-sdk/x/distribution/types"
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
 seed,ok:=sdkmath.NewIntFromString(yespolicy.InitialRevolvingFunding);if !ok{t.Fatal("invalid seed policy")}
 fundingID:=strings.Repeat("a",64)
 if err:=app.BankKeeper.SendCoins(cache,treasury,fund,coins);err==nil{t.Fatal("ordinary transfer to protected module accepted")}
 command(cache,owner,"fund:"+fundingID+":"+seed.String(),false)
 command(cache,state.Treasury,"fund:"+fundingID+":1",false)
 command(cache,state.Treasury,"fund:"+fundingID+":"+seed.String(),true)
 command(cache,state.Treasury,"fund:"+fundingID+":"+seed.String(),false)
 reserve,err:=app.independenceReserve(cache);if err!=nil||reserve.Available!=seed.String(){t.Fatalf("seed mismatch: %v",err)}
 if !app.BankKeeper.GetBalance(cache,fund,yesDenom).Amount.Equal(seed){t.Fatal("seed not escrowed")}
 view,err:=app.independenceSnapshot(cache)
 if err!=nil||view.Treasury.Available!=seed.String()||view.Treasury.LossOrRounding!="0"||view.Governance.Available!="0"{t.Fatalf("initial snapshot mismatch: %v",err)}
 // Exercise jailed and permanently disqualified exit paths with actual
 // allocated distribution rewards in independent, discarded caches.
 for _,permanent:=range []bool{false,true}{
  jailCache,_:=cache.CacheContext()
  jailCache=jailCache.WithBlockHeight(cache.BlockHeight()+2).WithBlockTime(cache.BlockTime().Add(time.Minute))
  jailCfg,err:=app.foundingConfig(jailCache);if err!=nil{t.Fatal(err)}
  jv,err:=app.StakingKeeper.GetValidator(jailCache,val);if err!=nil{t.Fatal(err)}
  gross:=atom.MulRaw(10)
  rewardCoins:=sdk.NewCoins(sdk.NewCoin(yesDenom,gross))
  if err:=app.BankKeeper.SendCoinsFromAccountToModule(jailCache,treasury,distrtypes.ModuleName,rewardCoins);err!=nil{t.Fatal(err)}
  if err:=app.DistrKeeper.AllocateTokensToValidator(jailCache,jv,sdk.NewDecCoinsFromCoins(rewardCoins...));err!=nil{t.Fatal(err)}
  cons,err:=jv.GetConsAddr();if err!=nil{t.Fatal(err)}
  if err:=app.StakingKeeper.Jail(jailCache,cons);err!=nil{t.Fatal(err)}
  net:=gross.MulRaw(9).QuoRaw(10).MulRaw(foundingBondYES-1).QuoRaw(foundingBondYES)
  expectedOwned:=atom.Add(net.QuoRaw(2))
  if permanent{
   if err:=app.SlashingKeeper.Tombstone(jailCache,cons);err!=nil{t.Fatal(err)}
   expectedOwned=atom
   // Select first registry entry for its bounded automatic exit attempt.
   height:=jailCache.BlockHeight()+int64(len(jailCfg.Delegations))
   height-=height%int64(len(jailCfg.Delegations))
   jailCache=jailCache.WithBlockHeight(height)
   if err:=app.runIndependenceLifecycle(jailCache,jailCfg);err!=nil{t.Fatal(err)}
  }else{
   command(jailCache,owner,"exit:genesis",true)
   js,err:=app.independenceState(jailCache,valName);if err!=nil{t.Fatal(err)}
   if err:=app.settleIndependenceExit(jailCache,jailCfg,jailCfg.Delegations[0],js);err!=nil{t.Fatal(err)}
  }
  js,err:=app.independenceState(jailCache,valName);if err!=nil||js.Phase!="recovering"{t.Fatalf("jailed/tombstone exit did not settle: %v",err)}
  jv,err=app.StakingKeeper.GetValidator(jailCache,val);if err!=nil{t.Fatal(err)}
  jo,err:=app.StakingKeeper.GetDelegation(jailCache,operator,val);if err!=nil||!jv.TokensFromShares(jo.Shares).TruncateInt().Equal(expectedOwned){t.Fatalf("wrong final reward replacement permanent=%t: %v",permanent,err)}
  jr,err:=app.independenceReserve(jailCache);if err!=nil||jr!=reserve{t.Fatal("exit spent revolving escrow or credited immature capital")}
 }
 // Actual state transitions around the notice threshold; seed the clock just
 // below fourteen days rather than fabricate two weeks of block production.
 noticeCache,_:=cache.CacheContext()
 nc,err:=app.foundingConfig(noticeCache);if err!=nil{t.Fatal(err)}
 nv,err:=app.StakingKeeper.GetValidator(noticeCache,val);if err!=nil{t.Fatal(err)}
 cons,err:=nv.GetConsAddr();if err!=nil{t.Fatal(err)}
 if err:=app.StakingKeeper.Jail(noticeCache,cons);err!=nil{t.Fatal(err)}
 ns,err:=app.independenceState(noticeCache,valName);if err!=nil{t.Fatal(err)}
 ns.Clock.ElapsedSeconds=int64(yespolicy.InactivityPeriod/time.Second)-1
 ns.LastTime=noticeCache.BlockTime().Unix();ns.LastHeight=noticeCache.BlockHeight();ns.WasInactive=true
 if err:=app.saveIndependenceState(noticeCache,valName,ns);err!=nil{t.Fatal(err)}
 noticeID:=strings.Repeat("9",64)
 noticeMemo:="notice:"+valName+":genesis:"+noticeID
 recoverMemo:="recover:"+valName+":genesis"
 command(noticeCache,state.Treasury,noticeMemo,false)
 // A long consensus-time gap cannot advance the clock.
 noticeCache=noticeCache.WithBlockHeight(noticeCache.BlockHeight()+1).WithBlockTime(noticeCache.BlockTime().Add(2*time.Minute))
 if err:=app.runIndependenceLifecycle(noticeCache,nc);err!=nil{t.Fatal(err)}
 command(noticeCache,state.Treasury,noticeMemo,false)
 noticeCache=noticeCache.WithBlockHeight(noticeCache.BlockHeight()+1).WithBlockTime(noticeCache.BlockTime().Add(time.Second))
 if err:=app.runIndependenceLifecycle(noticeCache,nc);err!=nil{t.Fatal(err)}
 command(noticeCache,state.Treasury,noticeMemo,true)
 command(noticeCache,state.Treasury,recoverMemo,false)
 ns,err=app.independenceState(noticeCache,valName);if err!=nil{t.Fatal(err)}
 ns.Clock.NoticeSeconds=int64(yespolicy.CurePeriod/time.Second)-1
 if err:=app.saveIndependenceState(noticeCache,valName,ns);err!=nil{t.Fatal(err)}
 noticeCache=noticeCache.WithBlockHeight(noticeCache.BlockHeight()+1).WithBlockTime(noticeCache.BlockTime().Add(time.Second))
 if err:=app.runIndependenceLifecycle(noticeCache,nc);err!=nil{t.Fatal(err)}
 cured,_:=noticeCache.CacheContext()
 if err:=app.StakingKeeper.Unjail(cured,cons);err!=nil{t.Fatal(err)}
 if err:=app.runIndependenceLifecycle(cured,nc);err!=nil{t.Fatal(err)}
 command(cured,state.Treasury,recoverMemo,false)
 ns,err=app.independenceState(cured,valName);if err!=nil||ns.Clock.NoticeID!=""{t.Fatal("verified recovery did not clear notice")}
 command(noticeCache,state.Treasury,recoverMemo,true)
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
 principal:=atom.MulRaw(foundingBondYES-1)
 if !u.Entries[0].Balance.Equal(principal){t.Fatal("unexpected principal")}
 view,err=app.independenceSnapshot(cache);if err!=nil||view.Treasury.PendingUnbonding!=principal.String()||view.Treasury.Available!=seed.String()||view.Treasury.LossOrRounding!="0"{t.Fatalf("pending snapshot mismatch: %v",err)}
 before,err:=app.independenceReserve(cache);if err!=nil||before!=reserve{t.Fatal("pending unbonding became spendable")}
 // Verify a separately slashed exit against the actual keeper's pending
 // balance, not the original nominal amount. Do not mutate the main fixture.
 slashed,_:=cache.CacheContext()
 cut:=principal.QuoRaw(10)
 if _,err:=app.StakingKeeper.SlashUnbondingDelegation(slashed,u,u.Entries[0].CreationHeight,sdkmath.LegacyNewDecWithPrec(1,1));err!=nil{t.Fatal(err)}
 sv,err:=app.independenceSnapshot(slashed);if err!=nil||sv.Treasury.PendingUnbonding!=principal.Sub(cut).String()||sv.Treasury.LossOrRounding!=cut.String(){t.Fatalf("slashed exit not reconciled: %v",err)}
 sm:=slashed.WithBlockHeight(slashed.BlockHeight()+1).WithBlockTime(u.Entries[0].CompletionTime.Add(time.Second)).WithEventManager(sdk.NewEventManager())
 if _,err:=app.StakingKeeper.EndBlocker(sm);err!=nil{t.Fatal(err)}
 if err:=app.recordFoundingReturns(sm,sm.EventManager().ABCIEvents());err!=nil{t.Fatal(err)}
 if err:=app.sweepFoundingReturns(sm,cfg);err!=nil{t.Fatal(err)}
 sr,err:=app.independenceReserve(sm);if err!=nil||sr.Available!=seed.Add(principal).Sub(cut).String(){t.Fatalf("nominal rather than actual principal credited: %v",err)}
 sv,err=app.independenceSnapshot(sm);if err!=nil||sv.Treasury.LossOrRounding!=cut.String(){t.Fatalf("matured exit loss not reconciled: %v",err)}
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
 amount,err:=app.independenceAdmissionAmount(mature,val);if err!=nil||amount!="74999000000000000000000"{t.Fatalf("wrong admission amount: %s %v",amount,err)}
 expiry:=strconv.FormatInt(mature.BlockTime().Add(time.Hour).Unix(),10)
 qualify:=func(c sdk.Context,id,digest string,days,signed int64)string{
  end:=c.BlockTime().Unix()
  return "qualify:"+id+":"+digest+":"+strconv.FormatInt(end-days*86400,10)+":"+strconv.FormatInt(end,10)+":1000:"+strconv.FormatInt(signed,10)
 }
 // Synthetic dates/signatures here exercise the native authorization only;
 // the separate actual-RPC collector tests verify evidence acquisition.
 // Expiry and revocation must not consume the funded reserve or create a
 // delegation. Keep each test isolated from the successful admission.
 for _,mode:=range []string{"expired","revoked"}{
  rejected,_:=mature.CacheContext()
  rid:=strings.Repeat("7",64);if mode=="revoked"{rid=strings.Repeat("8",64)}
  command(rejected,owner,"consent:"+rid+":"+amount+":"+expiry,true)
  if mode=="revoked"{
   command(rejected,state.Treasury,"revoke:"+rid,false)
   command(rejected,owner,"revoke:"+rid,true)
   command(rejected,owner,"revoke:"+rid,false)
  }else{rejected=rejected.WithBlockTime(mature.BlockTime().Add(time.Hour))}
  command(rejected,state.Treasury,"admit:"+rid+":"+valName,false)
  rr,err:=app.independenceReserve(rejected);if err!=nil||rr!=after{t.Fatalf("%s consent consumed reserve: %v",mode,err)}
  if _,err:=app.StakingKeeper.GetDelegation(rejected,fund,val);!errors.Is(err,stakingtypes.ErrNoDelegation){t.Fatal("rejected consent created a delegation")}
 }
 // Testnet-only onboarding uses the same verified consent and reserve
 // guards, but no timed qualification or manufactured performance record.
 // This marker is written only inside a discarded test cache here.
 onboarding,_:=mature.CacheContext()
 onboardID:=strings.Repeat("9",64)
 onboardDigest:=strings.Repeat("4",64)
 command(onboarding,owner,"consent:"+onboardID+":"+amount+":"+expiry,true)
 command(onboarding,state.Treasury,"onboard:"+onboardID+":"+onboardDigest,false)
 command(onboarding,state.Treasury,"admit:"+onboardID+":"+valName,false)
 onboarding.KVStore(app.keys[minttypes.StoreKey]).Set(validatorMaintenanceActivationKey,[]byte{1})
 if onboarding.ChainID()=="yokefellow-testnet-2"{
  if !app.testnetOnboardingEnabled(onboarding){t.Fatal("testnet onboarding activation absent")}
  command(onboarding,owner,"onboard:"+onboardID+":"+onboardDigest,false)
  command(onboarding,state.Treasury,"onboard:"+onboardID+":"+strings.Repeat("0",64),false)
  command(onboarding,state.Treasury,"admit:"+onboardID+":"+valName,false)
  command(onboarding,state.Treasury,"onboard:"+onboardID+":"+onboardDigest,true)
  command(onboarding,state.Treasury,"onboard:"+onboardID+":"+onboardDigest,false)
  command(onboarding,owner,"admit:"+onboardID+":"+valName,false)
  command(onboarding,state.Treasury,"admit:"+onboardID+":"+valName,true)
  command(onboarding,state.Treasury,"admit:"+onboardID+":"+valName,false)
  or,err:=app.independenceReserve(onboarding);if err!=nil||or.Deployed!=amount{t.Fatalf("testnet onboarding reserve mismatch: %v",err)}
  if !app.BankKeeper.GetSupply(onboarding,yesDenom).Amount.Equal(supply){t.Fatal("testnet onboarding changed supply")}
 }else{
  if app.testnetOnboardingEnabled(onboarding){t.Fatal("testnet marker enabled outside Testnet-2")}
  command(onboarding,state.Treasury,"onboard:"+onboardID+":"+onboardDigest,false)
  command(onboarding,state.Treasury,"admit:"+onboardID+":"+valName,false)
 }
 // Separately funded governance admission uses the real SDK legacy message
 // server with test-only governance authority; no actual voting is simulated.
 govCache,_:=mature.CacheContext()
 govID:=strings.Repeat("e",64)
 govFundID:=strings.Repeat("f",64)
 command(govCache,owner,"gov-consent:"+govID+":"+amount+":"+expiry,true)
 proposal:=&AdmitIndependentValidatorProposal{Title:"Admit independent operator",Description:"Disposable fixture",Validator:valName,ConsentId:govID,AmountYoke:amount}
 any,err:=codectypes.NewAnyWithValue(proposal);if err!=nil{t.Fatal(err)}
 exec:=&v1.MsgExecLegacyContent{Content:any,Authority:owner}
 server:=govkeeper.NewMsgServerImpl(&app.GovKeeper)
 if _,err:=server.ExecLegacyContent(govCache,exec);err==nil{t.Fatal("ordinary operator executed governance content")}
 exec.Authority=app.GovKeeper.GetGovernanceAccount(govCache).GetAddress().String()
 if _,err:=server.ExecLegacyContent(govCache,exec);err==nil{t.Fatal("unfunded governance admission succeeded")}
 command(govCache,owner,"gov-fund:"+govFundID+":"+amount,false)
 command(govCache,state.Treasury,"gov-fund:"+govFundID+":"+amount,true)
 command(govCache,state.Treasury,"admit:"+govID+":"+valName,false)
 if _,err:=server.ExecLegacyContent(govCache,exec);err==nil{t.Fatal("governance admission bypassed qualification")}
 // Exercise the same onboarding-only authorization via the separately
 // funded governance route without touching the original governance fixture.
 govOnboard,_:=govCache.CacheContext()
 govOnboard.KVStore(app.keys[minttypes.StoreKey]).Set(validatorMaintenanceActivationKey,[]byte{1})
 if govOnboard.ChainID()=="yokefellow-testnet-2"{
  if _,err:=server.ExecLegacyContent(govOnboard,exec);err==nil{t.Fatal("governance admission bypassed testnet onboarding")}
  command(govOnboard,state.Treasury,"onboard:"+govID+":"+strings.Repeat("5",64),true)
  if _,err:=server.ExecLegacyContent(govOnboard,exec);err!=nil{t.Fatal(err)}
  if _,err:=server.ExecLegacyContent(govOnboard,exec);err==nil{t.Fatal("testnet governance admission replayed")}
  if !app.BankKeeper.GetSupply(govOnboard,yesDenom).Amount.Equal(supply){t.Fatal("testnet governance admission changed supply")}
  cr,err:=app.independenceReserve(govOnboard);if err!=nil||cr!=after{t.Fatal("testnet governance admission spent treasury pool")}
 }else{
  command(govOnboard,state.Treasury,"onboard:"+govID+":"+strings.Repeat("5",64),false)
  if _,err:=server.ExecLegacyContent(govOnboard,exec);err==nil{t.Fatal("mainnet accepted testnet onboarding marker")}
 }
 command(govCache,state.Treasury,qualify(govCache,govID,strings.Repeat("2",64),30,950),true)
 if _,err:=server.ExecLegacyContent(govCache,exec);err!=nil{t.Fatal(err)}
 if _,err:=server.ExecLegacyContent(govCache,exec);err==nil{t.Fatal("replayed governance admission")}
 company,err:=app.independenceReserve(govCache);if err!=nil||company!=after{t.Fatal("governance spent company reserve")}
 gr,err:=app.independenceReserveFor(govCache,governancePool);if err!=nil||gr.Available!="0"||gr.Deployed!=amount||gr.Funded!=amount{t.Fatalf("governance reserve mismatch: %v",err)}
 gs,err:=app.independenceState(govCache,valName);if err!=nil||gs.Pool!=governancePool{t.Fatal("governance provenance missing")}
 if !app.BankKeeper.GetSupply(govCache,yesDenom).Amount.Equal(supply){t.Fatal("governance admission changed supply")}
 // Verify a later exit credits only the original governance reserve.
 command(govCache,owner,"exit:"+govID,true)
 gc,err:=app.foundingConfig(govCache);if err!=nil{t.Fatal(err)}
 gi,ok:=independenceEntry(gc,valName);if !ok{t.Fatal("governance allocation missing")}
 gs,err=app.independenceState(govCache,valName);if err!=nil{t.Fatal(err)}
 if err:=app.settleIndependenceExit(govCache,gc,gc.Delegations[gi],gs);err!=nil{t.Fatal(err)}
 gu,err:=app.StakingKeeper.GetUnbondingDelegation(govCache,fund,val);if err!=nil||len(gu.Entries)!=1{t.Fatal("governance return missing")}
 gm:=govCache.WithBlockHeight(govCache.BlockHeight()+1).WithBlockTime(gu.Entries[0].CompletionTime.Add(time.Second)).WithEventManager(sdk.NewEventManager())
 if _,err:=app.StakingKeeper.EndBlocker(gm);err!=nil{t.Fatal(err)}
 if err:=app.recordFoundingReturns(gm,gm.EventManager().ABCIEvents());err!=nil{t.Fatal(err)}
 if err:=app.sweepFoundingReturns(gm,gc);err!=nil{t.Fatal(err)}
 gr,err=app.independenceReserveFor(gm,governancePool);if err!=nil||gr.Recovered!=amount||gr.Available!=amount{t.Fatalf("governance return mismatch: %v",err)}
 company,err=app.independenceReserve(gm);if err!=nil||company!=after{t.Fatal("governance return credited to company")}
 command(mature,state.Treasury,"admit:"+id+":"+valName,false)
 command(mature,owner,"consent:"+id+":1:"+expiry,false)
 command(mature,owner,"consent:"+id+":"+amount+":"+expiry,true)
 command(mature,owner,"admit:"+id+":"+valName,false)
 command(mature,state.Treasury,"admit:"+id+":"+valName,false)
 digest:=strings.Repeat("3",64)
 command(mature,owner,qualify(mature,id,digest,30,950),false)
 command(mature,state.Treasury,qualify(mature,id,digest,29,950),false)
 command(mature,state.Treasury,qualify(mature,id,digest,30,949),false)
 command(mature,state.Treasury,qualify(mature,id,digest,30,950),true)
 command(mature,state.Treasury,qualify(mature,id,digest,30,950),false)
 command(mature,state.Treasury,"admit:"+id+":"+valName,true)
 command(mature,state.Treasury,"admit:"+id+":"+valName,false)
 d,err:=app.StakingKeeper.GetDelegation(mature,fund,val);if err!=nil{t.Fatal(err)}
 v,err=app.StakingKeeper.GetValidator(mature,val);if err!=nil||v.TokensFromShares(d.Shares).TruncateInt().String()!=amount{t.Fatalf("new delegation mismatch: %v",err)}
 n,_:=sdkmath.NewIntFromString(amount)
 after,err=app.independenceReserve(mature);if err!=nil||after.Available!=seed.Add(principal).Sub(n).String()||after.Deployed!=amount{t.Fatalf("recycled budget mismatch: %v",err)}
 if !app.BankKeeper.GetSupply(mature,yesDenom).Amount.Equal(supply){t.Fatal("independence changed total supply")}
 view,err=app.independenceSnapshot(mature);if err!=nil||view.Treasury.Available!=after.Available||view.Treasury.LossOrRounding!="0"{t.Fatalf("readmitted snapshot mismatch: %v",err)}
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
