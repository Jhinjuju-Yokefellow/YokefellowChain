package evmd

// Testnet-2 candidate maintenance protocol. Existing staking, distribution,
// evidence, delegation, and ordinary fault handling remain authoritative.
// This is inactive unless the named, testnet-only upgrade commits its marker.
import (
 "bytes"
 "context"
 "encoding/hex"
 "encoding/json"
 "errors"
 "fmt"
 "math/big"
 "net/http"
 "sort"
 "strconv"
 "strings"

 sdkmath "cosmossdk.io/math"

 abci "github.com/cometbft/cometbft/abci/types"
 cmtproto "github.com/cometbft/cometbft/proto/tendermint/types"
 sdk "github.com/cosmos/cosmos-sdk/types"
 "github.com/cosmos/cosmos-sdk/types/module"
 upgradetypes "github.com/cosmos/cosmos-sdk/x/upgrade/types"
 banktypes "github.com/cosmos/cosmos-sdk/x/bank/types"
 minttypes "github.com/cosmos/cosmos-sdk/x/mint/types"
 "github.com/cosmos/cosmos-sdk/x/slashing"
 slashingkeeper "github.com/cosmos/cosmos-sdk/x/slashing/keeper"
 "github.com/cosmos/cosmos-sdk/x/staking"
 stakingtypes "github.com/cosmos/cosmos-sdk/x/staking/types"
)

const validatorMaintenanceUpgrade = "yokefellow-validator-maintenance-v1"
const validatorMaintenancePrefix = "yokefellow:maintenance:v1:"
const maintenanceMinActive = 13
const maintenanceRecordLimit = 1024
const maintenancePendingLimit = 100
var maintenanceStateKey = []byte("yokefellow/validator-maintenance/state/v1")

const (
 maintenanceActive = "active"
 maintenanceRemovalPending = "removal_pending"
 maintenancePaused = "maintenance"
 maintenanceRecoveryPending = "recovery_pending"
 maintenanceStandby = "eligible_standby"
)

type maintenancePower map[string]int64
type maintenanceObservation struct {
 Height int64 `json:"height"`
 Power maintenancePower `json:"power"`
 Signed map[string]bool `json:"signed"`
}
type maintenanceSnapshot struct {
 Height int64 `json:"height"`
 Power maintenancePower `json:"power"`
 Counterfactual maintenancePower `json:"counterfactual"`
}
type maintenanceRequest struct {
 Operator string `json:"operator"`
 Cons string `json:"consensus_address_hex"`
 Generation uint64 `json:"generation"`
}
type maintenanceVote struct {
 Height int64 `json:"height"`
 Flag int32 `json:"block_id_flag"`
}
type maintenanceRecord struct {
 Operator string `json:"operator"`
 Cons string `json:"consensus_address_hex"`
 Generation uint64 `json:"generation"`
 Phase string `json:"phase"`
 ReportHeight int64 `json:"report_height"`
 ExpectedRemovalHeight int64 `json:"expected_removal_height"`
 RemovalObservedHeight int64 `json:"removal_observed_height"`
 ResumeHeight int64 `json:"resume_height"`
 RebondHeight int64 `json:"rebond_height"`
 RecoveryObservedHeight int64 `json:"recovery_observed_height"`
 StartHeight int64 `json:"prior_start_height"`
 IndexOffset int64 `json:"prior_index_offset"`
 Missed int64 `json:"prior_missed_blocks"`
 JailedUntil string `json:"prior_jailed_until"`
 ProtectedVotes []maintenanceVote `json:"protected_votes"`
 MissedEligible uint64 `json:"maintenance_missed_eligible_lifetime"`
 UnresolvedEligible uint64 `json:"maintenance_unresolved_eligible_lifetime"`
}
type maintenanceState struct {
 Records map[string]maintenanceRecord `json:"records"`
 Queue []maintenanceRequest `json:"queue"`
 Observation maintenanceObservation `json:"observation"`
 Scheduled map[string]maintenanceSnapshot `json:"scheduled"`
}


