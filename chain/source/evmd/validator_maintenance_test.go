package evmd

import (
 "encoding/hex"
 "fmt"
 "sort"
 "strconv"
 "testing"
 "time"

 sdkmath "cosmossdk.io/math"
 abci "github.com/cometbft/cometbft/abci/types"
 cmtproto "github.com/cometbft/cometbft/proto/tendermint/types"
 sdk "github.com/cosmos/cosmos-sdk/types"
 banktypes "github.com/cosmos/cosmos-sdk/x/bank/types"
 minttypes "github.com/cosmos/cosmos-sdk/x/mint/types"
 slashingtypes "github.com/cosmos/cosmos-sdk/x/slashing/types"
 stakingtypes "github.com/cosmos/cosmos-sdk/x/staking/types"
)

func TestYokefellowMaintenanceQuorumSnapshots(t *testing.T){
 observed:=maintenanceObservation{Height:100,Power:maintenancePower{},Signed:map[string]bool{}}
 for i:=0;i<18;i++{v:=strconv.Itoa(i);observed.Power[v]=750000;observed.Signed[v]=true}
 scheduled:=[]maintenancePower{observed.Power,observed.Power}
 excluded:=map[string]bool{}
 projected:=func()maintenancePower{p:=maintenancePower{};for k,v:=range observed.Power{if !excluded[k]{p[k]=v}};return p}
 for i:=0;i<5;i++{excluded[strconv.Itoa(i)]=true}
 if !maintenanceSetsSafe(observed,scheduled,projected(),excluded){t.Fatal("five equal-power exits should pass")}
 excluded["5"]=true
 if maintenanceSetsSafe(observed,scheduled,projected(),excluded){t.Fatal("six exits bypassed floor")}
 p:=projected();p["new"]=750000
 if maintenanceSetsSafe(observed,scheduled,p,excluded){t.Fatal("unobserved entrant counted toward floor")}
 delete(excluded,"5")
 high:=projected();high["7"]=100*750000
 if maintenanceSetsSafe(observed,scheduled,high,excluded){t.Fatal("unobserved increased power counted")}
 if maintenanceSetsSafe(observed,nil,projected(),excluded){t.Fatal("missing snapshot accepted")}
 // 13 witnessed signers plus an absent target. Do not subtract its
 // absent vote twice, but a sixth disappearance must still fail.
 excluded=map[string]bool{"0":true}
 for i:=0;i<5;i++{observed.Signed[strconv.Itoa(i)]=false}
 if !maintenanceSetsSafe(observed,scheduled,projected(),excluded){t.Fatal("already absent target double-subtracted")}
 excluded["5"]=true
 if maintenanceSetsSafe(observed,scheduled,projected(),excluded){t.Fatal("unsafe signed-power exit accepted")}
}

