package evmd

import (
 "encoding/json"
 "fmt"
 "math/big"
 "strings"

 sdkmath "cosmossdk.io/math"
 sdk "github.com/cosmos/cosmos-sdk/types"
 storetypes "github.com/cosmos/cosmos-sdk/store/v2/types"
 authtypes "github.com/cosmos/cosmos-sdk/x/auth/types"
 cmn "github.com/cosmos/evm/precompiles/common"
 "github.com/cosmos/evm/evmd/exchange"
 "github.com/ethereum/go-ethereum/accounts/abi"
 "github.com/ethereum/go-ethereum/common"
 ethtypes "github.com/ethereum/go-ethereum/core/types"
 "github.com/ethereum/go-ethereum/core/vm"
)

const exchangeStoreKey = "yokefellow_exchange"
const exchangeModule = "yokefellow_exchange"
const exchangeGenesisKey = "yokefellow_exchange"
var exchangeAddress = common.HexToAddress("0x0000000000000000000000000000000000000900")
var exchangeConfigKey = []byte("config")
// Non-genesis state enables this only via the approved release upgrade.
var exchangePublicQueriesKey = []byte("public_queries_v1")
var exchangeAtomicYESKey = []byte("atomic_yes_v1")
var exchangeUniformFeesKey = []byte("uniform_fees_v2")
var exchangeAssetPrefix = []byte("asset/")