// Register the named handler without changing any existing module store or
// enabling maintenance on a fresh genesis or a non-Testnet-2 chain.
func(app *EVMD) RegisterValidatorMaintenanceUpgrade(){
 app.UpgradeKeeper.SetUpgradeHandler(validatorMaintenanceUpgrade,func(c context.Context,plan upgradetypes.Plan,fromVM module.VersionMap)(module.VersionMap,error){
  ctx:=sdk.UnwrapSDKContext(c)
  if ctx.ChainID()!="yokefellow-testnet-2"||plan.Name!=validatorMaintenanceUpgrade||plan.Height!=ctx.HeaderInfo().Height{return nil,fmt.Errorf("maintenance activation restricted to the approved Testnet-2 plan")}
  store:=ctx.KVStore(app.keys[minttypes.StoreKey])
  if store.Has(validatorMaintenanceActivationKey)||store.Has(maintenanceStateKey){return nil,fmt.Errorf("maintenance already activated or stale state exists")}
  toVM,err:=app.ModuleManager.RunMigrations(c,app.Configurator(),fromVM);if err!=nil{return nil,err}
  store.Set(validatorMaintenanceActivationKey,[]byte{1})
  maintenanceEvent(ctx,"yokefellow_maintenance_upgrade_activated","",0,"testnet-only maintenance and onboarding")
  return toVM,nil
 })
}

func(app *EVMD) loadMaintenance(ctx sdk.Context)(maintenanceState,error){
 s:=maintenanceState{Records:map[string]maintenanceRecord{},Scheduled:map[string]maintenanceSnapshot{}}
 raw:=ctx.KVStore(app.keys[minttypes.StoreKey]).Get(maintenanceStateKey)
 if raw==nil{return s,nil}
 if err:=json.Unmarshal(raw,&s);err!=nil{return s,err}
 if s.Records==nil||s.Scheduled==nil||len(s.Records)>maintenanceRecordLimit||len(s.Queue)>maintenancePendingLimit||len(s.Scheduled)>8{return s,fmt.Errorf("invalid maintenance state")}
 return s,nil
}
func(app *EVMD) saveMaintenance(ctx sdk.Context,s maintenanceState)error{
 raw,err:=json.Marshal(s);if err!=nil{return err}
 ctx.KVStore(app.keys[minttypes.StoreKey]).Set(maintenanceStateKey,raw)
 return nil
}
func maintenanceSortedRecords(records map[string]maintenanceRecord)[]string{
 keys:=make([]string,0,len(records));for k:=range records{keys=append(keys,k)};sort.Strings(keys);return keys
}
func maintenanceExclusions(s maintenanceState)map[string]bool{
 out:=map[string]bool{}
 for k,r:=range s.Records{if r.Phase==maintenanceRemovalPending||r.Phase==maintenancePaused{out[k]=true}}
 return out
}
func maintenanceEvent(ctx sdk.Context,event,operator string,generation uint64,detail string){
 ctx.EventManager().EmitEvent(sdk.NewEvent(event,sdk.NewAttribute("operator",operator),sdk.NewAttribute("generation",strconv.FormatUint(generation,10)),sdk.NewAttribute("height",strconv.FormatInt(ctx.BlockHeight(),10)),sdk.NewAttribute("detail",detail)))
}
func maintenanceCons(v stakingtypes.Validator)(string,error){
 c,err:=v.GetConsAddr();if err!=nil{return "",err}
 return hex.EncodeToString(c),nil
}
func maintenanceConsBytes(id string)(sdk.ConsAddress,error){
 raw,err:=hex.DecodeString(id);if err!=nil||len(raw)!=20{return nil,fmt.Errorf("invalid maintenance consensus address")}
 return sdk.ConsAddress(raw),nil
}
func(app *EVMD) maintenanceEligible(ctx sdk.Context,operator string)(stakingtypes.Validator,bool,error){
 raw,err:=app.independenceValidator(ctx,operator);if err!=nil{return stakingtypes.Validator{},false,nil}
 v,err:=app.StakingKeeper.GetValidator(ctx,raw)
 if errors.Is(err,stakingtypes.ErrNoValidatorFound){return v,false,nil};if err!=nil{return v,false,err}
 tombstone,err:=app.independenceTombstoned(ctx,v);if err!=nil{return v,false,err}
 if v.Jailed||tombstone||v.PotentialConsensusPower(app.StakingKeeper.PowerReduction(ctx))<=0{return v,false,nil}
 d,err:=app.StakingKeeper.GetDelegation(ctx,sdk.AccAddress(raw),raw)
 if errors.Is(err,stakingtypes.ErrNoDelegation){return v,false,nil};if err!=nil{return v,false,err}
 if v.TokensFromShares(d.Shares).TruncateInt().LT(v.MinSelfDelegation){return v,false,nil}
 return v,true,nil
}

