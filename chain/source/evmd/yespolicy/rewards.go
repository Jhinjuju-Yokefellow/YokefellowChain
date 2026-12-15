package yespolicy

import (
 "fmt"
 "math/big"
 "time"
)

// FeeSplit carries fractional fellows forward so the treasury receives exactly
// floor(cumulative fees / 5) regardless of how fees are spread across blocks.
func FeeSplit(fees *big.Int, carry int64) (treasury, validators *big.Int, nextCarry int64, err error) {
 if fees == nil || fees.Sign() < 0 || carry < 0 || carry >= 5 {return nil,nil,0,fmt.Errorf("invalid fee split")}
 n:=new(big.Int).Add(fees,big.NewInt(carry))
 remainder:=new(big.Int)
 treasury=new(big.Int)
 treasury.QuoRem(n,big.NewInt(5),remainder)
 validators=new(big.Int).Sub(fees,treasury)
 return treasury,validators,remainder.Int64(),nil
}

// InfrastructureFeeSplit distributes fee atoms deterministically in cycles of
// five: three validator/delegator atoms, one infrastructure atom, one treasury
// atom. The existing carry is the number of atoms already seen in the cycle.
// Treasury still receives floor(cumulative fees / 5); infrastructure receives
// its fourth atom, so simultaneous rounding never overdraws a small block.
func InfrastructureFeeSplit(fees *big.Int, carry int64) (treasury, infrastructure, validators *big.Int, nextCarry int64, err error) {
 treasury, _, nextCarry, err = FeeSplit(fees, carry)
 if err != nil { return nil,nil,nil,0,err }
 infrastructure = new(big.Int).Quo(new(big.Int).Add(fees,big.NewInt(carry+1)),big.NewInt(5))
 infrastructure.Sub(infrastructure,big.NewInt((carry+1)/5))
 validators = new(big.Int).Sub(new(big.Int).Sub(fees,treasury),infrastructure)
 if validators.Sign()<0 {return nil,nil,nil,0,fmt.Errorf("invalid infrastructure fee split")}
 return treasury,infrastructure,validators,nextCarry,nil
}

// ReserveTotals computes the total committed and progressively vested reserve.
// Each annual tranche unlocks linearly over 365 days from its actual issuance.
// Late annual issuance does not cause an immediate lump-sum reward.
func ReserveTotals(starts []time.Time, now time.Time)(committed,vested *big.Int,err error) {
 committed,vested=new(big.Int),new(big.Int)
 if len(starts)>EmissionYears {return nil,nil,fmt.Errorf("too many reward tranches")}
 for i,start:=range starts {
  if start.IsZero() || start.After(now) || (i>0 && start.Before(starts[i-1])) {return nil,nil,fmt.Errorf("invalid reward tranche start")}
  cap,_:=AnnualCap(i+1)
  reserve,_,_:=Allocation(cap)
  committed.Add(committed,reserve)
  elapsed:=now.Unix()-start.Unix()
  if elapsed>YearSeconds {elapsed=YearSeconds}
  unlocked:=new(big.Int).Quo(new(big.Int).Mul(reserve,big.NewInt(elapsed)),big.NewInt(YearSeconds))
  vested.Add(vested,unlocked)
 }
 return committed,vested,nil
}