// The engine owns a dedicated consensus KV store. No offchain service can
// mutate an order, change its position, or select a counterparty.
type exchangeStore struct { ctx sdk.Context; key *storetypes.KVStoreKey }
func (s exchangeStore) Get(k []byte)[]byte{return s.ctx.KVStore(s.key).Get(append([]byte("book/"),k...))}
func (s exchangeStore) Set(k,v []byte){s.ctx.KVStore(s.key).Set(append([]byte("book/"),k...),v)}
func (s exchangeStore) Delete(k []byte){s.ctx.KVStore(s.key).Delete(append([]byte("book/"),k...))}
func (s exchangeStore) First(start,end []byte)([]byte,[]byte){
 prefix:=[]byte("book/")
 it:=s.ctx.KVStore(s.key).Iterator(append(append([]byte(nil),prefix...),start...),append(append([]byte(nil),prefix...),end...))
 defer it.Close()
 if !it.Valid(){return nil,nil}
 return append([]byte(nil),it.Key()[len(prefix):]...),append([]byte(nil),it.Value()...)
}
type exchangeConfig struct { Authority string `json:"authority"`; Treasury string `json:"treasury"` }
type exchangeGenesisEntry struct { Key, Value []byte }
type exchangeGenesis struct { Config exchangeConfig; Entries []exchangeGenesisEntry }
func (app *EVMD) exchangeEngine(ctx sdk.Context)(exchange.Engine,exchangeConfig,error){
 var cfg exchangeConfig
 raw:=ctx.KVStore(app.keys[exchangeStoreKey]).Get(exchangeConfigKey)
 if raw==nil{return exchange.Engine{},cfg,fmt.Errorf("exchange not enabled in genesis")}
 if err:=json.Unmarshal(raw,&cfg);err!=nil{return exchange.Engine{},cfg,err}
 return exchange.Engine{S:exchangeStore{ctx,app.keys[exchangeStoreKey]},Treasury:cfg.Treasury,UniformFees:ctx.KVStore(app.keys[exchangeStoreKey]).Has(exchangeUniformFeesKey)},cfg,nil
}
func (app *EVMD) initExchange(ctx sdk.Context,raw json.RawMessage)error{
 if len(raw)==0{return nil}
 var g exchangeGenesis
 if err:=json.Unmarshal(raw,&g);err!=nil{return err}
 for _,a:=range []*string{&g.Config.Authority,&g.Config.Treasury}{
  var addr common.Address
  if common.IsHexAddress(*a){addr=common.HexToAddress(*a)}else{
   bz,err:=app.AccountKeeper.AddressCodec().StringToBytes(*a);if err!=nil||len(bz)!=20{return fmt.Errorf("invalid exchange account")};addr=common.BytesToAddress(bz)
  }
  if addr==(common.Address{})||app.BankKeeper.BlockedAddr(sdk.AccAddress(addr.Bytes())){return fmt.Errorf("invalid exchange authority or treasury")}
  *a=addr.Hex()
 }
 // Initial genesis must have no custody state. Full state exports are
 // deliberately not supported until audited reconstruction is implemented.
 if len(g.Entries)!=0{return fmt.Errorf("exchange state import not supported")}
 if len(app.BankKeeper.GetAllBalances(ctx,authtypes.NewModuleAddress(exchangeModule)))!=0{return fmt.Errorf("nonempty initial exchange custody")}
 cfg,err:=json.Marshal(g.Config);if err!=nil{return err}
 store:=ctx.KVStore(app.keys[exchangeStoreKey])
 store.Set(exchangeConfigKey,cfg)
 // New chains created from this release already include the corrected behavior.
 store.Set(exchangePublicQueriesKey,[]byte{1})
 store.Set(exchangeAtomicYESKey,[]byte{1})
 store.Set(exchangeUniformFeesKey,[]byte{1})
 return nil
}
func (app *EVMD) exportExchange(ctx sdk.Context,g GenesisState,modules []string)error{
 store:=ctx.KVStore(app.keys[exchangeStoreKey])
 raw:=store.Get(exchangeConfigKey);if raw==nil{return nil}
 if len(modules)!=0{return fmt.Errorf("exchange requires full genesis export")}
 it:=store.Iterator([]byte("book/"),[]byte("book0"));defer it.Close()
 if it.Valid(){return fmt.Errorf("active exchange state export not yet supported; refusing lossy export")}
 var cfg exchangeConfig
 if err:=json.Unmarshal(raw,&cfg);err!=nil{return err}
 bz,err:=json.Marshal(exchangeGenesis{Config:cfg});if err!=nil{return err};g[exchangeGenesisKey]=bz;return nil
}
type exchangePrecompile struct { cmn.Precompile; abi.ABI; app *EVMD }
var _ vm.PrecompiledContract = (*exchangePrecompile)(nil)
func (app *EVMD) newExchangePrecompile()*exchangePrecompile{
 api,err:=abi.JSON(strings.NewReader(exchangeABI));if err!=nil{panic(err)}
 return &exchangePrecompile{Precompile:cmn.Precompile{
  ContractAddress:exchangeAddress,
  KvGasConfig:storetypes.KVGasConfig(),
  TransientKVGasConfig:storetypes.TransientGasConfig(),
  BalanceHandlerFactory:cmn.NewBalanceHandlerFactory(app.BankKeeper),
 },ABI:api,app:app}
}
func (p *exchangePrecompile) Name() string { return "yokefellow_exchange" }
func (p *exchangePrecompile) RequiredGas(input []byte)uint64{return 5000+uint64(len(input))*16}
func (p *exchangePrecompile) Run(evm *vm.EVM,c *vm.Contract,readonly bool)([]byte,error){
 return p.RunNativeAction(evm,c,func(ctx sdk.Context)([]byte,error){
  if c.Value().Sign()!=0{return nil,fmt.Errorf("use deposit; no call value")}
  m,a,err:=cmn.SetupABI(p.ABI,c,readonly,func(m *abi.Method)bool{return m.StateMutability!="view"&&m.StateMutability!="pure"})
  if err!=nil{return nil,err}
  if len(c.Input)>4096{return nil,fmt.Errorf("exchange calldata too large")}
  e,cfg,err:=p.app.exchangeEngine(ctx);if err!=nil{return nil,err}
  owner:=c.Caller().Hex();addr:=sdk.AccAddress(c.Caller().Bytes())
  store:=ctx.KVStore(p.app.keys[exchangeStoreKey])
  // Preserve the old rule until governance activates the release. Public views
  // then accept unsigned callers; every state-changing method still checks them.
  publicView:=store.Has(exchangePublicQueriesKey)&&(m.StateMutability=="view"||m.StateMutability=="pure")
  if !publicView&&(c.Caller()==(common.Address{})||p.app.BankKeeper.BlockedAddr(addr)){return nil,fmt.Errorf("invalid exchange caller")}
  asset:=func(d string)bool{return store.Has(append(append([]byte(nil),exchangeAssetPrefix...),[]byte(d)...))}
  checkDenom:=func(d string)error{
   if err:=sdk.ValidateDenom(d);err!=nil{return err}
   if !p.app.BankKeeper.GetSupply(ctx,d).Amount.IsPositive(){return fmt.Errorf("asset has no bank supply")}
   return nil
  }
  switch m.Name{
  case "createMarket":
   if owner!=cfg.Authority{return nil,fmt.Errorf("market admission restricted")}
   base,quote:=a[1].(string),a[2].(string)
   if err:=checkDenom(base);err!=nil{return nil,err};if err:=checkDenom(quote);err!=nil{return nil,err}
   atomic:=store.Has(exchangeAtomicYESKey)&&base=="fellow"
   if atomic&&a[3].(*big.Int).Cmp(new(big.Int).Exp(big.NewInt(10),big.NewInt(18),nil))!=0{return nil,fmt.Errorf("YES price must be quoted per YES")}
   if err:=e.CreateMarket(exchange.Market{ID:a[0].(uint64),Base:base,Quote:quote,Lot:a[3].(*big.Int),Tick:a[4].(*big.Int),MinNotional:a[5].(*big.Int),Atomic:atomic});err!=nil{return nil,err}
   for _,d:=range []string{base,quote}{store.Set(append(append([]byte(nil),exchangeAssetPrefix...),[]byte(d)...),[]byte{1})}
   if err:=p.emit(ctx,evm.StateDB,"MarketCreated",a[0],base,quote);err!=nil{return nil,err}
   return m.Outputs.Pack(true)
  case "market":
   v,ok:=e.Market(a[0].(uint64));if !ok{return nil,fmt.Errorf("unknown market")}
   return m.Outputs.Pack(v.Base,v.Quote,v.Lot,v.Tick,v.MinNotional)
  case "marketFees":
   if _,ok:=e.Market(a[0].(uint64));!ok{return nil,fmt.Errorf("unknown market")}
   maker,taker:=e.FeeRates();return m.Outputs.Pack(maker,taker)
  case "marketPrecision":
   v,ok:=e.Market(a[0].(uint64));if !ok{return nil,fmt.Errorf("unknown market")}
   unit:=v.Lot;if v.Atomic{unit=big.NewInt(1)}
   return m.Outputs.Pack(unit,v.Lot,v.Atomic)
  case "walletBalance":
   d:=a[1].(string);if !asset(d){return nil,fmt.Errorf("unregistered asset")}
   return m.Outputs.Pack(p.app.BankKeeper.GetBalance(ctx,sdk.AccAddress(a[0].(common.Address).Bytes()),d).Amount.BigInt())
  case "balance":
   d:=a[1].(string);if !asset(d){return nil,fmt.Errorf("unregistered asset")}
   v:=e.Balance(a[0].(common.Address).Hex(),d);return m.Outputs.Pack(v.Available,v.Locked)
  case "deposit","withdraw":
   d,n:=a[0].(string),a[1].(*big.Int)
   if !asset(d)||n.Sign()<=0||n.BitLen()>256{return nil,fmt.Errorf("invalid asset amount")}
   coins:=sdk.NewCoins(sdk.NewCoin(d,sdkmath.NewIntFromBigInt(n)))
   if m.Name=="deposit"{
    if err:=p.app.BankKeeper.SendCoinsFromAccountToModule(ctx,addr,exchangeModule,coins);err!=nil{return nil,err}
    if err:=e.Credit(owner,d,n);err!=nil{return nil,err}
   }else{
    if err:=e.Debit(owner,d,n);err!=nil{return nil,err}
    if err:=p.app.BankKeeper.SendCoinsFromModuleToAccount(ctx,exchangeModule,addr,coins);err!=nil{return nil,err}
   }
   if err:=p.emit(ctx,evm.StateDB,"CustodyChanged",c.Caller(),d,n,m.Name=="deposit");err!=nil{return nil,err}
   return m.Outputs.Pack(true)
  case "submit","submitAtomic":
   atomic:=m.Name=="submitAtomic"
   var qty,minFill *big.Int
   if atomic{qty=a[4].(*big.Int);minFill=a[6].(*big.Int)}else{qty=new(big.Int).SetUint64(a[4].(uint64));minFill=new(big.Int).SetUint64(a[6].(uint64))}
   req:=exchange.Request{Market:a[0].(uint64),Buy:a[1].(bool),Limit:a[2].(bool),Price:a[3].(uint64),Lots:qty,MaxSpend:a[5].(*big.Int),MinFill:minFill}
   // Authorize wallet funding only up to the signed maximum payment.
   // Available exchange funds are consumed first. Temporarily credit the
   // spendable shortfall, settle, then move only the amount actually used.
   market,ok:=e.Market(req.Market);if !ok{return nil,fmt.Errorf("unknown market")}
   if market.Atomic!=atomic{return nil,fmt.Errorf("wrong order quantity API for market precision")}
   denom:=market.Base;if req.Buy{denom=market.Quote}
   available:=e.Balance(owner,denom).Available
   topup:=new(big.Int).Sub(req.MaxSpend,available)
   if topup.Sign()<0{topup.SetInt64(0)}
   spendable:=p.app.BankKeeper.SpendableCoin(ctx,addr,denom).Amount.BigInt()
   if topup.Cmp(spendable)>0{topup.Set(spendable)}
   if topup.Sign()>0{if err:=e.Credit(owner,denom,topup);err!=nil{return nil,err}}
   r,err:=e.Submit(owner,req);if err!=nil{return nil,err}
   if topup.Sign()>0{
    unused:=e.Balance(owner,denom).Available
    if unused.Cmp(topup)>0{unused.Set(topup)}
    if unused.Sign()>0{if err:=e.Debit(owner,denom,unused);err!=nil{return nil,err}}
    funded:=new(big.Int).Sub(topup,unused)
    if funded.Sign()>0{
     coins:=sdk.NewCoins(sdk.NewCoin(denom,sdkmath.NewIntFromBigInt(funded)))
     if err:=p.app.BankKeeper.SendCoinsFromAccountToModule(ctx,addr,exchangeModule,coins);err!=nil{return nil,err}
     if err:=p.emit(ctx,evm.StateDB,"CustodyChanged",c.Caller(),denom,funded,true);err!=nil{return nil,err}
    }
   }
   for _,f:=range r.Fills{
    name:="Trade";var amount interface{}=f.Lots.Uint64();if atomic{name="TradeAtomic";amount=f.Lots}
    if err:=p.emit(ctx,evm.StateDB,name,req.Market,f.MakerID,common.HexToAddress(f.Maker),c.Caller(),f.Buy,f.Price,amount,f.Quote,f.Fee);err!=nil{return nil,err}
    if e.UniformFees{if err:=p.emit(ctx,evm.StateDB,"MakerFeeCharged",req.Market,f.MakerID,common.HexToAddress(f.Maker),f.Buy,f.MakerFee);err!=nil{return nil,err}}
   }
   if r.OrderID!=0{
    name:="OrderPosted";var amount interface{}=r.Posted.Uint64();if atomic{name="OrderPostedAtomic";amount=r.Posted}
    if err:=p.emit(ctx,evm.StateDB,name,req.Market,r.OrderID,c.Caller(),req.Buy,req.Price,amount);err!=nil{return nil,err}
   }
   if atomic{return m.Outputs.Pack(r.OrderID,r.Filled,r.Posted,r.Paid,r.Received,r.Fee)}
   return m.Outputs.Pack(r.OrderID,r.Filled.Uint64(),r.Posted.Uint64(),r.Paid,r.Received,r.Fee)
  case "cancel":
   id:=a[0].(uint64);o,ok:=e.Order(id);if !ok{return nil,fmt.Errorf("unknown order")}
   if err:=e.Cancel(owner,id);err!=nil{return nil,err}
   if err:=p.emit(ctx,evm.StateDB,"OrderCancelled",o.Market,id,c.Caller());err!=nil{return nil,err}
   return m.Outputs.Pack(true)
  case "book","bookAtomic":
   v,ok:=e.Market(a[0].(uint64));if !ok||v.Atomic!=(m.Name=="bookAtomic"){return nil,fmt.Errorf("wrong book quantity API for market precision")}
   orders:=e.Book(a[0].(uint64),a[1].(bool),a[2].(uint64),a[3].(uint64),a[4].(uint64))
   ids,prices,lots:=[]uint64{},[]uint64{},[]uint64{};amounts:=[]*big.Int{};owners:=[]common.Address{}
   for _,o:=range orders{ids=append(ids,o.ID);prices=append(prices,o.Price);lots=append(lots,o.Remaining.Uint64());amounts=append(amounts,o.Remaining);owners=append(owners,common.HexToAddress(o.Owner))}
   if v.Atomic{return m.Outputs.Pack(ids,prices,amounts,owners)}
   return m.Outputs.Pack(ids,prices,lots,owners)
  case "order","orderAtomic":
   atomic:=m.Name=="orderAtomic"
   o,ok:=e.Order(a[0].(uint64))
   if !ok{if atomic{return m.Outputs.Pack(false,uint64(0),common.Address{},false,uint64(0),big.NewInt(0))};return m.Outputs.Pack(false,uint64(0),common.Address{},false,uint64(0),uint64(0))}
   v,ok:=e.Market(o.Market);if !ok||v.Atomic!=atomic{return nil,fmt.Errorf("wrong order quantity API for market precision")}
   if atomic{return m.Outputs.Pack(true,o.Market,common.HexToAddress(o.Owner),o.Buy,o.Price,o.Remaining)}
   return m.Outputs.Pack(true,o.Market,common.HexToAddress(o.Owner),o.Buy,o.Price,o.Remaining.Uint64())
  }
  return nil,fmt.Errorf("unknown exchange method")
 })
}
func (p *exchangePrecompile) emit(ctx sdk.Context,db vm.StateDB,name string,args ...interface{})error{
 event:=p.Events[name];data,err:=event.Inputs.Pack(args...);if err!=nil{return err}
 db.AddLog(&ethtypes.Log{Address:p.Address(),Topics:[]common.Hash{event.ID},Data:data,BlockNumber:uint64(ctx.BlockHeight())});return nil
}