// Check observed, scheduled, and projected transition sets independently.
// An increase in scheduled stake cannot create unobserved signed power.
// The floor uses witnessed members only, not unobserved new entrants.
func maintenanceSetsSafe(obs maintenanceObservation,scheduled []maintenancePower,projected maintenancePower,excluded map[string]bool)bool{
 if obs.Height<1||len(obs.Power)==0||len(scheduled)<2||len(projected)==0{return false}
 for k:=range obs.Signed{if _,ok:=obs.Power[k];!ok{return false}}
 for k:=range projected{if excluded[k]{return false}}
 sets:=[]maintenancePower{obs.Power};sets=append(sets,scheduled...);sets=append(sets,projected)
 for _,powers:=range sets{
  if len(powers)==0{return false}
  total:=new(big.Int);credited:=new(big.Int);count:=0
  for k,p:=range powers{
   if p<=0{return false};total.Add(total,big.NewInt(p))
   if excluded[k]{continue}
   seen,ok:=obs.Power[k];if !ok||seen<=0{continue};count++
   if !obs.Signed[k]{continue};if seen<p{p=seen};credited.Add(credited,big.NewInt(p))
  }
  if count<maintenanceMinActive||new(big.Int).Mul(credited,big.NewInt(3)).Cmp(new(big.Int).Mul(total,big.NewInt(2)))<=0{return false}
 }
 return true
}
func maintenanceSamePowers(a,b maintenancePower)bool{
 if len(a)!=len(b){return false};for k,p:=range a{if p<=0||b[k]!=p{return false}};return true
}

func(app *EVMD) maintenanceProjected(ctx sdk.Context,excluded map[string]bool)(maintenancePower,error){
 params,err:=app.StakingKeeper.GetParams(ctx);if err!=nil{return nil,err}
 it,err:=app.StakingKeeper.ValidatorsPowerStoreIterator(ctx);if err!=nil{return nil,err};defer it.Close()
 out:=maintenancePower{}
 for ;it.Valid()&&len(out)<int(params.MaxValidators);it.Next(){
  v,err:=app.StakingKeeper.GetValidator(ctx,sdk.ValAddress(it.Value()));if err!=nil{return nil,err}
  if v.Jailed{return nil,fmt.Errorf("jailed validator present in power index")}
  p:=v.PotentialConsensusPower(app.StakingKeeper.PowerReduction(ctx));if p<=0{break}
  k,err:=maintenanceCons(v);if err!=nil{return nil,err};if excluded[k]{continue}
  if _,exists:=out[k];exists{return nil,fmt.Errorf("duplicate validator in projected set")}
  out[k]=p
 }
 return out,nil
}
// The standard bonded-to-unbonding transition can reinsert a non-jailed
// validator in the power index. Also remove exclusions after staking's native
// transitions; do not keep a stale entry in committed state.
func(app *EVMD) maintenanceDeleteExcludedIndex(ctx sdk.Context,s maintenanceState)error{
 excluded:=maintenanceExclusions(s)
 for _,k:=range maintenanceSortedRecords(s.Records){
  if !excluded[k]{continue}
  raw,err:=app.independenceValidator(ctx,s.Records[k].Operator);if err!=nil{return err}
  v,err:=app.StakingKeeper.GetValidator(ctx,raw)
  if errors.Is(err,stakingtypes.ErrNoValidatorFound){continue};if err!=nil{return err}
  if err:=app.StakingKeeper.DeleteValidatorByPowerIndex(ctx,v);err!=nil{return err}
 }
 return nil
}