// Exercise the actual staking and slashing module wrappers in a discarded
// cache initialized from the reviewed 18-validator public testnet genesis.
// The synthetic votes test keeper boundaries, not actual network consensus.
func(app *EVMD) CheckValidatorMaintenanceFixture(t *testing.T,base sdk.Context){
 t.Helper()
 if base.ChainID()!="yokefellow-testnet-2"{t.Fatal("wrong maintenance fixture chain")}
 ctx,_:=base.CacheContext()
 h:=int64(100)
 start:=base.BlockTime()
 ctx=ctx.WithBlockHeight(h).WithBlockTime(start.Add(100*time.Second)).WithEventManager(sdk.NewEventManager())
 vals,err:=app.StakingKeeper.GetLastValidators(ctx);if err!=nil||len(vals)!=18{t.Fatalf("expected 18 validators: %v",err)}
 type actor struct{ key,operator,owner string }
 actors:=[]actor{};powers:=maintenancePower{}
 for _,v:=range vals{
  cons,err:=maintenanceCons(v);if err!=nil{t.Fatal(err)}
  raw,err:=app.independenceValidator(ctx,v.OperatorAddress);if err!=nil{t.Fatal(err)}
  owner,err:=app.AccountKeeper.AddressCodec().BytesToString(raw);if err!=nil{t.Fatal(err)}
  powers[cons]=750000;actors=append(actors,actor{cons,v.OperatorAddress,owner})
 }
 sort.Slice(actors,func(i,j int)bool{return actors[i].key<actors[j].key})
 command:=func(c sdk.Context,a actor,suffix string,want bool){
  t.Helper()
  b:=app.GetTxConfig().NewTxBuilder()
  if err:=b.SetMsgs(&banktypes.MsgSend{FromAddress:a.owner,ToAddress:a.owner,Amount:sdk.NewCoins(sdk.NewCoin(yesDenom,sdkmath.OneInt()))});err!=nil{t.Fatal(err)}
  b.SetMemo(validatorMaintenancePrefix+suffix)
  _,err:=app.maintenanceCommand(c,b.GetTx());if (err==nil)!=want{t.Fatalf("%s success=%t want=%t: %v",suffix,err==nil,want,err)}
 }
 command(ctx,actors[0],"report:0",false)
 ctx.KVStore(app.keys[minttypes.StoreKey]).Set(validatorMaintenanceActivationKey,[]byte{1})
 if !app.testnetOnboardingEnabled(ctx){t.Fatal("fixture marker not active")}
 s,err:=app.loadMaintenance(ctx);if err!=nil{t.Fatal(err)}
 s.Observation=maintenanceObservation{Height:h-1,Power:powers,Signed:map[string]bool{}}
 for k:=range powers{s.Observation.Signed[k]=true}
 for dh:=int64(-1);dh<=1;dh++{height:=h+dh;s.Scheduled[strconv.FormatInt(height,10)]=maintenanceSnapshot{Height:height,Power:powers,Counterfactual:powers}}
 if err:=app.saveMaintenance(ctx,s);err!=nil{t.Fatal(err)}
 addr,err:=maintenanceConsBytes(actors[0].key);if err!=nil{t.Fatal(err)}
 before,err:=app.SlashingKeeper.GetValidatorSigningInfo(ctx,addr);if err!=nil{t.Fatal(err)}
 for i:=0;i<6;i++{command(ctx,actors[i],"report:0",true)}
 command(ctx,actors[0],"report:0",false)
 stakingModule,ok:=app.ModuleManager.Modules[stakingtypes.ModuleName].(maintenanceStakingModule);if !ok{t.Fatal("staking module not wrapped")}
 slashingModule,ok:=app.ModuleManager.Modules[slashingtypes.ModuleName].(maintenanceSlashingModule);if !ok{t.Fatal("slashing module not wrapped")}
 updates,err:=stakingModule.EndBlock(ctx);if err!=nil{t.Fatal(err)}
 if len(updates)!=5{t.Fatalf("expected five removal updates, got %d",len(updates))}
 for _,u:=range updates{if u.Power!=0{t.Fatal("unexpected nonzero update")}}
 s,err=app.loadMaintenance(ctx);if err!=nil{t.Fatal(err)}
 if len(s.Records)!=5||s.Records[actors[0].key].Phase!=maintenanceRemovalPending{t.Fatal("expected five accepted reports")}
 if _,ok:=s.Records[actors[5].key];ok{t.Fatal("sixth report gained protection")}
 command(ctx,actors[0],"resume:1",false)
 current,err:=app.maintenanceProjected(ctx,map[string]bool{});if err!=nil||len(current)!=13{t.Fatalf("paused validator reinserted into power index: %v",err)}
 votes:=func(p maintenancePower,absent map[string]bool)[]abci.VoteInfo{
  out:=[]abci.VoteInfo{};keys:=[]string{};for k:=range p{keys=append(keys,k)};sort.Strings(keys)
  for _,k:=range keys{
   raw,err:=hex.DecodeString(k);if err!=nil{t.Fatal(err)}
   flag:=cmtproto.BlockIDFlagCommit;if absent[k]{flag=cmtproto.BlockIDFlagAbsent}
   out=append(out,abci.VoteInfo{Validator:abci.Validator{Address:raw,Power:p[k]},BlockIdFlag:flag})
  }
  return out
 }
 absent:=map[string]bool{};for i:=0;i<5;i++{absent[actors[i].key]=true}
 for height:=h+1;height<=h+2;height++{
  ctx=ctx.WithBlockHeight(height).WithBlockTime(start.Add(time.Duration(height)*time.Second)).WithVoteInfos(votes(powers,absent)).WithEventManager(sdk.NewEventManager())
  if err:=slashingModule.BeginBlock(ctx);err!=nil{t.Fatal(err)}
  if _,err:=stakingModule.EndBlock(ctx);err!=nil{t.Fatal(err)}
 }
 s,err=app.loadMaintenance(ctx);if err!=nil{t.Fatal(err)}
 rec:=s.Records[actors[0].key]
 if len(rec.ProtectedVotes)!=2||rec.Phase!=maintenanceRemovalPending{t.Fatalf("wrong transition protection: %+v",rec)}
 info,err:=app.SlashingKeeper.GetValidatorSigningInfo(ctx,addr);if err!=nil{t.Fatal(err)}
 if info.IndexOffset!=before.IndexOffset||info.MissedBlocksCounter!=before.MissedBlocksCounter||info.StartHeight!=before.StartHeight{t.Fatal("protected transition changed prior signing history")}
 ctx=ctx.WithBlockHeight(h+3).WithBlockTime(start.Add(time.Duration(h+3)*time.Second)).WithVoteInfos(votes(current,map[string]bool{})).WithEventManager(sdk.NewEventManager())
 if err:=slashingModule.BeginBlock(ctx);err!=nil{t.Fatal(err)}
 s,err=app.loadMaintenance(ctx);if err!=nil{t.Fatal(err)}
 rec=s.Records[actors[0].key]
 if rec.Phase!=maintenancePaused||rec.RemovalObservedHeight!=h+2||rec.MissedEligible!=1{t.Fatalf("removal or participation not observed: %+v",rec)}
 command(ctx,actors[0],"resume:0",false)
 command(ctx,actors[0],"resume:1",true)
 updates,err=stakingModule.EndBlock(ctx);if err!=nil{t.Fatal(err)}
 if len(updates)!=1||updates[0].Power!=750000{t.Fatalf("wrong return updates: %v",updates)}
 info,err=app.SlashingKeeper.GetValidatorSigningInfo(ctx,addr);if err!=nil{t.Fatal(err)}
 if info.IndexOffset!=before.IndexOffset||info.MissedBlocksCounter!=before.MissedBlocksCounter||info.StartHeight!=before.StartHeight+5{t.Fatalf("recovery reset signing window: %+v",info)}
 returned,err:=app.maintenanceProjected(ctx,map[string]bool{});if err!=nil||len(returned)!=14{t.Fatalf("recovery rank not restored: %v",err)}
 for height:=h+4;height<=h+6;height++{
  p:=current;if height==h+6{p=returned}
  ctx=ctx.WithBlockHeight(height).WithBlockTime(start.Add(time.Duration(height)*time.Second)).WithVoteInfos(votes(p,map[string]bool{})).WithEventManager(sdk.NewEventManager())
  if err:=slashingModule.BeginBlock(ctx);err!=nil{t.Fatal(err)}
  if _,err:=stakingModule.EndBlock(ctx);err!=nil{t.Fatal(err)}
 }
 s,err=app.loadMaintenance(ctx);if err!=nil{t.Fatal(err)}
 rec=s.Records[actors[0].key]
 if rec.Phase!=maintenanceActive||rec.RecoveryObservedHeight!=h+5{t.Fatal(fmt.Sprintf("return not observed: %+v",rec))}
}
