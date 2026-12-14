package yespolicy

import (
 "fmt"
 "math/big"
)

// PlanRestake uses integer base units, not floating point. Zero is opt-out.
// The caller supplies actual net collected rewards owned by this account.
func PlanRestake(rewards *big.Int, percent int)(bond,liquid *big.Int,err error){
 if rewards==nil || rewards.Sign()<0 || percent<0 || percent>100{return nil,nil,fmt.Errorf("invalid restaking input")}
 bond=new(big.Int).Mul(rewards,big.NewInt(int64(percent)))
 bond.Quo(bond,big.NewInt(100))
 liquid=new(big.Int).Sub(rewards,bond)
 return bond,liquid,nil
}