func(app *EVMD) maintenanceNextSnapshot(ctx sdk.Context,s maintenanceState)(maintenanceSnapshot,error){
 out:=maintenanceSnapshot{Height:ctx.BlockHeight()+2,Power:maintenancePower{},Counterfactual:maintenancePower{}}
 params,err:=app.StakingKeeper.GetParams(ctx);if err!=nil{return out,err}
 vals,err:=app.StakingKeeper.GetLastValidators(ctx);if err!=nil{return out,err}
 type rank struct{ key []byte; cons string; power int64 }
 candidates:=[]rank{}
 reduction:=app.StakingKeeper.PowerReduction(ctx)
 add:=func(v stakingtypes.Validator,p int64)error{
  if p<=0||v.Jailed{return nil}
  k,err:=maintenanceCons(v);if err!=nil{return err}
  candidates=append(candidates,rank{stakingtypes.GetValidatorsByPowerIndexKey(v,reduction,app.StakingKeeper.ValidatorAddressCodec()),k,p});return nil
 }
 for _,v:=range vals{
  addr,err:=app.independenceValidator(ctx,v.OperatorAddress);if err!=nil{return out,err}
  p,err:=app.StakingKeeper.GetLastValidatorPower(ctx,addr);if err!=nil{return out,err}
  k,err:=maintenanceCons(v);if err!=nil{return out,err};if p<=0{return out,fmt.Errorf("invalid last validator power")}
  out.Power[k]=p
  if err:=add(v,p);err!=nil{return out,err}
 }
 excluded:=maintenanceExclusions(s)
 for _,k:=range maintenanceSortedRecords(s.Records){
  if !excluded[k]{continue}
  v,ok,err:=app.maintenanceEligible(ctx,s.Records[k].Operator);if err!=nil{return out,err};if !ok{continue}
  if _,active:=out.Power[k];active{return out,fmt.Errorf("maintenance exclusion unexpectedly bonded")}
  if err:=add(v,v.PotentialConsensusPower(reduction));err!=nil{return out,err}
 }
 sort.Slice(candidates,func(i,j int)bool{return bytes.Compare(candidates[i].key,candidates[j].key)>0})
 for _,r:=range candidates{if len(out.Counterfactual)>=int(params.MaxValidators){break};out.Counterfactual[r.cons]=r.power}
 return out,nil
}

