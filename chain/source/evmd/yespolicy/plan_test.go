package yespolicy

import (
 "math/big"
 "testing"
 "time"
)

func TestAnnualPlanGenesisCreditAndReplay(t *testing.T) {
 start := time.Unix(1800000000,0)
 credit := new(big.Int).Mul(big.NewInt(4000),big.NewInt(1000000000000000000))
 p, err := Plan(start,start,0,credit)
 if err != nil { t.Fatal(err) }
 cap, _ := AnnualCap(1)
 r, tr, _ := Allocation(cap)
 if p.Reserve.Cmp(r)!=0 || p.Treasury.Cmp(tr.Sub(tr,credit))!=0 || new(big.Int).Add(p.Mint,credit).Cmp(cap)!=0 { t.Fatal("first-year allocation mismatch") }
 if _,err=Plan(start,start,1,credit); err==nil { t.Fatal("replay accepted") }
 if _,err=Plan(start,start.Add(-time.Second),0,credit); err==nil { t.Fatal("early mint accepted") }
 p,err=Plan(start,start.Add(2*time.Duration(YearSeconds)*time.Second),1,credit)
 if err!=nil || p.Through!=3 { t.Fatal("catchup failed",err) }
 cap2,_:=AnnualCap(2); cap3,_:=AnnualCap(3)
 if p.Mint.Cmp(new(big.Int).Add(cap2,cap3))!=0 { t.Fatal("catchup amount") }
 p,err=Plan(start,start.Add(24*time.Duration(YearSeconds)*time.Second),0,credit)
 if err!=nil || new(big.Int).Add(p.Mint,credit).String()!=MaxSupplyFellows { t.Fatal("lifetime cap",err) }
 if _,err=Plan(start,start.Add(24*time.Duration(YearSeconds)*time.Second),23,credit);err==nil { t.Fatal("mint after completion") }
}
