package yespolicy

import (
 "math/big"
 "testing"
)
func TestFoundingBuyout(t *testing.T){
 for _,c:=range []struct{name string; reward,remaining,comp,replacement int64}{
  {"even",10000,1000000,5000,5000},
  {"odd atomic unit",11,1000000,6,5},
  {"near completion",10000,300,9700,300},
  {"completed",10000,0,10000,0},
  {"no rewards",0,1000,0,0},
  {"slashed balance",200,20,180,20},
 }{t.Run(c.name,func(t *testing.T){
  reward,remaining:=big.NewInt(c.reward),big.NewInt(c.remaining)
  p,err:=PlanFoundingBuyout(reward,remaining)
  if err!=nil{t.Fatal(err)}
  if p.Compensation.Int64()!=c.comp || p.ReplacementBond.Int64()!=c.replacement || p.MaximumPrincipalRelease.Cmp(p.ReplacementBond)!=0{t.Fatal("unexpected plan")}
  if new(big.Int).Add(p.Compensation,p.ReplacementBond).Cmp(reward)!=0 || p.ReplacementBond.Cmp(remaining)>0{t.Fatal("conservation or principal cap")}
  if reward.Int64()!=c.reward || remaining.Int64()!=c.remaining{t.Fatal("mutated inputs")}
 })}
 if _,err:=PlanFoundingBuyout(big.NewInt(-1),big.NewInt(1));err==nil{t.Fatal("negative reward accepted")}
 if _,err:=PlanFoundingBuyout(big.NewInt(1),big.NewInt(-1));err==nil{t.Fatal("negative principal accepted")}
}
func TestFoundingBuyoutAtomicPrecision(t *testing.T){
 reward,_:=new(big.Int).SetString("1000000000000000000000001",10)
 principal,_:=new(big.Int).SetString("999999000000000000000000",10)
 p,err:=PlanFoundingBuyout(reward,principal)
 if err!=nil{t.Fatal(err)}
 if p.ReplacementBond.String()!="500000000000000000000000" || p.Compensation.String()!="500000000000000000000001"{t.Fatal("precision loss")}
}
