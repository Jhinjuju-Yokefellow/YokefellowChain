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

func TestInfrastructureFeeSplit(t *testing.T) {
 for _, chunks := range [][]int64{{1000},{1,1,1,1,1,0,995},{3,0,1,1,995},{991,3,1,2,3}} {
  carry:=int64(0)
  totalT,totalI,totalV,total:=new(big.Int),new(big.Int),new(big.Int),new(big.Int)
  for _, n:=range chunks {
   tr,inf,val,c,err:=InfrastructureFeeSplit(big.NewInt(n),carry)
   if err!=nil||tr.Sign()<0||inf.Sign()<0||val.Sign()<0||new(big.Int).Add(new(big.Int).Add(tr,inf),val).Int64()!=n {t.Fatalf("bad split n=%d carry=%d: %v",n,carry,err)}
   totalT.Add(totalT,tr);totalI.Add(totalI,inf);totalV.Add(totalV,val);total.Add(total,big.NewInt(n));carry=c
   if totalT.Cmp(new(big.Int).Quo(total,big.NewInt(5)))!=0||totalI.Cmp(new(big.Int).Quo(new(big.Int).Add(total,big.NewInt(1)),big.NewInt(5)))!=0 {t.Fatal("cumulative rounding")}
  }
  if totalT.Int64()!=200||totalI.Int64()!=200||totalV.Int64()!=600||carry!=0 {t.Fatal("incorrect 60/20/20 split")}
 }
 for carry:=int64(0);carry<5;carry++ {
  for n:=int64(0);n<100;n++ {
   tr,inf,val,next,err:=InfrastructureFeeSplit(big.NewInt(n),carry)
   if err!=nil||next!=(carry+n)%5||tr.Sign()<0||inf.Sign()<0||val.Sign()<0||new(big.Int).Add(new(big.Int).Add(tr,inf),val).Int64()!=n {t.Fatal("conservation or carry failed")}
  }
 }
 for _, bad:=range []int64{-1,5} {if _,_,_,_,err:=InfrastructureFeeSplit(big.NewInt(1),bad);err==nil {t.Fatal("invalid carry accepted")}}
 if _,_,_,_,err:=InfrastructureFeeSplit(big.NewInt(-1),0);err==nil {t.Fatal("negative fee accepted")}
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
