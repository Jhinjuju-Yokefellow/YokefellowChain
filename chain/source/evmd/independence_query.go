package evmd

import (
 "encoding/json"
 "errors"
 "fmt"
 "net/http"

 sdkmath "cosmossdk.io/math"
 sdk "github.com/cosmos/cosmos-sdk/types"
 minttypes "github.com/cosmos/cosmos-sdk/x/mint/types"
 stakingtypes "github.com/cosmos/cosmos-sdk/x/staking/types"
 "github.com/cosmos/evm/evmd/yespolicy"
)

var independenceGenesisPrincipalKey=[]byte("yokefellow/independence/genesis-principal/v1")

type independencePoolView struct{
 yespolicy.RevolvingReserve
 GenesisPrincipal string `json:"genesis_principal_yoke"`
 LiveDelegated string `json:"live_delegated_yoke"`
 PendingUnbonding string `json:"pending_unbonding_yoke"`
 MaturedUncredited string `json:"matured_uncredited_yoke"`
 LossOrRounding string `json:"loss_or_rounding_yoke"`
}
type independenceValidatorView struct{
 Validator string `json:"validator"`
 Generation string `json:"generation"`
 Pool string `json:"pool"`
 Phase string `json:"phase"`
 InitialPrincipal string `json:"initial_principal_yoke"`
 ProtocolPrincipal string `json:"protocol_principal_yoke"`
 PendingUnbonding string `json:"pending_unbonding_yoke"`
 OperatorOwnedBond string `json:"operator_owned_bond_yoke"`
 Bonded bool `json:"bonded"`
 Jailed bool `json:"jailed"`
 Tombstoned bool `json:"tombstoned"`
 Inactivity yespolicy.Inactivity `json:"inactivity"`
}
type independenceView struct{
 ChainID string `json:"chain_id"`
 Height int64 `json:"height"`
 FundingAccount string `json:"funding_account"`
 EscrowLiquid string `json:"escrow_liquid_yoke"`
 UnallocatedLiquid string `json:"unallocated_liquid_yoke"`
 Treasury independencePoolView `json:"treasury"`
 Governance independencePoolView `json:"governance"`
 Validators []independenceValidatorView `json:"validators"`
}
type independenceTotals struct{bonded,pending sdkmath.Int}
func(app *EVMD) independenceSnapshot(ctx sdk.Context)(independenceView,error){
 out:=independenceView{ChainID:ctx.ChainID(),Height:ctx.BlockHeight(),Validators:[]independenceValidatorView{}}
 if out.ChainID!="yokefellow-1"{return out,fmt.Errorf("wrong chain")}
 c,err:=app.foundingConfig(ctx);if err!=nil{return out,err};if c==nil||len(c.Delegations)>yespolicy.MaxSupportedValidators{return out,fmt.Errorf("missing or invalid registry")}
 fund,err:=app.foundingFund(ctx,c.FundingAccount);if err!=nil{return out,err}
 out.FundingAccount=c.FundingAccount
 totals:=map[string]independenceTotals{treasuryPool:{sdkmath.ZeroInt(),sdkmath.ZeroInt()},governancePool:{sdkmath.ZeroInt(),sdkmath.ZeroInt()}}
 for _,entry:=range c.Delegations{
  s,err:=app.independenceState(ctx,entry.ValidatorAddress);if err!=nil{return out,err}
  addr,err:=app.independenceValidator(ctx,entry.ValidatorAddress);if err!=nil{return out,err}
  d,derr:=app.StakingKeeper.GetDelegation(ctx,fund,addr)
  if derr!=nil&&!errors.Is(derr,stakingtypes.ErrNoDelegation){return out,derr}
  v,verr:=app.StakingKeeper.GetValidator(ctx,addr)
  if verr!=nil&&(!errors.Is(verr,stakingtypes.ErrNoValidatorFound)||derr==nil){return out,verr}
  current,owned,pending:=sdkmath.ZeroInt(),sdkmath.ZeroInt(),sdkmath.ZeroInt()
  row:=independenceValidatorView{Validator:entry.ValidatorAddress,Generation:s.Generation,Pool:s.Pool,Phase:s.Phase,InitialPrincipal:entry.Amount,Inactivity:s.Clock}
  if verr==nil{
   row.Bonded=v.IsBonded();row.Jailed=v.Jailed
   row.Tombstoned,err=app.independenceTombstoned(ctx,v);if err!=nil{return out,err}
   if derr==nil{current=v.TokensFromShares(d.Shares).TruncateInt()}
   self,err:=app.StakingKeeper.GetDelegation(ctx,sdk.AccAddress(addr),addr)
   if err==nil{owned=v.TokensFromShares(self.Shares).TruncateInt()}else if !errors.Is(err,stakingtypes.ErrNoDelegation){return out,err}
  }
  u,err:=app.StakingKeeper.GetUnbondingDelegation(ctx,fund,addr)
  if err==nil{for _,p:=range u.Entries{pending=pending.Add(p.Balance)}}else if !errors.Is(err,stakingtypes.ErrNoUnbondingDelegation){return out,err}
  row.ProtocolPrincipal=current.String();row.PendingUnbonding=pending.String();row.OperatorOwnedBond=owned.String()
  total:=totals[s.Pool];total.bonded=total.bonded.Add(current);total.pending=total.pending.Add(pending);totals[s.Pool]=total
  out.Validators=append(out.Validators,row)
 }
 initial,ok:=sdkmath.NewIntFromString(string(ctx.KVStore(app.keys[minttypes.StoreKey]).Get(independenceGenesisPrincipalKey)))
 if !ok||initial.IsNegative(){return out,fmt.Errorf("missing genesis principal baseline")}
 accountedLiquid:=sdkmath.ZeroInt()
 for _,pool:=range []string{treasuryPool,governancePool}{
  r,err:=app.independenceReserveFor(ctx,pool);if err!=nil{return out,err}
  amount,ok:=sdkmath.NewIntFromString(r.Funded);if !ok{return out,fmt.Errorf("invalid funded amount")}
  available,ok:=sdkmath.NewIntFromString(r.Available);if !ok{return out,fmt.Errorf("invalid available amount")}
  baseline:=sdkmath.ZeroInt();key:=foundingGovReturnsKey;if pool==treasuryPool{baseline=initial;key=foundingReturnsKey}
  mature,err:=app.foundingReturnsFor(ctx,key);if err!=nil{return out,err}
  accountedLiquid=accountedLiquid.Add(available).Add(mature)
  total:=totals[pool]
  loss:=baseline.Add(amount).Sub(available).Sub(mature).Sub(total.bonded).Sub(total.pending)
  if loss.IsNegative(){return out,fmt.Errorf("program principal exceeds authorized funding")}
  result:=independencePoolView{RevolvingReserve:r,GenesisPrincipal:baseline.String(),LiveDelegated:total.bonded.String(),PendingUnbonding:total.pending.String(),MaturedUncredited:mature.String(),LossOrRounding:loss.String()}
  if pool==treasuryPool{out.Treasury=result}else{out.Governance=result}
 }
 liquid:=app.BankKeeper.GetBalance(ctx,fund,yesDenom).Amount
 if liquid.LT(accountedLiquid){return out,fmt.Errorf("escrow does not cover both ledgers")}
 out.EscrowLiquid=liquid.String();out.UnallocatedLiquid=liquid.Sub(accountedLiquid).String()
 return out,nil
}

// Latest committed state only; no historical scans, arbitrary keys, writes,
// operator private metadata, or treasury authority. Deploy behind reviewed
// API rate limiting. This endpoint is a node report, not a light-client proof.
func(app *EVMD) independenceStatusHTTP(w http.ResponseWriter,r *http.Request){
 w.Header().Set("Content-Type","application/json")
 w.Header().Set("Cache-Control","no-store")
 if r.Method!=http.MethodGet{w.Header().Set("Allow","GET");w.WriteHeader(http.StatusMethodNotAllowed);return}
 ctx,err:=app.CreateQueryContext(0,false)
 if err==nil{var data independenceView;data,err=app.independenceSnapshot(ctx);if err==nil{_ = json.NewEncoder(w).Encode(data);return}}
 w.WriteHeader(http.StatusServiceUnavailable);_ = json.NewEncoder(w).Encode(map[string]string{"error":"committed independence state unavailable or unreconciled"})
}
