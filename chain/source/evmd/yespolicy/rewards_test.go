package yespolicy

import (
 "math/big"
 "testing"
 "time"
)

func TestFeeSplitCarry(t *testing.T) {
 carry:=int64(0)
 totalT,totalV:=new(big.Int),new(big.Int)
 for _,f:=range []int64{1,1,1,1,1,99,1,1000} {
  tr,va,c,err:=FeeSplit(big.NewInt(f),carry)
  if err!=nil || new(big.Int).Add(tr,va).Int64()!=f || va.Sign()<0 {t.Fatal("invalid fee split",err)}
  totalT.Add(totalT,tr);totalV.Add(totalV,va);carry=c
 }
 if totalT.Int64()!=221 || totalV.Int64()!=884 || carry!=0 {t.Fatal("incorrect cumulative split",totalT,totalV,carry)}
 if _,_,_,err:=FeeSplit(big.NewInt(1),5);err==nil {t.Fatal("invalid carry accepted")}
}

func TestReserveRelease(t *testing.T) {
 start:=time.Unix(1800000000,0).UTC()
 starts:=[]time.Time{start}
 cap,_:=AnnualCap(1);reserve,_,_:=Allocation(cap)
 for _,elapsed:=range []int64{0,1,YearSeconds/2,YearSeconds,YearSeconds+1} {
  total,vested,err:=ReserveTotals(starts,start.Add(time.Duration(elapsed)*time.Second))
  if err!=nil || total.Cmp(reserve)!=0 {t.Fatal("wrong reserve total",err)}
  n:=elapsed;if n>YearSeconds {n=YearSeconds}
  want:=new(big.Int).Quo(new(big.Int).Mul(reserve,big.NewInt(n)),big.NewInt(YearSeconds))
  if vested.Cmp(want)!=0 {t.Fatal("wrong progressive reward")}
 }
 if _,_,err:=ReserveTotals(starts,start.Add(-time.Second));err==nil {t.Fatal("future start accepted")}
}
