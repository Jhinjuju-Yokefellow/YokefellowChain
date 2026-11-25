package exchange

import (
 "bytes"
 "math/big"
 "testing"
)

type memory map[string][]byte
func (s memory)Get(k []byte)[]byte{return s[string(k)]}
func (s memory)Set(k,v []byte){s[string(k)]=append([]byte(nil),v...)}
func (s memory)Delete(k []byte){delete(s,string(k))}
func (s memory)First(start,end []byte)([]byte,[]byte){
 var best []byte
 for k:=range s{b:=[]byte(k);if bytes.Compare(b,start)>=0&&(end==nil||bytes.Compare(b,end)<0)&&(best==nil||bytes.Compare(b,best)<0){best=b}}
 if best==nil{return nil,nil};return best,s[string(best)]
}
func n(x int64)*big.Int{return big.NewInt(x)}
func must(t *testing.T,err error){t.Helper();if err!=nil{t.Fatal(err)}}
func fixture(t *testing.T)Engine{
 e:=Engine{S:memory{},Treasury:"fee"}
 must(t,e.CreateMarket(Market{ID:1,Base:"yes",Quote:"usd",Lot:n(100),Tick:n(1),MinNotional:n(1)}))
 for _,a:=range []string{"a","b","c","d"}{must(t,e.Credit(a,"yes",n(100000)));must(t,e.Credit(a,"usd",n(100000)))}
 return e
}
func submit(t *testing.T,e Engine,a string,buy,limit bool,price,lots uint64,budget int64)Result{
 t.Helper();r,err:=e.Submit(a,Request{Market:1,Buy:buy,Limit:limit,Price:price,Lots:new(big.Int).SetUint64(lots),MaxSpend:n(budget)});must(t,err);return r
}
func eq(t *testing.T,n *big.Int,want int64){t.Helper();if n.Cmp(big.NewInt(want))!=0{t.Fatalf("got %s want %d",n,want)}}
func TestPriceTimeAndConservation(t *testing.T){
 e:=fixture(t)
 expensive:=submit(t,e,"a",false,true,12,100,10000)
 first:=submit(t,e,"b",false,true,10,25,2500)
 second:=submit(t,e,"c",false,true,10,50,5000)
 r:=submit(t,e,"d",true,false,12,100,2000)
 if r.Filled.Cmp(n(100))!=0||len(r.Fills)!=3||r.Fills[0].MakerID!=first.OrderID||r.Fills[1].MakerID!=second.OrderID||r.Fills[2].MakerID!=expensive.OrderID{t.Fatalf("wrong match: %+v",r)}
 eq(t,r.Paid,1071);eq(t,r.Fee,21);eq(t,r.Received,10000)
 eq(t,e.Balance("fee","usd").Available,21)
 eq(t,e.Balance("a","yes").Locked,7500)
 must(t,e.Cancel("a",expensive.OrderID));eq(t,e.Balance("a","yes").Locked,0)
 for _,denom:=range []string{"yes","usd"}{
  total:=zero();for _,a:=range []string{"a","b","c","d","fee"}{b:=e.Balance(a,denom);total.Add(total,add(b.Available,b.Locked))}
  eq(t,total,400000)
 }
}
func TestLimitCrossesThenPostsAndSellFee(t *testing.T){
 e:=fixture(t)
 b:=submit(t,e,"a",true,true,12,5,60)
 r:=submit(t,e,"b",false,true,10,10,1010)
 if r.Filled.Cmp(n(5))!=0||r.Posted.Cmp(n(5))!=0||r.Fills[0].MakerID!=b.OrderID{t.Fatalf("wrong result %+v",r)}
 eq(t,r.Paid,510);eq(t,r.Received,60);eq(t,e.Balance("fee","yes").Available,10)
 eq(t,e.Balance("b","yes").Locked,500)
}
func TestMarketBudgetAndCancelAuthorization(t *testing.T){
 e:=fixture(t);a:=submit(t,e,"a",false,true,10,100,10000)
 r:=submit(t,e,"b",true,false,10,100,102)
 if r.Filled.Cmp(n(10))!=0||r.Posted.Cmp(n(0))!=0{t.Fatalf("wrong budget fill %+v",r)}
 eq(t,r.Paid,102)
 if e.Cancel("b",a.OrderID)==nil{t.Fatal("unauthorized cancel")}
 must(t,e.Cancel("a",a.OrderID))
}
func TestBidPriceTime(t *testing.T){
 e:=fixture(t);submit(t,e,"a",true,true,9,10,90);b:=submit(t,e,"b",true,true,10,10,100);c:=submit(t,e,"c",true,true,10,10,100)
 r:=submit(t,e,"d",false,false,9,21,2200)
 if len(r.Fills)!=3||r.Fills[0].MakerID!=b.OrderID||r.Fills[1].MakerID!=c.OrderID{t.Fatal("wrong bid priority")}
}
func TestSelfTrade(t *testing.T){
 e:=fixture(t);submit(t,e,"a",true,true,10,10,100)
 if _,err:=e.Submit("a",Request{Market:1,Price:10,Lots:n(1),MaxSpend:n(102)});err==nil{t.Fatal("self trade accepted")}
}