func(app *EVMD) maintenanceCommand(ctx sdk.Context,tx sdk.Tx)(sdk.Context,error){
 if !app.testnetOnboardingEnabled(ctx){return ctx,fmt.Errorf("validator maintenance not activated")}
 memo,ok:=tx.(sdk.TxWithMemo);if !ok{return ctx,fmt.Errorf("maintenance memo required")}
 args:=strings.Split(strings.TrimPrefix(memo.GetMemo(),validatorMaintenancePrefix),":")
 if len(args)!=2{return ctx,fmt.Errorf("expected maintenance report:GENERATION or resume:GENERATION")}
 generation,err:=strconv.ParseUint(args[1],10,64);if err!=nil||strconv.FormatUint(generation,10)!=args[1]{return ctx,fmt.Errorf("invalid maintenance generation")}
 msgs:=tx.GetMsgs();if len(msgs)!=1{return ctx,fmt.Errorf("maintenance requires one native self-transfer")}
 m,ok:=msgs[0].(*banktypes.MsgSend)
 if !ok||m.FromAddress!=m.ToAddress||len(m.Amount)!=1||m.Amount[0].Denom!=yesDenom||!m.Amount[0].Amount.Equal(sdkmath.OneInt()){return ctx,fmt.Errorf("maintenance requires one atomic native self-transfer")}
 owner,err:=app.AccountKeeper.AddressCodec().StringToBytes(m.FromAddress);if err!=nil{return ctx,err}
 operator,err:=app.StakingKeeper.ValidatorAddressCodec().BytesToString(owner);if err!=nil{return ctx,err}
 cache,write:=ctx.CacheContext();s,err:=app.loadMaintenance(cache);if err!=nil{return ctx,err}
 v,eligible,err:=app.maintenanceEligible(cache,operator);if err!=nil{return ctx,err};if !eligible{return ctx,fmt.Errorf("operator is faulted, unknown or insufficiently self-bonded")}
 cons,err:=maintenanceCons(v);if err!=nil{return ctx,err}
 r,found:=s.Records[cons];if !found{r=maintenanceRecord{Operator:operator,Cons:cons,Phase:maintenanceActive}}
 if r.Operator!=operator||r.Generation!=generation{return ctx,fmt.Errorf("stale or mismatched maintenance generation")}
 switch args[0]{
 case "report":
  if r.Phase!=maintenanceActive||generation==^uint64(0){return ctx,fmt.Errorf("validator not eligible to report")}
  for _,q:=range s.Queue{if q.Cons==cons{return ctx,fmt.Errorf("maintenance report already queued")}}
  if len(s.Queue)>=maintenancePendingLimit||(!found&&len(s.Records)>=maintenanceRecordLimit){return ctx,fmt.Errorf("maintenance queue or registry full")}
  if _,active:=s.Observation.Power[cons];!active{return ctx,fmt.Errorf("validator not observed in latest consensus set")}
  s.Queue=append(s.Queue,maintenanceRequest{Operator:operator,Cons:cons,Generation:generation})
  maintenanceEvent(cache,"yokefellow_maintenance_queued",operator,generation,"pending end-block safety evaluation")
 case "resume":
  if !found||r.Phase!=maintenancePaused||r.RemovalObservedHeight<=0{return ctx,fmt.Errorf("maintenance removal not yet observed")}
  if err:=app.StakingKeeper.SetValidatorByPowerIndex(cache,v);err!=nil{return ctx,err}
  r.Phase=maintenanceRecoveryPending;r.ResumeHeight=cache.BlockHeight();r.RebondHeight=0;r.RecoveryObservedHeight=0;s.Records[cons]=r
  maintenanceEvent(cache,"yokefellow_maintenance_resume_requested",operator,generation,"ordinary stake-ranked eligibility restored")
 default:return ctx,fmt.Errorf("unknown maintenance command")
 }
 if err:=app.saveMaintenance(cache,s);err!=nil{return ctx,err};write();return ctx,nil
}

