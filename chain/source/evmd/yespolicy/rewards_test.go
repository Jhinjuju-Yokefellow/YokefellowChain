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

// Empty blocks have no transaction fee but must still accrue the scheduled
// issuance reserve. Sampling the same hour at different block intervals must
// release precisely the same cumulative amount.
func TestEmptyBlockReserveIndependentOfBlockFrequency(t *testing.T) {
 start:=time.Unix(1800000000,0).UTC()
 var expected *big.Int
 for _,interval:=range []int64{1,2,3,5,10,30} {
  paid:=new(big.Int)
  for elapsed:=interval;elapsed<=3600;elapsed+=interval {
   treasury,fees,carry,err:=FeeSplit(new(big.Int),0)
   if err!=nil || treasury.Sign()!=0 || fees.Sign()!=0 || carry!=0 {t.Fatal("empty block cannot generate fees")}
   _,vested,err:=ReserveTotals([]time.Time{start},start.Add(time.Duration(elapsed)*time.Second))
   if err!=nil {t.Fatal(err)}
   delta:=new(big.Int).Sub(vested,paid)
   if delta.Sign()<=0 {t.Fatal("empty block failed to accrue reserve")}
   paid.Add(paid,delta)
  }
  if expected==nil {expected=new(big.Int).Set(paid)}
  if paid.Cmp(expected)!=0 {t.Fatalf("block interval %d changed issuance reward",interval)}
 }
}

func TestFeeCarrySurvivesEmptyBlocks(t *testing.T) {
 treasury,fees,carry,err:=FeeSplit(big.NewInt(4),0)
 if err!=nil||treasury.Sign()!=0||fees.Int64()!=4||carry!=4 {t.Fatal("initial split")}
 treasury,fees,carry,err=FeeSplit(new(big.Int),carry)
 if err!=nil||treasury.Sign()!=0||fees.Sign()!=0||carry!=4 {t.Fatal("empty block lost carry")}
 treasury,fees,carry,err=FeeSplit(big.NewInt(1),carry)
 if err!=nil||treasury.Int64()!=1||fees.Sign()!=0||carry!=0 {t.Fatal("cumulative fee split")}
}