func TestAtomicYESMigrationAndFractionalFill(t *testing.T){
 e:=Engine{S:memory{},Treasury:"fee"}
 unit:=new(big.Int).Exp(n(10),n(18),nil)
 must(t,e.CreateMarket(Market{ID:1,Base:"fellow",Quote:"tusd",Lot:unit,Tick:n(1),MinNotional:n(1)}))
 must(t,e.Credit("a","fellow",new(big.Int).Mul(unit,n(100))))
 must(t,e.Credit("b","tusd",n(100000000)))
 must(t,e.Credit("c","tusd",n(100000000)))
 ask,err:=e.Submit("a",Request{Market:1,Price:1000000,Lots:n(100),Limit:true,MaxSpend:new(big.Int).Mul(unit,n(100))});must(t,err)
 bid,err:=e.Submit("c",Request{Market:1,Price:500000,Lots:n(2),Buy:true,Limit:true,MaxSpend:n(1000000)});must(t,err)
 must(t,e.EnableAtomicYES())
 must(t,e.EnableAtomicYES()) // idempotent at the engine boundary
 old,_:=e.Order(ask.OrderID);if old.Remaining.Cmp(new(big.Int).Mul(unit,n(100)))!=0{t.Fatal("quantity changed")}
 oldBid,_:=e.Order(bid.OrderID);if oldBid.Remaining.Cmp(new(big.Int).Mul(unit,n(2)))!=0{t.Fatal("bid quantity changed")}
 eq(t,e.Balance("c","tusd").Locked,1000000)
 if e.Balance("a","fellow").Locked.Cmp(old.Remaining)!=0{t.Fatal("custody changed")}
 // Nonintegral YES and the eighteenth decimal are both retained.
 quantity:=add(new(big.Int).Quo(unit,n(2)),n(1))
 r,err:=e.Submit("b",Request{Market:1,Price:1000000,Lots:quantity,Buy:true,MaxSpend:n(600000),MinFill:quantity});must(t,err)
 if r.Filled.Cmp(quantity)!=0||r.Received.Cmp(quantity)!=0{t.Fatal("lost atomic precision")}
 eq(t,r.Paid,510000)
 must(t,e.Cancel("a",ask.OrderID))
 must(t,e.Cancel("c",bid.OrderID))
 eq(t,e.Balance("a","fellow").Locked,0);eq(t,e.Balance("c","tusd").Locked,0)
 total:=add(e.Balance("a","fellow").Available,e.Balance("b","fellow").Available)
 if total.Cmp(new(big.Int).Mul(unit,n(100)))!=0{t.Fatal("YES conservation")}
 quote:=zero();for _,a:=range []string{"a","b","c","fee"}{b:=e.Balance(a,"tusd");quote.Add(quote,add(b.Available,b.Locked))}
 eq(t,quote,200000000)
}
func TestAtomicBidRoundingAndNoFreeFill(t *testing.T){
 e:=Engine{S:memory{},Treasury:"fee"}
 unit:=new(big.Int).Exp(n(10),n(18),nil)
 must(t,e.CreateMarket(Market{ID:1,Base:"fellow",Quote:"tusd",Lot:unit,Tick:n(1),MinNotional:n(1),Atomic:true}))
 must(t,e.Credit("a","tusd",n(1000000)))
 must(t,e.Credit("b","fellow",new(big.Int).Mul(unit,n(2))))
 qty:=add(unit,n(1))
 bid,err:=e.Submit("a",Request{Market:1,Price:333333,Lots:qty,Buy:true,Limit:true,MaxSpend:n(333334)});must(t,err)
 eq(t,e.Balance("a","tusd").Locked,333334)
 half:=new(big.Int).Quo(unit,n(2))
 r,err:=e.Submit("b",Request{Market:1,Price:333333,Lots:half,MaxSpend:unit,MinFill:half});must(t,err)
 eq(t,r.Received,166667)
 // At most one quote atom of rounding per fill; cancellation frees exact remainder.
 must(t,e.Cancel("a",bid.OrderID));eq(t,e.Balance("a","tusd").Locked,0)
 eq(t,e.Balance("a","tusd").Available,833333)
 // A tiny order can use an atomic quantity but cannot bypass the quote minimum.
 if _,err:=e.Submit("b",Request{Market:1,Price:333333,Lots:n(1),MaxSpend:n(2)});err==nil{t.Fatal("sub-quote-atom order accepted")}
}