// This wrapper is the native staking authority boundary after all txs and
// preceding governance EndBlock. Reject unsafe queued requests without
// granting protection. Exclude every paused validator immediately before
// the unmodified staking keeper computes the validator updates.
type maintenanceStakingModule struct{ staking.AppModule; app *EVMD }
func(m maintenanceStakingModule) EndBlock(c context.Context)([]abci.ValidatorUpdate,error){
 ctx:=sdk.UnwrapSDKContext(c);app:=m.app
 if !app.testnetOnboardingEnabled(ctx){return m.AppModule.EndBlock(c)}
 s,err:=app.loadMaintenance(ctx);if err!=nil{return nil,err}
 excluded:=maintenanceExclusions(s)
 h:=ctx.BlockHeight()
 a,haveA:=s.Scheduled[strconv.FormatInt(h,10)];b,haveB:=s.Scheduled[strconv.FormatInt(h+1,10)]
 prior,havePrior:=s.Scheduled[strconv.FormatInt(h-1,10)]
 for _,q:=range s.Queue{
  reject:=func(detail string){maintenanceEvent(ctx,"yokefellow_maintenance_rejected",q.Operator,q.Generation,detail)}
  old,found:=s.Records[q.Cons];if !found{old=maintenanceRecord{Operator:q.Operator,Cons:q.Cons,Phase:maintenanceActive}}
  if old.Generation!=q.Generation||old.Phase!=maintenanceActive||old.Operator!=q.Operator||(!found&&len(s.Records)>=maintenanceRecordLimit){reject("stale request or registry full");continue}
  if !haveA||!haveB||!havePrior||a.Height!=h||b.Height!=h+1||prior.Height!=h-1||s.Observation.Height!=h-1||!maintenanceSamePowers(prior.Power,s.Observation.Power){reject("missing finalized transition evidence");continue}
  if s.Observation.Power[q.Cons]<=0||a.Power[q.Cons]<=0||b.Power[q.Cons]<=0{reject("validator not in witnessed transition set");continue}
  v,eligible,err:=app.maintenanceEligible(ctx,q.Operator);if err!=nil{return nil,err};if !eligible{reject("operator faulted or ineligible");continue}
  cons,err:=maintenanceCons(v);if err!=nil{return nil,err};if cons!=q.Cons{reject("consensus identity changed");continue}
  excluded[q.Cons]=true
  projected,err:=app.maintenanceProjected(ctx,excluded);if err!=nil{return nil,err}
  if !maintenanceSetsSafe(s.Observation,[]maintenancePower{a.Power,b.Power},projected,excluded){delete(excluded,q.Cons);reject("active floor or transition voting power");continue}
  addr,err:=maintenanceConsBytes(q.Cons);if err!=nil{return nil,err}
  info,err:=app.SlashingKeeper.GetValidatorSigningInfo(ctx,addr);if err!=nil{return nil,err}
  if info.Tombstoned{delete(excluded,q.Cons);reject("tombstoned validator");continue}
  r:=maintenanceRecord{Operator:q.Operator,Cons:q.Cons,Generation:q.Generation+1,Phase:maintenanceRemovalPending,ReportHeight:h,ExpectedRemovalHeight:h+2,StartHeight:info.StartHeight,IndexOffset:info.IndexOffset,Missed:info.MissedBlocksCounter,JailedUntil:info.JailedUntil.UTC().Format("2006-01-02T15:04:05.999999999Z07:00"),MissedEligible:old.MissedEligible,UnresolvedEligible:old.UnresolvedEligible}
  s.Records[q.Cons]=r
  maintenanceEvent(ctx,"yokefellow_maintenance_accepted",q.Operator,r.Generation,"wait for observed consensus exclusion")
 }
 s.Queue=nil
 if err:=app.maintenanceDeleteExcludedIndex(ctx,s);err!=nil{return nil,err}
 if err:=app.saveMaintenance(ctx,s);err!=nil{return nil,err}
 updates,err:=m.AppModule.EndBlock(c);if err!=nil{return nil,err}
 // Bonding hooks may update the saved recovery record.
 s,err=app.loadMaintenance(ctx);if err!=nil{return nil,err}
 if err:=app.maintenanceDeleteExcludedIndex(ctx,s);err!=nil{return nil,err}
 snap,err:=app.maintenanceNextSnapshot(ctx,s);if err!=nil{return nil,err}
 s.Scheduled[strconv.FormatInt(snap.Height,10)]=snap
 for k:=range s.Scheduled{n,err:=strconv.ParseInt(k,10,64);if err!=nil{return nil,err};if n<h-3{delete(s.Scheduled,k)}}
 if err:=app.saveMaintenance(ctx,s);err!=nil{return nil,err}
 return updates,nil
}

