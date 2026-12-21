package evmd

import (
 "testing"
 "cosmossdk.io/collections"
 sdkmath "cosmossdk.io/math"
 sdk "github.com/cosmos/cosmos-sdk/types"
 authtypes "github.com/cosmos/cosmos-sdk/x/auth/types"
 v1 "github.com/cosmos/cosmos-sdk/x/gov/types/v1"
 stakingkeeper "github.com/cosmos/cosmos-sdk/x/staking/keeper"
 stakingtypes "github.com/cosmos/cosmos-sdk/x/staking/types"
)

// Invoked after real InitChain for each supported founding set. All mutations
// use discarded caches, including the synthetic module vote (no signer).
func (app *EVMD) CheckFoundingGovernanceFixture(t *testing.T,ctx sdk.Context){
 t.Helper()
 cfg,err:=app.foundingConfig(ctx)
 if err!=nil||cfg==nil {t.Fatalf("missing funding config: %v",err)}
 atom:=sdkmath.NewInt(1_000_000_000_000_000_000)
 companyPower:=atom.MulRaw(foundingBondYES)
 eligible:=companyPower.Add(atom.MulRaw(int64(len(cfg.Delegations))))
 addr:=func(v string)sdk.AccAddress{
  raw,err:=app.StakingKeeper.ValidatorAddressCodec().StringToBytes(v)
  if err!=nil{t.Fatal(err)}
  return sdk.AccAddress(raw)
 }
 company:=addr(cfg.CompanyValidator)
 independent:=addr(cfg.Delegations[0].ValidatorAddress)
 fund:=authtypes.NewModuleAddress(foundingModuleName)
 proposal:=v1.Proposal{Id:1}
 vote:=func(c sdk.Context,a sdk.AccAddress,opts v1.WeightedVoteOptions){
  t.Helper()
  if err:=app.GovKeeper.Votes.Set(c,collections.Join(proposal.Id,a),v1.NewVote(proposal.Id,a,opts,""));err!=nil{t.Fatal(err)}
 }
 yes:=v1.NewNonSplitVoteOption(v1.OptionYes)
 no:=v1.NewNonSplitVoteOption(v1.OptionNo)
 tally:=func(c sdk.Context,wantTotal,wantYes,wantNo sdkmath.Int){
  t.Helper()
  power,total,results,err:=foundingGovernanceTally(app.StakingKeeper)(c,app.GovKeeper,proposal)
  if err!=nil{t.Fatal(err)}
  if !total.Equal(wantTotal)||!power.Equal(sdkmath.LegacyNewDecFromInt(wantYes.Add(wantNo)))||
   !results[v1.OptionYes].Equal(sdkmath.LegacyNewDecFromInt(wantYes))||!results[v1.OptionNo].Equal(sdkmath.LegacyNewDecFromInt(wantNo)){
    t.Fatalf("unexpected governance total=%s power=%s results=%v; expected total=%s yes=%s no=%s",total,power,results,wantTotal,wantYes,wantNo)
  }
 }
 cache,_:=ctx.CacheContext()
 vote(cache,independent,yes)
 vote(cache,fund,yes)
 tally(cache,eligible,atom,sdkmath.ZeroInt())
 cache,_=ctx.CacheContext()
 vote(cache,company,yes)
 vote(cache,independent,no)
 tally(cache,eligible,companyPower,atom)
 // Check the actual wired keeper and quorum, not only the helper.
 cache,_=ctx.CacheContext()
 vote(cache,company,yes)
 passed,_,_,err:=app.GovKeeper.Tally(cache,proposal)
 if err!=nil||!passed{t.Fatalf("company-owned stake should satisfy default genesis quorum: %v",err)}
 cache,_=ctx.CacheContext()
 vote(cache,independent,yes)
 passed,_,_,err=app.GovKeeper.Tally(cache,proposal)
 if err!=nil||passed{t.Fatalf("one funded validator must not satisfy genesis quorum: %v",err)}
 // Actual replacement increases eligibility without changing consensus bond.
 cache,_=ctx.CacheContext()
 owner,err:=app.AccountKeeper.AddressCodec().BytesToString(independent)
 if err!=nil{t.Fatal(err)}
 if err:=app.voluntaryFoundingBuyout(cache,owner,atom);err!=nil{t.Fatal(err)}
 vote(cache,independent,yes)
 tally(cache,eligible.Add(atom),atom.MulRaw(2),sdkmath.ZeroInt())
 // Public delegation is inherited normally, but its owner can override.
 state,err:=app.readYESIssuance(ctx)
 if err!=nil||state==nil{t.Fatalf("missing issuance: %v",err)}
 treasury,err:=app.yesTreasury(ctx,state.Treasury)
 if err!=nil{t.Fatal(err)}
 cache,_=ctx.CacheContext()
 publicStake:=atom.MulRaw(3)
 if _,err:=stakingkeeper.NewMsgServerImpl(app.StakingKeeper).Delegate(cache,&stakingtypes.MsgDelegate{DelegatorAddress:state.Treasury,ValidatorAddress:cfg.Delegations[0].ValidatorAddress,Amount:sdk.NewCoin(yesDenom,publicStake)});err!=nil{t.Fatal(err)}
 vote(cache,independent,yes)
 query,_:=cache.CacheContext()
 tally(query,eligible.Add(publicStake),atom.Add(publicStake),sdkmath.ZeroInt())
 vote(cache,treasury,no)
 tally(cache,eligible.Add(publicStake),atom,publicStake)
 // Weighted votes use only eligible stake.
 cache,_=ctx.CacheContext()
 vote(cache,independent,v1.WeightedVoteOptions{
  v1.NewWeightedVoteOption(v1.OptionYes,sdkmath.LegacyNewDecWithPrec(5,1)),
  v1.NewWeightedVoteOption(v1.OptionNo,sdkmath.LegacyNewDecWithPrec(5,1)),
 })
 tally(cache,eligible,atom.QuoRaw(2),atom.QuoRaw(2))
 t.Log("founding governance exclusion, quorum, module vote, replacement, public delegation override and weighted votes verified")
}