// Fresh-genesis fee policy. Old fixtures deliberately retain old behavior.
func TestUniformFeesAndMakerRounding(t *testing.T){
 e:=fixture(t);e.UniformFees=true
 ask:=submit(t,e,"a",false,true,100,100,10000)
 r:=submit(t,e,"b",true,false,100,30,4000)
 eq(t,r.Paid,3011);eq(t,r.Fee,11);eq(t,r.Fills[0].MakerFee,6)
 r=submit(t,e,"c",true,false,100,70,8000)
 eq(t,r.Paid,7025);eq(t,r.Fee,25);eq(t,r.Fills[0].MakerFee,14)
 if _,ok:=e.Order(ask.OrderID);ok{t.Fatal("filled order remains")}
 eq(t,e.Balance("a","usd").Available,109980)
 eq(t,e.Balance("fee","usd").Available,56)
 bid:=submit(t,e,"a",true,true,100,100,10000)
 r=submit(t,e,"b",false,false,100,100,10100)
 eq(t,r.Paid,10035);eq(t,r.Received,10000);eq(t,r.Fee,35)
 eq(t,r.Fills[0].MakerFee,20);eq(t,e.Balance("fee","yes").Available,55)
 if _,ok:=e.Order(bid.OrderID);ok{t.Fatal("filled bid remains")}
 for _,denom:=range []string{"yes","usd"}{
  total:=zero();for _,a:=range []string{"a","b","c","d","fee"}{b:=e.Balance(a,denom);total.Add(total,add(b.Available,b.Locked))}
  eq(t,total,400000)
 }
}
func TestUniformMakerFeeCumulativeAcrossTinyFills(t *testing.T){
 e:=fixture(t);e.UniformFees=true
 submit(t,e,"a",false,true,1,100,10000)
 for i:=0;i<10;i++{submit(t,e,"b",true,false,1,10,11)}
 // 0.2% on 100 gross rounds to a single atom, not ten.
 eq(t,e.Balance("a","usd").Available,100099)
 eq(t,e.Balance("fee","usd").Available,11)
}