// Only the native downtime module sees filtered transitional obligations.
// The original vote set remains intact for evidence, distribution and history.
type maintenanceSlashingModule struct{ slashing.AppModule; app *EVMD }
func(m maintenanceSlashingModule) BeginBlock(c context.Context)error{
 ctx:=sdk.UnwrapSDKContext(c);app:=m.app
 if !app.testnetOnboardingEnabled(ctx){return m.AppModule.BeginBlock(c)}
 s,err:=app.loadMaintenance(ctx);if err!=nil{return err}
 h:=ctx.BlockHeight();obs:=maintenanceObservation{Height:h-1,Power:maintenancePower{},Signed:map[string]bool{}}
 filtered:=make([]abci.VoteInfo,0,len(ctx.VoteInfos()))
 for _,vote:=range ctx.VoteInfos(){
  cons:=hex.EncodeToString(vote.Validator.Address)
  if vote.Validator.Power<=0||obs.Power[cons]!=0{return fmt.Errorf("invalid finalized maintenance observation")}
  obs.Power[cons]=vote.Validator.Power;obs.Signed[cons]=vote.BlockIdFlag==cmtproto.BlockIDFlagCommit
  r,ok:=s.Records[cons]
  if ok&&r.Phase==maintenanceRemovalPending&&h>r.ReportHeight&&h<=r.ReportHeight+2{
   _,eligible,err:=app.maintenanceEligible(ctx,r.Operator);if err!=nil{return err}
   if eligible{
    if len(r.ProtectedVotes)>=2{return fmt.Errorf("unbounded maintenance transition")}
    r.ProtectedVotes=append(r.ProtectedVotes,maintenanceVote{Height:h-1,Flag:int32(vote.BlockIdFlag)})
    s.Records[cons]=r
    maintenanceEvent(ctx,"yokefellow_maintenance_transition_vote",r.Operator,r.Generation,strconv.FormatInt(h-1,10)+":"+strconv.FormatInt(int64(vote.BlockIdFlag),10))
    continue
   }
  }
  filtered=append(filtered,vote)
 }
 previous,havePrevious:=s.Scheduled[strconv.FormatInt(h-1,10)]
 for _,k:=range maintenanceSortedRecords(s.Records){
  r:=s.Records[k];_,present:=obs.Power[k]
  switch r.Phase{
  case maintenanceRemovalPending,maintenancePaused:
   if !present&&h-1>=r.ExpectedRemovalHeight{
    if r.Phase==maintenanceRemovalPending{r.Phase=maintenancePaused;r.RemovalObservedHeight=h-1;maintenanceEvent(ctx,"yokefellow_maintenance_effective",r.Operator,r.Generation,"observed removal")}
    if havePrevious&&previous.Counterfactual[k]>0{r.MissedEligible++;maintenanceEvent(ctx,"yokefellow_maintenance_eligible_missed",r.Operator,r.Generation,strconv.FormatInt(h-1,10))}
    if !havePrevious{r.UnresolvedEligible++}
   }
  case maintenanceRecoveryPending,maintenanceStandby:
   if present&&h-1>=r.ResumeHeight+2{r.Phase=maintenanceActive;r.RecoveryObservedHeight=h-1;maintenanceEvent(ctx,"yokefellow_maintenance_recovered",r.Operator,r.Generation,"observed active consensus membership")
   }else if havePrevious&&h-1>=r.ResumeHeight+2&&!present&&previous.Power[k]==0{r.Phase=maintenanceStandby}
  }
  s.Records[k]=r
 }
 s.Observation=obs
 if err:=app.saveMaintenance(ctx,s);err!=nil{return err}
 return m.AppModule.BeginBlock(ctx.WithVoteInfos(filtered))
}

