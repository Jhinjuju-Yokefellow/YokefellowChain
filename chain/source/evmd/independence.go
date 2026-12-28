package evmd

import (
 "bytes"
 "context"
 "encoding/json"
 "errors"
 "fmt"
 "regexp"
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

// Native protocol candidate. All operations are authorized by successfully
// authenticated SDK MsgSend self-transfers; no EVM or authz wrapper path.
const independencePrefix="yokefellow:independence:v1:"
var independenceReserveKey=[]byte("yokefellow/independence/reserve/v1")
var independenceGovReserveKey=[]byte("yokefellow/independence/gov-reserve/v1")
const treasuryPool="treasury"
const governancePool="governance"
var independenceID=regexp.MustCompile("^[a-f0-9]{64}$")
const maxObservationGap=int64(60)

type independenceDepositKey struct{}
type independenceDeposit struct{ Sender sdk.AccAddress; Amount sdkmath.Int }
func allowedIndependenceDeposit(ctx context.Context,from sdk.AccAddress,coins sdk.Coins)bool{
 grant,ok:=ctx.Value(independenceDepositKey{}).(independenceDeposit)
 return ok&&from.Equals(grant.Sender)&&len(coins)==1&&coins[0].Denom==yesDenom&&coins[0].Amount.Equal(grant.Amount)
}
type independenceConsent struct{
 Owner string `json:"owner"`
 Validator string `json:"validator"`
 Amount string `json:"amount"`
 Expires int64 `json:"expires"`
 Status string `json:"status"`
 PriorGeneration string `json:"prior_generation"`
 Pool string `json:"pool"`
}
// The reviewer verifies two independent archival testnet nodes and identity
// custody off-chain. The native state authenticates the treasury attestation,
// enforces the measured thresholds and binds it to one specific live consent.
// No mainnet consensus execution contacts a network endpoint.
type independenceQualification struct{
 Validator string `json:"validator"`
 Digest string `json:"evidence_sha256"`
 Start int64 `json:"start_unix"`
 End int64 `json:"end_unix"`
 Eligible int64 `json:"eligible_blocks"`
 Signed int64 `json:"signed_blocks"`
}
// A reviewed Testnet-2 onboarding approval is deliberately distinct from
// production qualification evidence. Only the named maintenance upgrade
// may activate this marker on Testnet-2. The mainnet 30-day rule is unchanged.
var validatorMaintenanceActivationKey=[]byte("yokefellow/validator-maintenance/active/v1")
type testnetOnboardingApproval struct {
 Validator string `json:"validator"`
 Owner string `json:"owner"`
 Digest string `json:"onboarding_sha256"`
 ApprovedHeight int64 `json:"approved_height"`
}
func(app *EVMD) testnetOnboardingEnabled(ctx sdk.Context)bool{
 return ctx.ChainID()=="yokefellow-testnet-2"&&bytes.Equal(ctx.KVStore(app.keys[minttypes.StoreKey]).Get(validatorMaintenanceActivationKey),[]byte{1})
}
func testnetOnboardingDigestValid(digest string)bool{
 return independenceID.MatchString(digest)&&digest!=strings.Repeat("0",64)
}
func(app *EVMD) attestTestnetOnboarding(ctx sdk.Context,args []string)error{
 if !app.testnetOnboardingEnabled(ctx){return fmt.Errorf("testnet onboarding approval unavailable")}
 if len(args)!=3||!independenceID.MatchString(args[1])||!testnetOnboardingDigestValid(args[2])||ctx.BlockHeight()<1{return fmt.Errorf("invalid testnet onboarding approval")}
 var c independenceConsent
 found,err:=app.independenceRead(ctx,independenceKey("consent",args[1]),&c);if err!=nil{return err}
 if !found||c.Status!="pending"||ctx.BlockTime().Unix()>=c.Expires{return fmt.Errorf("active signed operator consent required")}
 store:=ctx.KVStore(app.keys[minttypes.StoreKey])
 key:=independenceKey("testnet-onboarding",args[1]);digestKey:=independenceKey("testnet-onboarding-digest",args[2])
 if store.Has(key)||store.Has(digestKey){return fmt.Errorf("testnet onboarding approval or evidence already used")}
 a:=testnetOnboardingApproval{Validator:c.Validator,Owner:c.Owner,Digest:args[2],ApprovedHeight:ctx.BlockHeight()}
 if err:=app.independenceWrite(ctx,key,a);err!=nil{return err}
 store.Set(digestKey,[]byte(args[1]))
 ctx.EventManager().EmitEvent(sdk.NewEvent("yokefellow_testnet_onboarding_approved",sdk.NewAttribute("consent_id",args[1]),sdk.NewAttribute("validator",c.Validator),sdk.NewAttribute("review_sha256",args[2])))
 return nil
}
func(app *EVMD) requireAdmissionQualification(ctx sdk.Context,id,val string,consent independenceConsent)error{
 if app.testnetOnboardingEnabled(ctx){
  var approval testnetOnboardingApproval
  found,err:=app.independenceRead(ctx,independenceKey("testnet-onboarding",id),&approval);if err!=nil{return err}
  if !found||approval.Validator!=val||approval.Owner!=consent.Owner||!testnetOnboardingDigestValid(approval.Digest)||approval.ApprovedHeight<1||approval.ApprovedHeight>ctx.BlockHeight(){return fmt.Errorf("verified testnet onboarding approval required for this consent")}
  return nil
 }
 var qualification independenceQualification
 qualified,err:=app.independenceRead(ctx,independenceKey("qualification",id),&qualification);if err!=nil{return err}
 if !qualified||qualification.Validator!=val||!validQualification(qualification,ctx.BlockTime().Unix()){return fmt.Errorf("verified testnet qualification required for this consent")}
 return nil
}
const qualificationPeriod=int64(30*24*60*60)
func validQualification(q independenceQualification,now int64)bool{
 return independenceID.MatchString(q.Digest)&&q.Digest!=strings.Repeat("0",64)&&q.Start>0&&q.End>q.Start&&q.End-q.Start>=qualificationPeriod&&q.End<=now&&now-q.End<=qualificationPeriod&&q.Eligible>0&&q.Eligible<=100_000_000&&q.Signed>=0&&q.Signed<=q.Eligible&&q.Signed*100>=q.Eligible*95
}
func(app *EVMD) attestIndependenceQualification(ctx sdk.Context,args []string)error{
 if app.testnetOnboardingEnabled(ctx){return fmt.Errorf("Testnet-2 uses reviewed onboarding approval, not timed qualification")}
 if len(args)!=7||!independenceID.MatchString(args[1]){return fmt.Errorf("invalid qualification arguments")}
 var c independenceConsent
 found,err:=app.independenceRead(ctx,independenceKey("consent",args[1]),&c);if err!=nil{return err}
 if !found||c.Status!="pending"||ctx.BlockTime().Unix()>=c.Expires{return fmt.Errorf("active signed operator consent required")}
 nums:=make([]int64,4)
 for i:=range nums{n,err:=strconv.ParseInt(args[i+3],10,64);if err!=nil||strconv.FormatInt(n,10)!=args[i+3]{return fmt.Errorf("noncanonical qualification count or time")};nums[i]=n}
 q:=independenceQualification{Validator:c.Validator,Digest:args[2],Start:nums[0],End:nums[1],Eligible:nums[2],Signed:nums[3]}
 if !validQualification(q,ctx.BlockTime().Unix()){return fmt.Errorf("qualification requires recent 30-day testnet service and 95 percent eligible signatures")}
 store:=ctx.KVStore(app.keys[minttypes.StoreKey])
 // No consent or reviewed evidence can be authorized twice.
 key:=independenceKey("qualification",args[1]);digestKey:=independenceKey("qualification-digest",q.Digest)
 if store.Has(key)||store.Has(digestKey){return fmt.Errorf("qualification or evidence already attested")}
 if err:=app.independenceWrite(ctx,key,q);err!=nil{return err}
 store.Set(digestKey,[]byte(args[1]))
 ctx.EventManager().EmitEvent(sdk.NewEvent("yokefellow_independence_qualified",sdk.NewAttribute("consent_id",args[1]),sdk.NewAttribute("validator",c.Validator),sdk.NewAttribute("evidence_sha256",q.Digest)))
 return nil
}
type independenceOperator struct{
 Generation string `json:"generation"`
 Phase string `json:"phase"`
 Pool string `json:"pool,omitempty"`
 Clock yespolicy.Inactivity `json:"clock"`
 LastTime int64 `json:"last_time"`
 LastHeight int64 `json:"last_height"`
 WasInactive bool `json:"was_inactive"`
}
func independenceKey(kind,id string)[]byte{return []byte("yokefellow/independence/v1/"+kind+"/"+id)}
func(app *EVMD) independenceRead(ctx sdk.Context,key []byte,out any)(bool,error){
 raw:=ctx.KVStore(app.keys[minttypes.StoreKey]).Get(key);if raw==nil{return false,nil}
 return true,json.Unmarshal(raw,out)
}
func(app *EVMD) independenceWrite(ctx sdk.Context,key []byte,value any)error{
 raw,err:=json.Marshal(value);if err!=nil{return err};ctx.KVStore(app.keys[minttypes.StoreKey]).Set(key,raw);return nil
}
func independencePoolKey(pool string)([]byte,error){
 switch pool{case treasuryPool:return independenceReserveKey,nil;case governancePool:return independenceGovReserveKey,nil;default:return nil,fmt.Errorf("invalid independence pool")}
}
func(app *EVMD) independenceReserve(ctx sdk.Context)(yespolicy.RevolvingReserve,error){return app.independenceReserveFor(ctx,treasuryPool)}
func(app *EVMD) independenceReserveFor(ctx sdk.Context,pool string)(yespolicy.RevolvingReserve,error){
 r:=yespolicy.NewRevolvingReserve();key,err:=independencePoolKey(pool);if err!=nil{return r,err}
 _,err=app.independenceRead(ctx,key,&r);if err!=nil{return r,err};return r,r.Validate()
}
// Both ledgers share physical module custody, not spending authority.
func(app *EVMD) independenceAvailable(ctx sdk.Context)(sdkmath.Int,error){
 total:=sdkmath.ZeroInt()
 for _,pool:=range []string{treasuryPool,governancePool}{
  reserve,err:=app.independenceReserveFor(ctx,pool);if err!=nil{return total,err}
  n,ok:=sdkmath.NewIntFromString(reserve.Available);if !ok{return total,fmt.Errorf("invalid reserve balance")}
  total=total.Add(n)
 }
 return total,nil
}
func(app *EVMD) checkIndependenceEscrow(ctx sdk.Context,fund sdk.AccAddress)error{
 available,err:=app.independenceAvailable(ctx);if err!=nil{return err}
 if app.BankKeeper.GetBalance(ctx,fund,yesDenom).Amount.LT(available){return fmt.Errorf("combined reserve exceeds liquid escrow")}
 return nil
}
func(app *EVMD) independenceState(ctx sdk.Context,val string)(independenceOperator,error){
 s:=independenceOperator{Generation:"genesis",Phase:"active",Pool:treasuryPool};_,err:=app.independenceRead(ctx,independenceKey("operator",val),&s);if err!=nil{return s,err}
 if s.Pool==""{s.Pool=treasuryPool};if _,err:=independencePoolKey(s.Pool);err!=nil{return s,err}
 if s.Generation!="genesis"&&!independenceID.MatchString(s.Generation){return s,fmt.Errorf("invalid stored generation")};switch s.Phase{case "active","exit_requested","recovering","closed":default:return s,fmt.Errorf("invalid stored lifecycle phase")};return s,nil
}
func(app *EVMD) saveIndependenceState(ctx sdk.Context,val string,s independenceOperator)error{return app.independenceWrite(ctx,independenceKey("operator",val),s)}
func independenceEntry(config *foundingGenesisConfig,val string)(int,bool){
 for i,e:=range config.Delegations{if e.ValidatorAddress==val{return i,true}};return 0,false
}
func(app *EVMD) saveIndependenceRegistry(ctx sdk.Context,c *foundingGenesisConfig)error{return app.independenceWrite(ctx,foundingRegistryKey,c)}
func(app *EVMD) independenceValidator(ctx sdk.Context,val string)(sdk.ValAddress,error){
 raw,err:=app.StakingKeeper.ValidatorAddressCodec().StringToBytes(val);if err!=nil{return nil,err}
 canonical,err:=app.StakingKeeper.ValidatorAddressCodec().BytesToString(raw);if err!=nil||canonical!=val{return nil,fmt.Errorf("noncanonical validator")}
 return sdk.ValAddress(raw),nil
}
func(app *EVMD) independenceTombstoned(ctx sdk.Context,v stakingtypes.Validator)(bool,error){
 addr,err:=v.GetConsAddr();if err!=nil{return false,err};return app.SlashingKeeper.IsTombstoned(ctx,addr),nil
}
func(app *EVMD) independenceAdmissionAmount(ctx sdk.Context,val sdk.ValAddress)(string,error){
 v,err:=app.StakingKeeper.GetValidator(ctx,val);if err!=nil{return "",err}
 tombstone,err:=app.independenceTombstoned(ctx,v);if err!=nil{return "",err}
 if v.Jailed||tombstone{return "",fmt.Errorf("jailed or tombstoned validator cannot be admitted")}
 d,err:=app.StakingKeeper.GetDelegation(ctx,sdk.AccAddress(val),val);if err!=nil{return "",err}
 return yespolicy.AdmissionAmount(v.TokensFromShares(d.Shares).TruncateInt().String())
}
func(app *EVMD) fundIndependence(ctx sdk.Context,c *foundingGenesisConfig,treasury sdk.AccAddress,amount sdkmath.Int,id,pool string)error{
 if !independenceID.MatchString(id){return fmt.Errorf("invalid funding ID")}
 store:=ctx.KVStore(app.keys[minttypes.StoreKey]);key:=independenceKey("funding",id);if store.Has(key){return fmt.Errorf("funding ID already used")}
 poolKey,err:=independencePoolKey(pool);if err!=nil{return err}
 reserve,err:=app.independenceReserveFor(ctx,pool);if err!=nil{return err}
 if pool==governancePool{err=reserve.FundGovernance(amount.String())}else{err=reserve.Fund(amount.String())};if err!=nil{return err}
 fund,err:=app.foundingFund(ctx,c.FundingAccount);if err!=nil{return err}
 before:=app.BankKeeper.GetBalance(ctx,fund,yesDenom).Amount
 supply:=app.BankKeeper.GetSupply(ctx,yesDenom).Amount
 // Narrow, in-process capability; cannot be passed by a user transaction.
 grant:=ctx.WithValue(independenceDepositKey{},independenceDeposit{treasury,amount})
 if err:=app.BankKeeper.SendCoins(grant,treasury,fund,sdk.NewCoins(sdk.NewCoin(yesDenom,amount)));err!=nil{return err}
 after:=app.BankKeeper.GetBalance(ctx,fund,yesDenom).Amount
 if !after.Equal(before.Add(amount))||!app.BankKeeper.GetSupply(ctx,yesDenom).Amount.Equal(supply){return fmt.Errorf("funding custody mismatch")}
 if err:=app.independenceWrite(ctx,poolKey,reserve);err!=nil{return err};if err:=app.checkIndependenceEscrow(ctx,fund);err!=nil{return err}
 store.Set(key,[]byte(amount.String()))
 ctx.EventManager().EmitEvent(sdk.NewEvent("yokefellow_independence_funded",sdk.NewAttribute("id",id),sdk.NewAttribute("pool",pool),sdk.NewAttribute("amount_yoke",amount.String())))
 return nil
}

// Called only on the existing verified EndBlock return ledger. Keep actual
// recovered principal in the same no-signer module as a treasury-owned
// revolving reserve. Other module balances are not available capital.
func(app *EVMD) creditIndependenceReturn(ctx sdk.Context,c *foundingGenesisConfig,amount sdkmath.Int,pool string)error{
 poolKey,err:=independencePoolKey(pool);if err!=nil{return err}
 reserve,err:=app.independenceReserveFor(ctx,pool);if err!=nil{return err};if err:=reserve.Recover(amount.String());err!=nil{return err}
 fund,err:=app.foundingFund(ctx,c.FundingAccount);if err!=nil{return err}
 if err:=app.independenceWrite(ctx,poolKey,reserve);err!=nil{return err};if err:=app.checkIndependenceEscrow(ctx,fund);err!=nil{return err}
 ctx.EventManager().EmitEvent(sdk.NewEvent("yokefellow_independence_recovered",sdk.NewAttribute("pool",pool),sdk.NewAttribute("amount_yoke",amount.String())))
 return nil
}
func(app *EVMD) admitIndependence(ctx sdk.Context,c *foundingGenesisConfig,id,val,pool string)error{
 poolKey,err:=independencePoolKey(pool);if err!=nil{return err}
 if !independenceID.MatchString(id){return fmt.Errorf("invalid admission ID")}
 if val==c.CompanyValidator||len(c.Delegations)>=yespolicy.MaxSupportedValidators{return fmt.Errorf("ineligible validator or supported registry full")}
 if _,ok:=independenceEntry(c,val);ok{return fmt.Errorf("validator already supported or awaiting closure")}
 var consent independenceConsent
 found,err:=app.independenceRead(ctx,independenceKey("consent",id),&consent);if err!=nil{return err}
 if !found||consent.Status!="pending"||consent.Validator!=val||consent.Pool!=pool||ctx.BlockTime().Unix()>=consent.Expires{return fmt.Errorf("missing or expired operator consent")}
 if err:=app.requireAdmissionQualification(ctx,id,val,consent);err!=nil{return err}
 previous,err:=app.independenceState(ctx,val);if err!=nil{return err};if previous.Generation!=consent.PriorGeneration{return fmt.Errorf("consent predates previous program participation")}
 raw,err:=app.independenceValidator(ctx,val);if err!=nil{return err}
 owner,err:=app.AccountKeeper.AddressCodec().BytesToString(raw);if err!=nil||owner!=consent.Owner{return fmt.Errorf("operator consent mismatch")}
 fund,err:=app.foundingFund(ctx,c.FundingAccount);if err!=nil{return err}
 if fund.Equals(sdk.AccAddress(raw)){return fmt.Errorf("invalid module operator")}
 if _,err:=app.StakingKeeper.GetDelegation(ctx,fund,raw);!errors.Is(err,stakingtypes.ErrNoDelegation){return fmt.Errorf("existing module delegation or unavailable state: %v",err)}
 if _,err:=app.StakingKeeper.GetUnbondingDelegation(ctx,fund,raw);!errors.Is(err,stakingtypes.ErrNoUnbondingDelegation){return fmt.Errorf("existing pending program return or unavailable state: %v",err)}
 amount,err:=app.independenceAdmissionAmount(ctx,raw);if err!=nil||amount!=consent.Amount{return fmt.Errorf("self-bond changed; obtain new consent")}
 n,ok:=sdkmath.NewIntFromString(amount);if !ok||!n.IsPositive(){return fmt.Errorf("invalid admission amount")}
 reserve,err:=app.independenceReserveFor(ctx,pool);if err!=nil{return err};if reserve.Funded=="0"{return fmt.Errorf("selected reserve not funded")}
 if err:=reserve.Deploy(amount);err!=nil{return err}
 before:=app.BankKeeper.GetBalance(ctx,fund,yesDenom).Amount;supply:=app.BankKeeper.GetSupply(ctx,yesDenom).Amount
 if before.LT(n){return fmt.Errorf("insufficient escrow")}
 if _,err:=stakingkeeper.NewMsgServerImpl(app.StakingKeeper).Delegate(ctx,&stakingtypes.MsgDelegate{DelegatorAddress:c.FundingAccount,ValidatorAddress:val,Amount:sdk.NewCoin(yesDenom,n)});err!=nil{return err}
 v,err:=app.StakingKeeper.GetValidator(ctx,raw);if err!=nil{return err}
 d,err:=app.StakingKeeper.GetDelegation(ctx,fund,raw);if err!=nil{return err}
 if !v.TokensFromShares(d.Shares).TruncateInt().Equal(n)||!app.BankKeeper.GetBalance(ctx,fund,yesDenom).Amount.Equal(before.Sub(n))||!app.BankKeeper.GetSupply(ctx,yesDenom).Amount.Equal(supply){return fmt.Errorf("admission custody or delegation mismatch")}
 c.Delegations=append(c.Delegations,foundingGenesisEntry{ValidatorAddress:val,Amount:amount,Target:yespolicy.SupportedBond})
 if err:=app.saveIndependenceRegistry(ctx,c);err!=nil{return err};if err:=app.independenceWrite(ctx,poolKey,reserve);err!=nil{return err};if err:=app.checkIndependenceEscrow(ctx,fund);err!=nil{return err}
 consent.Status="used";if err:=app.independenceWrite(ctx,independenceKey("consent",id),consent);err!=nil{return err}
 if err:=app.saveIndependenceState(ctx,val,independenceOperator{Generation:id,Phase:"active",Pool:pool});err!=nil{return err}
 ctx.EventManager().EmitEvent(sdk.NewEvent("yokefellow_independence_admitted",sdk.NewAttribute("validator",val),sdk.NewAttribute("generation",id),sdk.NewAttribute("pool",pool),sdk.NewAttribute("amount_yoke",amount)))
 return nil
}
func(app *EVMD) independenceCommand(ctx sdk.Context,tx sdk.Tx)(sdk.Context,error){
 if ctx.ChainID()!="yokefellow-1"{return ctx,fmt.Errorf("independence unavailable")}
 memo,ok:=tx.(sdk.TxWithMemo);if !ok{return ctx,fmt.Errorf("missing memo")}
 args:=strings.Split(strings.TrimPrefix(memo.GetMemo(),independencePrefix),":")
 msgs:=tx.GetMsgs();if len(msgs)!=1{return ctx,fmt.Errorf("one signed self-transfer required")}
 msg,ok:=msgs[0].(*banktypes.MsgSend)
 if !ok||msg.FromAddress!=msg.ToAddress||len(msg.Amount)!=1||msg.Amount[0].Denom!=yesDenom||!msg.Amount[0].Amount.Equal(sdkmath.OneInt()){return ctx,fmt.Errorf("invalid independence authorization")}
 cache,write:=ctx.CacheContext()
 c,err:=app.foundingConfig(cache);if err!=nil{return ctx,err};if c==nil{return ctx,fmt.Errorf("missing founding configuration")}
 owner,err:=app.yesTreasury(cache,msg.FromAddress);if err!=nil{return ctx,err}
 issuance,err:=app.readYESIssuance(cache);if err!=nil{return ctx,err};if issuance==nil{return ctx,fmt.Errorf("missing issuance state")}
 treasury:=msg.FromAddress==issuance.Treasury
 val,err:=app.StakingKeeper.ValidatorAddressCodec().BytesToString(owner);if err!=nil{return ctx,err}
 switch args[0]{
 case "fund","gov-fund":
  if !treasury||len(args)!=3{return ctx,fmt.Errorf("treasury funding authorization required")}
  n,ok:=sdkmath.NewIntFromString(args[2]);if !ok||!n.IsPositive()||n.String()!=args[2]{return ctx,fmt.Errorf("invalid atomic amount")}
  pool:=treasuryPool;if args[0]=="gov-fund"{pool=governancePool}
  if err:=app.fundIndependence(cache,c,owner,n,args[1],pool);err!=nil{return ctx,err}
 case "consent","gov-consent":
  if len(args)!=4||!independenceID.MatchString(args[1])||val==c.CompanyValidator{return ctx,fmt.Errorf("invalid consent")}
  if _,ok:=independenceEntry(c,val);ok{return ctx,fmt.Errorf("existing supported allocation")}
  key:=independenceKey("consent",args[1]);if cache.KVStore(app.keys[minttypes.StoreKey]).Has(key){return ctx,fmt.Errorf("consent ID already used")}
  expiry,err:=strconv.ParseInt(args[3],10,64);now:=cache.BlockTime().Unix()
  if err!=nil||strconv.FormatInt(expiry,10)!=args[3]||expiry<=now||expiry-now>int64(30*24*time.Hour/time.Second){return ctx,fmt.Errorf("invalid consent expiry")}
  n,err:=app.independenceAdmissionAmount(cache,sdk.ValAddress(owner));if err!=nil||n!=args[2]{return ctx,fmt.Errorf("consent amount must match live self-bond")}
  previous,err:=app.independenceState(cache,val);if err!=nil{return ctx,err}
  pool:=treasuryPool;if args[0]=="gov-consent"{pool=governancePool}
  if err:=app.independenceWrite(cache,key,independenceConsent{Owner:msg.FromAddress,Validator:val,Amount:n,Expires:expiry,Status:"pending",PriorGeneration:previous.Generation,Pool:pool});err!=nil{return ctx,err}
 case "revoke":
  if len(args)!=2||!independenceID.MatchString(args[1]){return ctx,fmt.Errorf("invalid revocation")}
  var consent independenceConsent;key:=independenceKey("consent",args[1]);found,err:=app.independenceRead(cache,key,&consent);if err!=nil{return ctx,err}
  if !found||consent.Owner!=msg.FromAddress||consent.Status!="pending"{return ctx,fmt.Errorf("consent not revocable")}
  consent.Status="revoked";if err:=app.independenceWrite(cache,key,consent);err!=nil{return ctx,err}
 case "onboard":
  if !treasury{return ctx,fmt.Errorf("treasury onboarding reviewer authorization required")}
  if err:=app.attestTestnetOnboarding(cache,args);err!=nil{return ctx,err}
 case "qualify":
  if !treasury{return ctx,fmt.Errorf("treasury qualification reviewer authorization required")}
  if err:=app.attestIndependenceQualification(cache,args);err!=nil{return ctx,err}
 case "admit":
  if !treasury||len(args)!=3{return ctx,fmt.Errorf("treasury admission authorization required")}
  if err:=app.admitIndependence(cache,c,args[1],args[2],treasuryPool);err!=nil{return ctx,err}
 case "exit","notice","recover":
  action:=args[0];target:=val;generation:=""
  if action=="exit"{if len(args)!=2{return ctx,fmt.Errorf("invalid departure")};generation=args[1]}else{
   if !treasury||(action=="notice"&&len(args)!=4)||(action=="recover"&&len(args)!=3){return ctx,fmt.Errorf("treasury review authorization required")}
   target=args[1];generation=args[2]
  }
  if _,ok:=independenceEntry(c,target);!ok{return ctx,fmt.Errorf("not a supported operator")}
  s,err:=app.independenceState(cache,target);if err!=nil{return ctx,err};if s.Generation!=generation||s.Phase!="active"{return ctx,fmt.Errorf("stale generation or departure already requested")}
  if action!="exit"{
   raw,err:=app.independenceValidator(cache,target);if err!=nil{return ctx,err};v,err:=app.StakingKeeper.GetValidator(cache,raw);if err!=nil{return ctx,err}
   if !v.Jailed{return ctx,fmt.Errorf("validator is not continuously jailed; active-set rank is not abandonment")}
  }
  if action=="notice"{if !independenceID.MatchString(args[3]){return ctx,fmt.Errorf("notice evidence digest required")};if err:=s.Clock.Notice(args[3]);err!=nil{return ctx,err};s.LastTime=cache.BlockTime().Unix();s.LastHeight=cache.BlockHeight();cache.EventManager().EmitEvent(sdk.NewEvent("yokefellow_independence_notice_evidence",sdk.NewAttribute("validator",target),sdk.NewAttribute("digest",args[3])))}else{
   if action=="recover"&&!s.Clock.Recoverable(){return ctx,fmt.Errorf("inactivity and cure period incomplete")}
   s.Phase="exit_requested"
  }
  if err:=app.saveIndependenceState(cache,target,s);err!=nil{return ctx,err}
  cache.EventManager().EmitEvent(sdk.NewEvent("yokefellow_independence_"+action,sdk.NewAttribute("validator",target),sdk.NewAttribute("generation",generation)))
 default:return ctx,fmt.Errorf("unknown independence command")
 }
 write();return ctx,nil
}

// Exit only the module's shares. Final rewards use the existing split. The
// replacement portion is liquid only on verified permanent disqualification.
// For temporary jail/inactivity, the normal staking keeper must accept the
// replacement or the whole cached exit retries later without partial payment.
func(app *EVMD) settleIndependenceExit(ctx sdk.Context,c *foundingGenesisConfig,e foundingGenesisEntry,s independenceOperator)error{
 fund,err:=app.foundingFund(ctx,c.FundingAccount);if err!=nil{return err}
 val,err:=app.independenceValidator(ctx,e.ValidatorAddress);if err!=nil{return err}
 d,err:=app.StakingKeeper.GetDelegation(ctx,fund,val)
 if errors.Is(err,stakingtypes.ErrNoDelegation){s.Phase="recovering";return app.saveIndependenceState(ctx,e.ValidatorAddress,s)};if err!=nil{return err}
 v,err:=app.StakingKeeper.GetValidator(ctx,val);if err!=nil{return err}
 tombstone,err:=app.independenceTombstoned(ctx,v);if err!=nil{return err}
 operator:=sdk.AccAddress(val);owner,err:=app.AccountKeeper.AddressCodec().BytesToString(operator);if err!=nil{return err}
 withdraw,err:=app.DistrKeeper.GetDelegatorWithdrawAddr(ctx,fund);if err!=nil{return err};if !bytes.Equal(withdraw,fund){return fmt.Errorf("funding withdrawal address changed")}
 supply:=app.BankKeeper.GetSupply(ctx,yesDenom).Amount
 principal:=v.TokensFromShares(d.Shares).TruncateInt()
 rewards,err:=app.DistrKeeper.WithdrawDelegationRewards(ctx,fund,val);if err!=nil{return err}
 net:=rewards.AmountOf(yesDenom)
 replacement:=sdkmath.ZeroInt()
 if net.IsPositive(){
  plan,err:=yespolicy.PlanFoundingBuyout(net.BigInt(),principal.BigInt());if err!=nil{return err}
  if !tombstone{replacement=sdkmath.NewIntFromBigInt(plan.ReplacementBond)}
  if err:=app.BankKeeper.SendCoins(ctx,fund,operator,sdk.NewCoins(sdk.NewCoin(yesDenom,net)));err!=nil{return err}
  if replacement.IsPositive(){
   if _,err:=stakingkeeper.NewMsgServerImpl(app.StakingKeeper).Delegate(ctx,&stakingtypes.MsgDelegate{DelegatorAddress:owner,ValidatorAddress:e.ValidatorAddress,Amount:sdk.NewCoin(yesDenom,replacement)});err!=nil{return err}
  }
 }
 // Re-read module delegation after the reward/replacement hooks.
 d,err=app.StakingKeeper.GetDelegation(ctx,fund,val);if err!=nil{return err}
 _,released,err:=app.StakingKeeper.Undelegate(ctx,fund,val,d.Shares);if err!=nil{return err}
 if _,err:=app.StakingKeeper.GetDelegation(ctx,fund,val);!errors.Is(err,stakingtypes.ErrNoDelegation){return fmt.Errorf("module shares remain after exit")}
 if !app.BankKeeper.GetSupply(ctx,yesDenom).Amount.Equal(supply){return fmt.Errorf("exit changed YES supply")}
 if err:=app.checkIndependenceEscrow(ctx,fund);err!=nil{return err}
 s.Phase="recovering";if err:=app.saveIndependenceState(ctx,e.ValidatorAddress,s);err!=nil{return err}
 ctx.EventManager().EmitEvent(sdk.NewEvent("yokefellow_independence_exit_settled",sdk.NewAttribute("validator",e.ValidatorAddress),sdk.NewAttribute("generation",s.Generation),sdk.NewAttribute("net_yoke",net.String()),sdk.NewAttribute("replacement_yoke",replacement.String()),sdk.NewAttribute("unbonding_yoke",released.String())))
 return nil
}

// The registry is capped at 100 live or recovering allocations. Each block
// observes each entry, but attempts at most one expensive exit, round-robin.
// Closure occurs only once no module shares or pending unbondings remain.
// Historical generation records are retained, allowing fresh reapplication.
func(app *EVMD) runIndependenceLifecycle(ctx sdk.Context,c *foundingGenesisConfig)error{
 if len(c.Delegations)>yespolicy.MaxSupportedValidators{return fmt.Errorf("supported registry exceeds cap")}
 fund,err:=app.foundingFund(ctx,c.FundingAccount);if err!=nil{return err}
 kept:=make([]foundingGenesisEntry,0,len(c.Delegations))
 selected:=-1;if len(c.Delegations)>0{selected=int(ctx.BlockHeight()%int64(len(c.Delegations)))}
 for i,e:=range c.Delegations{
  s,err:=app.independenceState(ctx,e.ValidatorAddress);if err!=nil{return err}
  val,err:=app.independenceValidator(ctx,e.ValidatorAddress);if err!=nil{return err}
  _,dErr:=app.StakingKeeper.GetDelegation(ctx,fund,val);if dErr!=nil&&!errors.Is(dErr,stakingtypes.ErrNoDelegation){return dErr}
  if errors.Is(dErr,stakingtypes.ErrNoDelegation){
   _,uErr:=app.StakingKeeper.GetUnbondingDelegation(ctx,fund,val)
   if errors.Is(uErr,stakingtypes.ErrNoUnbondingDelegation){
    s.Phase="closed";if err:=app.independenceWrite(ctx,independenceKey("history",e.ValidatorAddress+"/"+s.Generation),s);err!=nil{return err}
    if err:=app.saveIndependenceState(ctx,e.ValidatorAddress,s);err!=nil{return err}
    continue
   }
   if uErr!=nil{return uErr};s.Phase="recovering"
  }
  if s.Phase=="active"{
   v,err:=app.StakingKeeper.GetValidator(ctx,val);if err!=nil{return err}
   // A healthy unbonded validator may be operating normally outside the active set.
   inactive:=v.Jailed
   delta:=int64(0);now:=ctx.BlockTime().Unix()
   if inactive&&s.WasInactive&&ctx.BlockHeight()==s.LastHeight+1&&now>=s.LastTime&&now-s.LastTime<=maxObservationGap{delta=now-s.LastTime}
   if err:=s.Clock.Observe(inactive,delta);err!=nil{return err}
   s.LastTime=now;s.LastHeight=ctx.BlockHeight();s.WasInactive=inactive
   tombstone,err:=app.independenceTombstoned(ctx,v);if err!=nil{return err};if tombstone{s.Phase="exit_requested"}
  }
  if err:=app.saveIndependenceState(ctx,e.ValidatorAddress,s);err!=nil{return err}
  if s.Phase=="exit_requested"&&i==selected{
   cache,write:=ctx.CacheContext()
   if err:=app.settleIndependenceExit(cache,c,e,s);err==nil{write()}else{ctx.EventManager().EmitEvent(sdk.NewEvent("yokefellow_independence_exit_pending",sdk.NewAttribute("validator",e.ValidatorAddress)))}
  }
  kept=append(kept,e)
 }
 if len(kept)!=len(c.Delegations){c.Delegations=kept;return app.saveIndependenceRegistry(ctx,c)}
 return nil
}
