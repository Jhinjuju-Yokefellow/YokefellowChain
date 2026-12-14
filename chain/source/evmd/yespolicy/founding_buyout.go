package yespolicy

import (
 "fmt"
 "math/big"
)

// FoundingBuyoutPlan splits actual net collected YES rewards. The remaining
// treasury principal must be the live slash-adjusted, withdrawable delegation
// value, not the original grant amount. No state changes or token minting.
// Compensation receives the odd atomic unit and any excess at completion.
type FoundingBuyoutPlan struct {
 Compensation *big.Int
 ReplacementBond *big.Int
 MaximumPrincipalRelease *big.Int
}
func PlanFoundingBuyout(netRewards,remainingPrincipal *big.Int)(FoundingBuyoutPlan,error){
 if netRewards==nil || remainingPrincipal==nil || netRewards.Sign()<0 || remainingPrincipal.Sign()<0{return FoundingBuyoutPlan{},fmt.Errorf("invalid founding buyout amounts")}
 replace:=new(big.Int).Quo(new(big.Int).Set(netRewards),big.NewInt(2))
 if replace.Cmp(remainingPrincipal)>0{replace.Set(remainingPrincipal)}
 return FoundingBuyoutPlan{new(big.Int).Sub(netRewards,replace),replace,new(big.Int).Set(replace)},nil
}