// The native bonded hook ordinarily resets StartHeight. A maintenance-only
// return preserves the prior ring and remaining effective grace instead.
// Genuine native fault transitions follow the native hook unchanged.
type maintenanceSlashingHooks struct{ slashingkeeper.Hooks; app *EVMD }
func(m maintenanceSlashingHooks) AfterValidatorBonded(c context.Context,cons sdk.ConsAddress,val sdk.ValAddress)error{
 ctx:=sdk.UnwrapSDKContext(c);app:=m.app
 if !app.testnetOnboardingEnabled(ctx){return m.Hooks.AfterValidatorBonded(c,cons,val)}
 s,err:=app.loadMaintenance(ctx);if err!=nil{return err}
 k:=hex.EncodeToString(cons);r,ok:=s.Records[k]
 if !ok||(r.Phase!=maintenanceRecoveryPending&&r.Phase!=maintenanceStandby){return m.Hooks.AfterValidatorBonded(c,cons,val)}
 operator,err:=app.StakingKeeper.ValidatorAddressCodec().BytesToString(val);if err!=nil{return err};if operator!=r.Operator{return fmt.Errorf("maintenance recovery operator mismatch")}
 info,err:=app.SlashingKeeper.GetValidatorSigningInfo(ctx,cons);if err!=nil{return err}
 if info.Tombstoned{return fmt.Errorf("tombstoned maintenance recovery")}
 timestamp:=info.JailedUntil.UTC().Format("2006-01-02T15:04:05.999999999Z07:00")
 if timestamp!=r.JailedUntil{
  return m.Hooks.AfterValidatorBonded(c,cons,val)
 }
 if info.StartHeight!=r.StartHeight||info.IndexOffset!=r.IndexOffset||info.MissedBlocksCounter!=r.Missed{return fmt.Errorf("maintenance signing history changed unexpectedly")}
 h:=ctx.BlockHeight();if h<r.ResumeHeight||r.ResumeHeight<=r.ReportHeight{return fmt.Errorf("invalid maintenance recovery height")}
 // Last-commit assessment on return is h+3. Without maintenance the next
 // unprocessed assessment would have been ReportHeight+1.
 info.StartHeight=r.StartHeight+h-r.ReportHeight+2
 if err:=app.SlashingKeeper.SetValidatorSigningInfo(ctx,cons,info);err!=nil{return err}
 r.RebondHeight=h;s.Records[k]=r
 return app.saveMaintenance(ctx,s)
}

func(app *EVMD) maintenanceStatusHTTP(w http.ResponseWriter,r *http.Request){
 w.Header().Set("Content-Type","application/json");w.Header().Set("Cache-Control","no-store")
 if r.Method!=http.MethodGet{w.Header().Set("Allow","GET");w.WriteHeader(http.StatusMethodNotAllowed);return}
 ctx,err:=app.CreateQueryContext(0,false)
 if err==nil{
  enabled:=app.testnetOnboardingEnabled(ctx)
  if !enabled{_ = json.NewEncoder(w).Encode(map[string]any{"chain_id":ctx.ChainID(),"height":ctx.BlockHeight(),"enabled":false});return}
  s,err:=app.loadMaintenance(ctx);if err==nil{
   faulted:=map[string]bool{}
   for _,k:=range maintenanceSortedRecords(s.Records){_,eligible,e:=app.maintenanceEligible(ctx,s.Records[k].Operator);if e!=nil{err=e;break};faulted[k]=!eligible}
   if err==nil{_ = json.NewEncoder(w).Encode(map[string]any{"chain_id":ctx.ChainID(),"height":ctx.BlockHeight(),"enabled":true,"minimum_active":maintenanceMinActive,"records":s.Records,"fault_or_ineligible":faulted});return}
  }
 }
 w.WriteHeader(http.StatusServiceUnavailable);_ = json.NewEncoder(w).Encode(map[string]string{"error":"committed maintenance state unavailable"})
}
