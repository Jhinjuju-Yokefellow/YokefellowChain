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
 t.Helper();r,err:=e.Submit(a,Request{Market:1,Buy:buy,Limit:limit,Price:price,Lots:lots,MaxSpend:n(budget)});must(t,err);return r
}
func eq(t *testing.T,n *big.Int,want int64){t.Helper();if n.Cmp(big.NewInt(want))!=0{t.Fatalf("got %s want %d",n,want)}}
func TestPriceTimeAndConservation(t *testing.T){
 e:=fixture(t)
 expensive:=submit(t,e,"a",false,true,12,100,10000)
 first:=submit(t,e,"b",false,true,10,25,2500)
 second:=submit(t,e,"c",false,true,10,50,5000)
 r:=submit(t,e,"d",true,false,12,100,2000)
 if r.Filled!=100||len(r.Fills)!=3||r.Fills[0].MakerID!=first.OrderID||r.Fills[1].MakerID!=second.OrderID||r.Fills[2].MakerID!=expensive.OrderID{t.Fatalf("wrong match: %+v",r)}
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
 if r.Filled!=5||r.Posted!=5||r.Fills[0].MakerID!=b.OrderID{t.Fatalf("wrong result %+v",r)}
 eq(t,r.Paid,510);eq(t,r.Received,60);eq(t,e.Balance("fee","yes").Available,10)
 eq(t,e.Balance("b","yes").Locked,500)
}
func TestMarketBudgetAndCancelAuthorization(t *testing.T){
 e:=fixture(t);a:=submit(t,e,"a",false,true,10,100,10000)
 r:=submit(t,e,"b",true,false,10,100,102)
 if r.Filled!=10||r.Posted!=0{t.Fatalf("wrong budget fill %+v",r)}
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
 if _,err:=e.Submit("a",Request{Market:1,Price:10,Lots:1,MaxSpend:n(102)});err==nil{t.Fatal("self trade accepted")}
}
