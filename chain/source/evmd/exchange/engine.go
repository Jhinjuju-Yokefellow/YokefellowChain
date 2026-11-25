// Package exchange implements the deterministic native spot order book.
// All mutating calls must run in a consensus transaction cache: an error
// discards every store write, bank movement and event in that transaction.
package exchange

import (
 "encoding/binary"
 "encoding/json"
 "errors"
 "fmt"
 "math"
 "math/big"
)

const MaxMatches = 64
const MaxOpenOrders = 1000
const LegacyTakerFeeBPS = 200
const MakerFeeBPS = 20
const TakerFeeBPS = 35

// Store is backed by a Cosmos KV store. First returns the smallest key
// at or above start and strictly below end, and closes its iterator before
// returning. Keys and values returned must be independent copies.
type Store interface {
 Get([]byte) []byte
 Set([]byte, []byte)
 Delete([]byte)
 First(start,end []byte) ([]byte,[]byte)
}

type Market struct {
 ID uint64
 Base, Quote string
 Lot, Tick, MinNotional *big.Int // price base units, quote atoms per tick, minimum quote atoms
 Atomic bool // quantities are base atoms instead of legacy whole lots
}
type Order struct {
 ID, Market, Price uint64
 Remaining *big.Int // base atoms for Atomic markets, legacy lots otherwise
 Owner string
 Buy bool
 MakerGross *big.Int // cumulative received principal for exact maker fee rounding
}
type Balance struct { Available, Locked *big.Int }
type Fill struct {
 MakerID, Price uint64
 Lots *big.Int
 Maker, Taker string
 Buy bool
 Quote, Fee, MakerFee *big.Int
}
type Request struct {
 Market, Price uint64
 Lots *big.Int
 Buy, Limit bool
 MaxSpend *big.Int // total payment in atomic units, including taker fee
 MinFill *big.Int // nil means zero
}
type Result struct {
 OrderID uint64
 Filled, Posted *big.Int
 Paid, Received, Fee *big.Int
 Fills []Fill
}
type Engine struct { S Store; Treasury string; UniformFees bool }
func (e Engine) FeeRates()(uint16,uint16){if e.UniformFees{return MakerFeeBPS,TakerFeeBPS};return 0,LegacyTakerFeeBPS}
func zero() *big.Int { return new(big.Int) }
func valid(n *big.Int) bool { return n!=nil && n.Sign()>=0 && n.BitLen()<=256 }
func positive(n *big.Int) bool { return valid(n)&&n.Sign()>0 }
func clone(n *big.Int) *big.Int {return new(big.Int).Set(n)}
func add(a,b *big.Int)*big.Int{return new(big.Int).Add(a,b)}
func sub(a,b *big.Int)*big.Int{return new(big.Int).Sub(a,b)}
func mul(n *big.Int,v uint64)*big.Int{return new(big.Int).Mul(n,new(big.Int).SetUint64(v))}
func fee(n *big.Int,bps uint16)*big.Int{return new(big.Int).Quo(add(mul(n,uint64(bps)),big.NewInt(9999)),big.NewInt(10000))}
func key(prefix byte, vals ...uint64) []byte {
 b:=make([]byte,1+8*len(vals));b[0]=prefix
 for i,v:=range vals {binary.BigEndian.PutUint64(b[1+8*i:],v)}
 return b
}
func end(p []byte) []byte {
 b:=append([]byte(nil),p...)
 for i:=len(b)-1;i>=0;i--{if b[i]!=255 {b[i]++;return b[:i+1]}}
 return nil
}
func stringKey(prefix byte, a,b string) []byte {
 // Owner strings are canonical fixed-width EVM hex addresses; delimiters
 // are forbidden in both owner and denom by the native entry point.
 return []byte(fmt.Sprintf("%c%s\x00%s",prefix,a,b))
}
func read[T any](s Store,k []byte)(T,bool) {
 var v T
 raw:=s.Get(k);if raw==nil{return v,false}
 if err:=json.Unmarshal(raw,&v);err!=nil{panic("corrupt exchange state: "+err.Error())}
 return v,true
}
func write(s Store,k []byte,v any) {
 raw,err:=json.Marshal(v);if err!=nil{panic(err)}
 s.Set(k,raw)
}
func (e Engine) Market(id uint64)(Market,bool){return read[Market](e.S,key('m',id))}
// EnableAtomicYES converts existing YES quantities in place. Prices, order IDs,
 // priority keys, custody balances and account counts remain unchanged.