const exchangeABI = `[{"type":"function","name":"createMarket","stateMutability":"nonpayable","inputs":[{"name":"id","type":"uint64"},{"name":"base","type":"string"},{"name":"quote","type":"string"},{"name":"lot","type":"uint256"},{"name":"tick","type":"uint256"},{"name":"minNotional","type":"uint256"}],"outputs":[{"name":"ok","type":"bool"}]},{"type":"function","name":"market","stateMutability":"view","inputs":[{"name":"id","type":"uint64"}],"outputs":[{"name":"base","type":"string"},{"name":"quote","type":"string"},{"name":"lot","type":"uint256"},{"name":"tick","type":"uint256"},{"name":"minNotional","type":"uint256"}]},{"type":"function","name":"walletBalance","stateMutability":"view","inputs":[{"name":"owner","type":"address"},{"name":"denom","type":"string"}],"outputs":[{"name":"amount","type":"uint256"}]},{"type":"function","name":"balance","stateMutability":"view","inputs":[{"name":"owner","type":"address"},{"name":"denom","type":"string"}],"outputs":[{"name":"available","type":"uint256"},{"name":"locked","type":"uint256"}]},{"type":"function","name":"deposit","stateMutability":"nonpayable","inputs":[{"name":"denom","type":"string"},{"name":"amount","type":"uint256"}],"outputs":[{"name":"ok","type":"bool"}]},{"type":"function","name":"withdraw","stateMutability":"nonpayable","inputs":[{"name":"denom","type":"string"},{"name":"amount","type":"uint256"}],"outputs":[{"name":"ok","type":"bool"}]},{"type":"function","name":"submit","stateMutability":"nonpayable","inputs":[{"name":"market","type":"uint64"},{"name":"buy","type":"bool"},{"name":"limit","type":"bool"},{"name":"price","type":"uint64"},{"name":"lots","type":"uint64"},{"name":"maxSpend","type":"uint256"},{"name":"minFill","type":"uint64"}],"outputs":[{"name":"orderId","type":"uint64"},{"name":"filled","type":"uint64"},{"name":"posted","type":"uint64"},{"name":"paid","type":"uint256"},{"name":"received","type":"uint256"},{"name":"fee","type":"uint256"}]},{"type":"function","name":"cancel","stateMutability":"nonpayable","inputs":[{"name":"id","type":"uint64"}],"outputs":[{"name":"ok","type":"bool"}]},{"type":"function","name":"book","stateMutability":"view","inputs":[{"name":"market","type":"uint64"},{"name":"buy","type":"bool"},{"name":"afterPrice","type":"uint64"},{"name":"afterID","type":"uint64"},{"name":"limit","type":"uint64"}],"outputs":[{"name":"ids","type":"uint64[]"},{"name":"prices","type":"uint64[]"},{"name":"lots","type":"uint64[]"},{"name":"owners","type":"address[]"}]},{"type":"function","name":"order","stateMutability":"view","inputs":[{"name":"id","type":"uint64"}],"outputs":[{"name":"exists","type":"bool"},{"name":"market","type":"uint64"},{"name":"owner","type":"address"},{"name":"buy","type":"bool"},{"name":"price","type":"uint64"},{"name":"lots","type":"uint64"}]},{"type":"event","name":"MarketCreated","anonymous":false,"inputs":[{"name":"market","type":"uint64","indexed":false},{"name":"base","type":"string","indexed":false},{"name":"quote","type":"string","indexed":false}]},{"type":"event","name":"CustodyChanged","anonymous":false,"inputs":[{"name":"owner","type":"address","indexed":false},{"name":"denom","type":"string","indexed":false},{"name":"amount","type":"uint256","indexed":false},{"name":"deposit","type":"bool","indexed":false}]},{"type":"event","name":"Trade","anonymous":false,"inputs":[{"name":"market","type":"uint64","indexed":false},{"name":"makerId","type":"uint64","indexed":false},{"name":"maker","type":"address","indexed":false},{"name":"taker","type":"address","indexed":false},{"name":"buy","type":"bool","indexed":false},{"name":"price","type":"uint64","indexed":false},{"name":"lots","type":"uint64","indexed":false},{"name":"quote","type":"uint256","indexed":false},{"name":"fee","type":"uint256","indexed":false}]},{"type":"event","name":"OrderPosted","anonymous":false,"inputs":[{"name":"market","type":"uint64","indexed":false},{"name":"orderId","type":"uint64","indexed":false},{"name":"owner","type":"address","indexed":false},{"name":"buy","type":"bool","indexed":false},{"name":"price","type":"uint64","indexed":false},{"name":"lots","type":"uint64","indexed":false}]},{"type":"event","name":"OrderCancelled","anonymous":false,"inputs":[{"name":"market","type":"uint64","indexed":false},{"name":"orderId","type":"uint64","indexed":false},{"name":"owner","type":"address","indexed":false}]},{"type":"function","name":"submitAtomic","stateMutability":"nonpayable","inputs":[{"name":"market","type":"uint64"},{"name":"buy","type":"bool"},{"name":"limit","type":"bool"},{"name":"price","type":"uint64"},{"name":"lots","type":"uint256"},{"name":"maxSpend","type":"uint256"},{"name":"minFill","type":"uint256"}],"outputs":[{"name":"orderId","type":"uint64"},{"name":"filled","type":"uint256"},{"name":"posted","type":"uint256"},{"name":"paid","type":"uint256"},{"name":"received","type":"uint256"},{"name":"fee","type":"uint256"}]},{"type":"function","name":"bookAtomic","stateMutability":"view","inputs":[{"name":"market","type":"uint64"},{"name":"buy","type":"bool"},{"name":"afterPrice","type":"uint64"},{"name":"afterID","type":"uint64"},{"name":"limit","type":"uint64"}],"outputs":[{"name":"ids","type":"uint64[]"},{"name":"prices","type":"uint64[]"},{"name":"lots","type":"uint256[]"},{"name":"owners","type":"address[]"}]},{"type":"function","name":"orderAtomic","stateMutability":"view","inputs":[{"name":"id","type":"uint64"}],"outputs":[{"name":"exists","type":"bool"},{"name":"market","type":"uint64"},{"name":"owner","type":"address"},{"name":"buy","type":"bool"},{"name":"price","type":"uint64"},{"name":"lots","type":"uint256"}]},{"type":"event","name":"TradeAtomic","anonymous":false,"inputs":[{"name":"market","type":"uint64","indexed":false},{"name":"makerId","type":"uint64","indexed":false},{"name":"maker","type":"address","indexed":false},{"name":"taker","type":"address","indexed":false},{"name":"buy","type":"bool","indexed":false},{"name":"price","type":"uint64","indexed":false},{"name":"lots","type":"uint256","indexed":false},{"name":"quote","type":"uint256","indexed":false},{"name":"fee","type":"uint256","indexed":false}]},{"type":"event","name":"OrderPostedAtomic","anonymous":false,"inputs":[{"name":"market","type":"uint64","indexed":false},{"name":"orderId","type":"uint64","indexed":false},{"name":"owner","type":"address","indexed":false},{"name":"buy","type":"bool","indexed":false},{"name":"price","type":"uint64","indexed":false},{"name":"lots","type":"uint256","indexed":false}]},{"type":"function","name":"marketPrecision","stateMutability":"view","inputs":[{"name":"id","type":"uint64"}],"outputs":[{"name":"quantityUnit","type":"uint256"},{"name":"priceBaseUnits","type":"uint256"},{"name":"atomic","type":"bool"}]},{"type":"function","name":"marketFees","stateMutability":"view","inputs":[{"name":"id","type":"uint64"}],"outputs":[{"name":"makerBps","type":"uint16"},{"name":"takerBps","type":"uint16"}]},{"type":"event","name":"MakerFeeCharged","anonymous":false,"inputs":[{"name":"market","type":"uint64","indexed":false},{"name":"makerId","type":"uint64","indexed":false},{"name":"maker","type":"address","indexed":false},{"name":"takerBuy","type":"bool","indexed":false},{"name":"fee","type":"uint256","indexed":false}]}]`