func (e Engine) EnableAtomicYES() error {
 scale:=new(big.Int).Exp(big.NewInt(10),big.NewInt(18),nil)
 markets:=map[uint64]Market{}
 for start:=[]byte{'m'};; {
  k,v:=e.S.First(start,[]byte{'n'});if v==nil{break}
  var m Market;if err:=json.Unmarshal(v,&m);err!=nil{return err}
  if m.Base=="fellow" && !m.Atomic {
   if m.Lot.Cmp(scale)!=0{return errors.New("unexpected YES price denomination")}
   markets[m.ID]=m
  }
  start=append(append([]byte(nil),k...),0)
 }
 // First validate each affected order before changing state.
 for start:=[]byte{'o'};; {
  k,v:=e.S.First(start,[]byte{'p'});if v==nil{break}
  var o Order;if err:=json.Unmarshal(v,&o);err!=nil{return err}
  if m,ok:=markets[o.Market];ok{
   if !positive(o.Remaining)||!positive(new(big.Int).Mul(o.Remaining,m.Lot)){return errors.New("invalid YES order quantity during migration")}
  }
  start=append(append([]byte(nil),k...),0)
 }
 for start:=[]byte{'o'};; {
  k,v:=e.S.First(start,[]byte{'p'});if v==nil{break}
  var o Order;if err:=json.Unmarshal(v,&o);err!=nil{return err}
  if m,ok:=markets[o.Market];ok{
   o.Remaining=new(big.Int).Mul(o.Remaining,m.Lot)
   write(e.S,k,o)
  }
  start=append(append([]byte(nil),k...),0)
 }
 // Deterministic market key order, not Go map iteration.
 for start:=[]byte{'m'};; {
  k,v:=e.S.First(start,[]byte{'n'});if v==nil{break}
  var m Market;if err:=json.Unmarshal(v,&m);err!=nil{return err}
  if _,ok:=markets[m.ID];ok{m.Atomic=true;write(e.S,k,m)}
  start=append(append([]byte(nil),k...),0)
 }
 return nil
}
func (e Engine) CreateMarket(m Market) error {
 if m.ID==0||m.Base==""||m.Quote==""||m.Base==m.Quote||!positive(m.Lot)||!positive(m.Tick)||!positive(m.MinNotional){return errors.New("invalid market")}
 if _,ok:=e.Market(m.ID);ok{return errors.New("market already exists")}
 pair:=stringKey('p',m.Base,m.Quote); reverse:=stringKey('p',m.Quote,m.Base)
 if e.S.Get(pair)!=nil||e.S.Get(reverse)!=nil{return errors.New("pair already exists")}
 write(e.S,key('m',m.ID),m);write(e.S,pair,m.ID);return nil
}
func (e Engine) Balance(owner,denom string) Balance {
 b,ok:=read[Balance](e.S,stringKey('b',owner,denom))
 if !ok{return Balance{zero(),zero()}}
 return b
}
func (e Engine) change(owner,denom string,a,l *big.Int) error {
 b:=e.Balance(owner,denom);b.Available=add(b.Available,a);b.Locked=add(b.Locked,l)
 if !valid(b.Available)||!valid(b.Locked){return errors.New("insufficient balance or overflow")}
 k:=stringKey('b',owner,denom)
 if b.Available.Sign()==0&&b.Locked.Sign()==0{e.S.Delete(k)}else{write(e.S,k,b)}
 return nil
}
// Credit and Debit are ONLY called by the custody adapter after/before bank
// transfers. They are not exposed as unauthenticated trading methods.
func (e Engine) Credit(owner,denom string,n *big.Int) error {
 if !positive(n){return errors.New("invalid deposit")};return e.change(owner,denom,n,zero())
}
func (e Engine) Debit(owner,denom string,n *big.Int) error {
 if !positive(n){return errors.New("invalid withdrawal")};return e.change(owner,denom,new(big.Int).Neg(n),zero())
}
func (e Engine) Order(id uint64)(Order,bool){return read[Order](e.S,key('o',id))}
func sidePrefix(m uint64,buy bool)[]byte{
 s:=uint64(0);if buy{s=1};return key('q',m,s)
}
func bookKey(o Order)[]byte{
 p:=o.Price;if o.Buy{p=math.MaxUint64-p}
 k:=sidePrefix(o.Market,o.Buy)
 return append(k,key(0,p,o.ID)[1:]...)
}
func (e Engine) Best(m uint64,buy bool)(Order,bool){
 p:=sidePrefix(m,buy);_,raw:=e.S.First(p,end(p))
 if raw==nil{return Order{},false}
 id:=binary.BigEndian.Uint64(raw)
 o,ok:=e.Order(id);if !ok{panic("missing indexed order")};return o,true
}
// Book returns a bounded page of live orders in exact execution priority.
// after is the previous order's price and ID, not an offset or history scan.
func (e Engine) Book(m uint64,buy bool,afterPrice,afterID uint64,limit uint64) []Order {
 if limit>100{limit=100}
 p:=sidePrefix(m,buy);start:=p
 if afterID!=0{start=append(bookKey(Order{Market:m,Buy:buy,Price:afterPrice,ID:afterID}),0)}
 out:=make([]Order,0,limit)
 for uint64(len(out))<limit{
  k,v:=e.S.First(start,end(p));if v==nil{break}
  o,ok:=e.Order(binary.BigEndian.Uint64(v));if !ok{panic("missing indexed order")}
  out=append(out,o);start=append(append([]byte(nil),k...),0)
 }
 return out
}
func (e Engine) count(owner string) uint64 {n,_:=read[uint64](e.S,stringKey('c',owner,""));return n}
func (e Engine) remove(o Order){
 e.S.Delete(key('o',o.ID));e.S.Delete(bookKey(o))
 n:=e.count(o.Owner);if n==0{panic("corrupt order count")}
 if n==1{e.S.Delete(stringKey('c',o.Owner,""))}else{write(e.S,stringKey('c',o.Owner,""),n-1)}
}
func minBig(a,b *big.Int)*big.Int{if a.Cmp(b)<0{return clone(a)};return clone(b)}
func quoteFor(m Market,price uint64,qty *big.Int)*big.Int{
 value:=new(big.Int).Mul(mul(m.Tick,price),qty)
 if !m.Atomic{return value}
 // A bank quote coin cannot settle below one atomic quote unit. Round
 // the remaining order's liability up; incremental fills use its difference.
 return new(big.Int).Quo(add(value,sub(m.Lot,big.NewInt(1))),m.Lot)
}
func baseFor(m Market,qty *big.Int)*big.Int{
 if m.Atomic{return clone(qty)}
 return new(big.Int).Mul(m.Lot,qty)
}
func payment(m Market,buy bool,price uint64,qty *big.Int)(string,*big.Int) {
 if buy{return m.Quote,quoteFor(m,price,qty)}
 return m.Base,baseFor(m,qty)
}
func fillPayment(m Market,maker Order,qty *big.Int)(base,quote *big.Int){
 base=baseFor(m,qty)
 quote=sub(quoteFor(m,maker.Price,maker.Remaining),quoteFor(m,maker.Price,sub(maker.Remaining,qty)))
 return
}
func validNotional(m Market,price uint64,qty *big.Int)bool{
 raw:=new(big.Int).Mul(mul(m.Tick,price),qty)
 minimum:=clone(m.MinNotional)
 if m.Atomic{minimum.Mul(minimum,m.Lot)}
 return raw.Cmp(minimum)>=0 && positive(quoteFor(m,price,qty))
}
func (e Engine) Cancel(owner string,id uint64)error{
 o,ok:=e.Order(id);if !ok||o.Owner!=owner{return errors.New("order not owned by caller")}
 m,ok:=e.Market(o.Market);if !ok{panic("missing market")}
 denom,n:=payment(m,o.Buy,o.Price,o.Remaining)
 if err:=e.change(owner,denom,n,new(big.Int).Neg(n));err!=nil{return err}
 e.remove(o);return nil
}
func crosses(buy bool,limit,price uint64)bool{if buy{return price<=limit};return price>=limit}
func (e Engine) Submit(owner string,r Request)(Result,error){
 out:=Result{Filled:zero(),Posted:zero(),Paid:zero(),Received:zero(),Fee:zero()}
 m,ok:=e.Market(r.Market)
 if r.MinFill==nil{r.MinFill=zero()}
 if !ok||owner==""||e.Treasury==""||r.Price==0||!positive(r.Lots)||!valid(r.MinFill)||r.MinFill.Cmp(r.Lots)>0||!positive(r.MaxSpend){return out,errors.New("invalid order")}
 if r.Limit&&r.MinFill.Sign()!=0{return out,errors.New("min fill only applies to immediate orders")}
 if !validNotional(m,r.Price,r.Lots)||!positive(baseFor(m,r.Lots)){return out,errors.New("invalid order size or minimum notional")}
 payDenom:=m.Base;receiveDenom:=m.Quote
 if r.Buy{payDenom=m.Quote;receiveDenom=m.Base}
 makerBPS,takerBPS:=e.FeeRates()
 grossPaid:=zero()
 for out.Filled.Cmp(r.Lots)<0&&len(out.Fills)<MaxMatches{
  maker,found:=e.Best(r.Market,!r.Buy)
  if !found||!crosses(r.Buy,r.Price,maker.Price){break}
  if maker.Owner==owner{return out,errors.New("self trade prevented; cancel resting order first")}
  lots:=minBig(sub(r.Lots,out.Filled),maker.Remaining)
  available:=e.Balance(owner,payDenom).Available
  cost:=func(n *big.Int)*big.Int{
   base,quote:=fillPayment(m,maker,n)
   p:=base;if r.Buy{p=quote}
   return add(p,sub(fee(add(grossPaid,p),takerBPS),out.Fee))
  }
  affordable:=func(n *big.Int)bool{
   c:=cost(n);return c.Cmp(available)<=0&&add(out.Paid,c).Cmp(r.MaxSpend)<=0
  }
  if !affordable(lots){
   if r.Limit{return out,errors.New("insufficient limit-order funding")}
   lo,hi:=zero(),clone(lots)
   for lo.Cmp(hi)<0{
    mid:=new(big.Int).Rsh(add(add(lo,hi),big.NewInt(1)),1)
    if affordable(mid){lo=mid}else{hi=sub(mid,big.NewInt(1))}
   }
   lots=lo;if lots.Sign()==0{break}
  }
  base,quote:=fillPayment(m,maker,lots)
  // No free fills. The quote delta may be zero for a sub-quote-atom
  // partial fill; increase quantity or wait for a larger incoming order.
  if !positive(base)||!positive(quote){
   if r.Limit||out.Filled.Sign()==0{return out,errors.New("fill below atomic quote settlement precision")}
   break
  }
  p,receive:=base,quote;if r.Buy{p,receive=quote,base}
  nextGross:=add(grossPaid,p);newFee:=fee(nextGross,takerBPS);deltaFee:=sub(newFee,out.Fee)
  debit:=add(p,deltaFee)
  if err:=e.change(owner,payDenom,new(big.Int).Neg(debit),zero());err!=nil{return out,err}
  // Maker fee is deducted from the received asset; existing collateral is unchanged.
  if maker.MakerGross==nil{maker.MakerGross=zero()}
  nextMakerGross:=add(maker.MakerGross,p)
  makerFee:=sub(fee(nextMakerGross,makerBPS),fee(maker.MakerGross,makerBPS))
  maker.MakerGross=nextMakerGross
  if err:=e.change(maker.Owner,payDenom,sub(p,makerFee),zero());err!=nil{return out,err}
  if err:=e.change(maker.Owner,receiveDenom,zero(),new(big.Int).Neg(receive));err!=nil{return out,err}
  if err:=e.change(owner,receiveDenom,receive,zero());err!=nil{return out,err}
  totalFee:=add(deltaFee,makerFee)
  if totalFee.Sign()>0{if err:=e.change(e.Treasury,payDenom,totalFee,zero());err!=nil{return out,err}}
  maker.Remaining=sub(maker.Remaining,lots)
  if maker.Remaining.Sign()==0{e.remove(maker)}else{write(e.S,key('o',maker.ID),maker)}
  out.Filled=add(out.Filled,lots);out.Paid=add(out.Paid,debit);out.Received=add(out.Received,receive);out.Fee=newFee;grossPaid=nextGross
  out.Fills=append(out.Fills,Fill{MakerID:maker.ID,Maker:maker.Owner,Taker:owner,Buy:r.Buy,Price:maker.Price,Lots:lots,Quote:quote,Fee:deltaFee,MakerFee:makerFee})
 }
 remaining:=sub(r.Lots,out.Filled)
 if r.Limit&&remaining.Sign()>0{
  if best,ok:=e.Best(r.Market,!r.Buy);ok&&crosses(r.Buy,r.Price,best.Price){return out,errors.New("matching work limit; submit a smaller order")}
  if e.count(owner)>=MaxOpenOrders{return out,errors.New("open order limit")}
  denom,reserve:=payment(m,r.Buy,r.Price,remaining)
  if !positive(reserve)||add(out.Paid,reserve).Cmp(r.MaxSpend)>0{return out,errors.New("insufficient collateral budget")}
  if err:=e.change(owner,denom,new(big.Int).Neg(reserve),reserve);err!=nil{return out,err}
  seq,_:=read[uint64](e.S,key('s'));if seq==math.MaxUint64{return out,errors.New("order sequence exhausted")}
  seq++;o:=Order{ID:seq,Market:r.Market,Price:r.Price,Remaining:remaining,Owner:owner,Buy:r.Buy}
  write(e.S,key('s'),seq);write(e.S,key('o',seq),o);e.S.Set(bookKey(o),key(0,seq)[1:])
  write(e.S,stringKey('c',owner,""),e.count(owner)+1)
  out.OrderID=seq;out.Posted=remaining
 }
 if out.Filled.Cmp(r.MinFill)<0||(!r.Limit&&out.Filled.Sign()==0){return out,errors.New("insufficient executable liquidity")}
 return out,nil
}
