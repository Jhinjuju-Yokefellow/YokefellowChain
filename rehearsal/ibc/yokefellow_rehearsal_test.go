// Copyright Yokefellow Inc. Licensed under Apache-2.0.
package ibc

import (
 "math/big"
 "fmt"
 "strings"
 "testing"
 "time"

 sdkmath "cosmossdk.io/math"
 sdk "github.com/cosmos/cosmos-sdk/types"
 codectypes "github.com/cosmos/cosmos-sdk/codec/types"
 govv1 "github.com/cosmos/cosmos-sdk/x/gov/types/v1"
 minttypes "github.com/cosmos/cosmos-sdk/x/mint/types"
 banktypes "github.com/cosmos/cosmos-sdk/x/bank/types"
 "encoding/json"
 "github.com/cosmos/evm/evmd"
 "github.com/cosmos/evm/evmd/tests/integration"
 erc20precompile "github.com/cosmos/evm/precompiles/erc20"
 evmibctesting "github.com/cosmos/evm/testutil/ibc"
 erc20types "github.com/cosmos/evm/x/erc20/types"
 evmtypes "github.com/cosmos/evm/x/vm/types"
 transfertypes "github.com/cosmos/ibc-go/v11/modules/apps/transfer/types"
 ibctesting "github.com/cosmos/ibc-go/v11/testing"
 "github.com/ethereum/go-ethereum/common"
 "github.com/ethereum/go-ethereum/accounts/abi"
 authtypes "github.com/cosmos/cosmos-sdk/x/auth/types"
 clienttypes "github.com/cosmos/ibc-go/v11/modules/core/02-client/types"
 "github.com/stretchr/testify/require"
)

// The source uses the SDK simulation app, not Injective software. Both names
// exist only in memory; no production endpoints, keys, or funds are used.
// The EVM test harness uses its standard test fee denomination and EVM config;
// yoke is a separately funded test balance. This exercises production
// registration's Cosmos chain-ID gate, not the final production genesis.
func TestYokefellowIBCRehearsal(t *testing.T) {
 const sourceDenom = "erc20:0xa00C59fF5a080D2b954d0c75e46E22a0c371235a"
 amount:=sdkmath.NewInt(100_000_000)
 coord:= &evmibctesting.Coordinator{T:t,CurrentTime:time.Date(2020,1,2,0,0,0,0,time.UTC),Chains:map[string]*evmibctesting.TestChain{}}
 previous:=ibctesting.DefaultTestingAppInit
 defer func(){ibctesting.DefaultTestingAppInit=previous}()
 evmtypes.NewEVMConfigurator().ResetTestConfig()
 ibctesting.DefaultTestingAppInit=integration.SetupEvmd
 dest:=evmibctesting.NewTestChain(t,true,coord,"yokefellow-1")
 coord.Chains[dest.ChainID]=dest
 ibctesting.DefaultTestingAppInit=ibctesting.SetupTestingApp
 source:=evmibctesting.NewTestChain(t,false,coord,"injective-1")
 coord.Chains[source.ChainID]=source
 app:=dest.App.(*evmd.EVMD)
 sourceApp:=source.GetSimApp()
 sender:=source.SenderAccount.GetAddress()
 receiver:=dest.SenderAccount.GetAddress()
 other:=dest.SenderAccounts[1].SenderAccount.GetAddress()

 // Fixture-only supply creation through the testing applications. This is
 // not the asset registration mechanism and never runs in the shipped binary.
 coins:=sdk.NewCoins(sdk.NewCoin(sourceDenom,amount))
 require.NoError(t,sourceApp.BankKeeper.MintCoins(source.GetContext(),minttypes.ModuleName,coins))
 require.NoError(t,sourceApp.BankKeeper.SendCoinsFromModuleToAccount(source.GetContext(),minttypes.ModuleName,sender,coins))
 yes:=sdk.NewCoins(sdk.NewInt64Coin("yoke",1_000_000_000_000_000_000))
 require.NoError(t,app.BankKeeper.MintCoins(dest.GetContext(),minttypes.ModuleName,yes))
 require.NoError(t,app.BankKeeper.SendCoinsFromModuleToAccount(dest.GetContext(),minttypes.ModuleName,receiver,yes))
 source.NextBlock()
 dest.NextBlock()

 // A short voting period and tiny deposit are isolated test fixtures.
 // The harness's first sender delegates to all four genesis validators.
 params,err:=app.GovKeeper.Params.Get(dest.GetContext())
 require.NoError(t,err)
 period:=time.Minute
 bond,err:=app.StakingKeeper.BondDenom(dest.GetContext())
 require.NoError(t,err)
 params.MinDeposit=sdk.NewCoins(sdk.NewInt64Coin(bond,100))
 params.VotingPeriod=&period
 require.NoError(t,app.GovKeeper.Params.Set(dest.GetContext(),params))
 dest.NextBlock()

 path:=evmibctesting.NewTransferPath(dest,source)
 path.Setup()
 trace:=transfertypes.Denom{Base:sourceDenom,Trace:[]transfertypes.Hop{transfertypes.NewHop("transfer",path.EndpointA.ChannelID)}}
 denom:=trace.IBCDenom()
 sourceSupply:=sourceApp.BankKeeper.GetSupply(source.GetContext(),sourceDenom).Amount
 yesSupply:=app.BankKeeper.GetSupply(dest.GetContext(),"yoke").Amount
 require.True(t,yesSupply.IsPositive())
 require.True(t,sourceSupply.Equal(amount))
 require.True(t,app.BankKeeper.GetSupply(dest.GetContext(),denom).Amount.IsZero())

 // Send a signed ICS-20 transaction, extract the emitted packet, and relay
 // through client updates, commitment proofs, receive and acknowledgement.
 relay:=func(from,to *evmibctesting.TestChain,channel string,coin sdk.Coin){
  t.Helper()
  msg:=transfertypes.NewMsgTransfer("transfer",channel,coin,from.SenderAccount.GetAddress().String(),to.SenderAccount.GetAddress().String(),to.GetTimeoutHeight(),0,"")
  res,err:=from.SendMsgs(msg)
  require.NoError(t,err)
  packet,err:=evmibctesting.ParsePacketFromEvents(res.Events)
  require.NoError(t,err)
  _,ack,err:=path.RelayPacketWithResults(packet)
  require.NoError(t,err)
  var decoded struct { Result []byte `json:"result"`; Error string `json:"error"` }
  require.NoError(t,json.Unmarshal(ack,&decoded))
  require.NotEmpty(t,decoded.Result,string(ack))
  require.Empty(t,decoded.Error,string(ack))
 }
 relay(source,dest,path.EndpointB.ChannelID,sdk.NewCoin(sourceDenom,amount))
 escrow:=transfertypes.GetEscrowAddress("transfer",path.EndpointB.ChannelID)
 require.True(t,sourceApp.BankKeeper.GetBalance(source.GetContext(),escrow,sourceDenom).Amount.Equal(amount))
 require.True(t,sourceApp.BankKeeper.GetBalance(source.GetContext(),sender,sourceDenom).Amount.IsZero())
 require.True(t,app.BankKeeper.GetBalance(dest.GetContext(),receiver,denom).Amount.Equal(amount))
 require.True(t,app.BankKeeper.GetSupply(dest.GetContext(),denom).Amount.Equal(amount))
 pair,err:=erc20types.NewTokenPairSTRv2(denom)
 require.NoError(t,err)
 actual,found:=app.Erc20Keeper.GetTokenPair(dest.GetContext(),pair.GetID())
 require.True(t,found)
 require.Equal(t,pair.GetERC20Contract(),actual.GetERC20Contract())
 require.True(t,app.Erc20Keeper.IsDynamicPrecompileAvailable(dest.GetContext(),actual.GetERC20Contract()))
 t.Log("IBC receive and source escrow verified")

 // The disposable genesis fixture assigns exchange authority to account 0 and
 // treasury to account 2. No privileged state edits occur after initialization.
 marketABI,err:=abi.JSON(strings.NewReader(`[{"type":"function","name":"createMarket","stateMutability":"nonpayable","inputs":[{"name":"id","type":"uint64"},{"name":"base","type":"string"},{"name":"quote","type":"string"},{"name":"lot","type":"uint256"},{"name":"tick","type":"uint256"},{"name":"minNotional","type":"uint256"}],"outputs":[{"name":"ok","type":"bool"}]},{"type":"function","name":"balance","stateMutability":"view","inputs":[{"name":"owner","type":"address"},{"name":"denom","type":"string"}],"outputs":[{"name":"available","type":"uint256"},{"name":"locked","type":"uint256"}]},{"type":"function","name":"deposit","stateMutability":"nonpayable","inputs":[{"name":"denom","type":"string"},{"name":"amount","type":"uint256"}],"outputs":[{"name":"ok","type":"bool"}]},{"type":"function","name":"withdraw","stateMutability":"nonpayable","inputs":[{"name":"denom","type":"string"},{"name":"amount","type":"uint256"}],"outputs":[{"name":"ok","type":"bool"}]},{"type":"function","name":"cancel","stateMutability":"nonpayable","inputs":[{"name":"id","type":"uint64"}],"outputs":[{"name":"ok","type":"bool"}]},{"type":"function","name":"submitAtomic","stateMutability":"nonpayable","inputs":[{"name":"market","type":"uint64"},{"name":"buy","type":"bool"},{"name":"limit","type":"bool"},{"name":"price","type":"uint64"},{"name":"lots","type":"uint256"},{"name":"maxSpend","type":"uint256"},{"name":"minFill","type":"uint256"}],"outputs":[{"name":"orderId","type":"uint64"},{"name":"filled","type":"uint256"},{"name":"posted","type":"uint256"},{"name":"paid","type":"uint256"},{"name":"received","type":"uint256"},{"name":"fee","type":"uint256"}]},{"type":"function","name":"orderAtomic","stateMutability":"view","inputs":[{"name":"id","type":"uint64"}],"outputs":[{"name":"exists","type":"bool"},{"name":"market","type":"uint64"},{"name":"owner","type":"address"},{"name":"buy","type":"bool"},{"name":"price","type":"uint64"},{"name":"lots","type":"uint256"}]},{"type":"function","name":"marketPrecision","stateMutability":"view","inputs":[{"name":"id","type":"uint64"}],"outputs":[{"name":"quantityUnit","type":"uint256"},{"name":"priceBaseUnits","type":"uint256"},{"name":"atomic","type":"bool"}]},{"type":"function","name":"marketFees","stateMutability":"view","inputs":[{"name":"id","type":"uint64"}],"outputs":[{"name":"makerBps","type":"uint16"},{"name":"takerBps","type":"uint16"}]}]`))
 require.NoError(t,err)
 exchangeAddr:=common.HexToAddress("0x0900")
 unit:=big.NewInt(1_000_000_000_000_000_000)
 exchangeCall:=func(idx int,method string,args ...interface{})([]interface{},error){
  t.Helper()
  data,err:=marketABI.Pack(method,args...)
  require.NoError(t,err)
  _,_,res,err:=dest.SendEvmTx(dest.SenderAccounts[idx],idx,exchangeAddr,big.NewInt(0),data,2_000_000)
  if err!=nil{
   if res!=nil {if reason,decodeErr:=abi.UnpackRevert(res.Ret);decodeErr==nil{return nil,fmt.Errorf("%w: %s",err,reason)}}
   return nil,err
  }
  return marketABI.Unpack(method,res.Ret)
 }
 mustExchange:=func(idx int,method string,args ...interface{})[]interface{}{
  t.Helper()
  out,err:=exchangeCall(idx,method,args...)
  require.NoError(t,err,method)
  return out
 }
 create:=func(idx int,market uint64,quote string,tick int64)([]interface{},error){
  return exchangeCall(idx,"createMarket",market,"yoke",quote,unit,big.NewInt(tick),big.NewInt(100_000))
 }
 _,err=create(0,1,denom,1)
 require.ErrorContains(t,err,"governance-registered Injective USDC")


 p:=&evmd.RegisterIBCAssetProposal{Title:"Disposable USDC registration",Description:"In-memory IBC rehearsal only",DestinationDenom:denom,SourceChainId:source.ChainID,LocalChannelId:path.EndpointA.ChannelID,SourceChannelId:path.EndpointB.ChannelID,SourceDenom:sourceDenom,ConnectionId:path.EndpointA.ConnectionID,ClientId:path.EndpointA.ClientID,Name:"USD Coin",Symbol:"USDC",Decimals:6,EvidenceSha256:strings.Repeat("a",64)}
 authority:=app.GovKeeper.GetAuthority()
 pack:=func(p *evmd.RegisterIBCAssetProposal,who string)*govv1.MsgExecLegacyContent{
  a,err:=codectypes.NewAnyWithValue(p);require.NoError(t,err)
  return govv1.NewMsgExecLegacyContent(a,who)
 }
 submit:=func(p *evmd.RegisterIBCAssetProposal)(uint64,error){
  msg,err:=govv1.NewMsgSubmitProposal([]sdk.Msg{pack(p,authority)},params.MinDeposit,receiver.String(),"","Disposable asset registration","Two-chain rehearsal",false)
  require.NoError(t,err)
  res,err:=dest.SendMsgs(msg)
  if err!=nil{return 0,err}
  return evmibctesting.ParseProposalIDFromEvents(res.Events)
 }
 approved:=func()bool{m,ok:=app.BankKeeper.GetDenomMetaData(dest.GetContext(),denom);return ok&&m.URI=="urn:yokefellow:ibc-asset:v1"}
 // Even a signed participant cannot execute the privileged content directly.
 _,err=dest.SendMsgs(pack(p,receiver.String()))
 require.Error(t,err)
 require.False(t,approved())
 wrong:=*p
 wrong.ConnectionId="connection-999999"
 _,err=submit(&wrong)
 require.Error(t,err)
 require.False(t,approved())
 wrong=*p
 wrong.Decimals=18
 _,err=submit(&wrong)
 require.Error(t,err)
 require.False(t,approved())
 id,err:=submit(p)
 require.NoError(t,err)
 require.False(t,approved(),"submission dry run must not persist metadata")
 _,err=dest.SendMsgs(govv1.NewMsgVote(receiver,id,govv1.OptionYes,""))
 require.NoError(t,err)
 coord.IncrementTimeBy(2*period)
 dest.NextBlock()
 proposal,err:=app.GovKeeper.Proposals.Get(dest.GetContext(),id)
 require.NoError(t,err)
 require.Equal(t,govv1.StatusPassed,proposal.Status)
 require.True(t,approved())
 metadata,ok:=app.BankKeeper.GetDenomMetaData(dest.GetContext(),denom)
 require.True(t,ok)
 require.Equal(t,"USDC",metadata.Symbol)
 require.Equal(t,uint32(6),metadata.DenomUnits[1].Exponent)
 require.True(t,app.BankKeeper.GetSupply(dest.GetContext(),denom).Amount.Equal(amount))
 require.True(t,app.BankKeeper.GetSupply(dest.GetContext(),"yoke").Amount.Equal(yesSupply))
 _,err=submit(p)
 require.Error(t,err)
 t.Log("Signed governance vote, atomic metadata registration and duplicate rejection verified")

 // Real EVM calls against the registered dynamic bank-backed precompile.
 call:=func(method string,args ...interface{})[]interface{}{
  t.Helper()
  data,err:=erc20precompile.ABI.Pack(method,args...)
  require.NoError(t,err)
  _,_,res,err:=dest.SendEvmTx(dest.SenderAccounts[0],0,actual.GetERC20Contract(),big.NewInt(0),data,0)
  require.NoError(t,err)
  out,err:=erc20precompile.ABI.Unpack(method,res.Ret)
  require.NoError(t,err)
  return out
 }
 require.Equal(t,"USDC",call("symbol")[0])
 require.Equal(t,uint8(6),call("decimals")[0])
 require.Equal(t,amount.String(),call("totalSupply")[0].(*big.Int).String())
 require.Equal(t,amount.String(),call("balanceOf",common.BytesToAddress(receiver))[0].(*big.Int).String())
 moved:=sdkmath.NewInt(1_000_000)
 require.Equal(t,true,call("transfer",common.BytesToAddress(other),moved.BigInt())[0])
 require.True(t,app.BankKeeper.GetBalance(dest.GetContext(),other,denom).Amount.Equal(moved))
 require.True(t,app.BankKeeper.GetBalance(dest.GetContext(),receiver,denom).Amount.Equal(amount.Sub(moved)))
 // Bank transfer restores the full voucher balance. No extra token supply.
 _,err=dest.SendMsgsWithSender(dest.SenderAccounts[1],banktypes.NewMsgSend(other,receiver,sdk.NewCoins(sdk.NewCoin(denom,moved))))
 require.NoError(t,err)
 require.True(t,app.BankKeeper.GetSupply(dest.GetContext(),denom).Amount.Equal(amount))

 // Market admission requires the registered asset, correct authority and
 // canonical precision. The following calls use signed EVM transactions.
 _,err=create(1,1,denom,1)
 require.ErrorContains(t,err,"market admission restricted")
 _,err=create(0,2,denom,1)
 require.ErrorContains(t,err,"canonical YES/USDC market")
 _,err=create(0,1,denom,2)
 require.ErrorContains(t,err,"mainnet market precision mismatch")
 out,err:=create(0,1,denom,1)
 require.NoError(t,err)
 require.Equal(t,true,out[0])
 precision:=mustExchange(0,"marketPrecision",uint64(1))
 require.Equal(t,"1",precision[0].(*big.Int).String())
 require.Equal(t,unit.String(),precision[1].(*big.Int).String())
 require.Equal(t,true,precision[2])
 fees:=mustExchange(0,"marketFees",uint64(1))
 require.Equal(t,uint16(20),fees[0])
 require.Equal(t,uint16(35),fees[1])
 treasury:=dest.SenderAccounts[2].SenderAccount.GetAddress()
 custody:=authtypes.NewModuleAddress("yokefellow_exchange")
 balance:=func(owner sdk.AccAddress,d string,available,locked string){
  t.Helper()
  b:=mustExchange(0,"balance",common.BytesToAddress(owner),d)
  require.Equal(t,available,b[0].(*big.Int).String(),d)
  require.Equal(t,locked,b[1].(*big.Int).String(),d)
 }
 bankBalance:=func(owner sdk.AccAddress,d string,want string){
  t.Helper()
  require.Equal(t,want,app.BankKeeper.GetBalance(dest.GetContext(),owner,d).Amount.String(),d)
 }
 qty:=big.NewInt(750_000_000_000_000_001)
 fill:=big.NewInt(250_000_000_000_000_001)
 require.Equal(t,true,call("transfer",common.BytesToAddress(other),moved.BigInt())[0])
 require.Equal(t,true,mustExchange(0,"deposit","yoke",qty)[0])
 require.Equal(t,true,mustExchange(1,"deposit",denom,moved.BigInt())[0])
 bankBalance(custody,"yoke",qty.String())
 bankBalance(custody,denom,"1000000")
 ask:=mustExchange(0,"submitAtomic",uint64(1),false,true,uint64(1_000_000),qty,qty,big.NewInt(0))
 orderID:=ask[0].(uint64)
 require.NotZero(t,orderID)
 require.Equal(t,qty.String(),ask[2].(*big.Int).String())
 balance(receiver,"yoke","0",qty.String())
 trade:=mustExchange(1,"submitAtomic",uint64(1),true,false,uint64(1_000_000),fill,big.NewInt(250_877),fill)
 require.Equal(t,fill.String(),trade[1].(*big.Int).String())
 require.Equal(t,"250877",trade[3].(*big.Int).String())
 require.Equal(t,fill.String(),trade[4].(*big.Int).String())
 require.Equal(t,"876",trade[5].(*big.Int).String())
 order:=mustExchange(0,"orderAtomic",orderID)
 require.Equal(t,true,order[0])
 require.Equal(t,"500000000000000000",order[5].(*big.Int).String())
 balance(receiver,"yoke","0","500000000000000000")
 balance(receiver,denom,"249500","0")
 balance(other,"yoke",fill.String(),"0")
 balance(other,denom,"749123","0")
 balance(treasury,denom,"1377","0")
 require.Equal(t,true,mustExchange(0,"cancel",orderID)[0])
 require.Equal(t,false,mustExchange(0,"orderAtomic",orderID)[0])
 balance(receiver,"yoke","500000000000000000","0")
 require.Equal(t,true,mustExchange(0,"withdraw","yoke",big.NewInt(500_000_000_000_000_000))[0])
 require.Equal(t,true,mustExchange(1,"withdraw","yoke",fill)[0])
 require.Equal(t,true,mustExchange(0,"withdraw",denom,big.NewInt(249_500))[0])
 require.Equal(t,true,mustExchange(1,"withdraw",denom,big.NewInt(749_123))[0])
 require.Equal(t,true,mustExchange(2,"withdraw",denom,big.NewInt(1_377))[0])
 bankBalance(custody,"yoke","0")
 bankBalance(custody,denom,"0")
 bankBalance(receiver,"yoke","749999999999999999")
 bankBalance(other,"yoke",fill.String())
 bankBalance(receiver,denom,"99249500")
 bankBalance(other,denom,"749123")
 bankBalance(treasury,denom,"1377")
 _,err=dest.SendMsgsWithSender(dest.SenderAccounts[1],banktypes.NewMsgSend(other,receiver,sdk.NewCoins(sdk.NewInt64Coin(denom,749_123))))
 require.NoError(t,err)
 _,err=dest.SendMsgsWithSender(dest.SenderAccounts[2],banktypes.NewMsgSend(treasury,receiver,sdk.NewCoins(sdk.NewInt64Coin(denom,1_377))))
 require.NoError(t,err)
 bankBalance(receiver,denom,amount.String())
 require.True(t,app.BankKeeper.GetSupply(dest.GetContext(),denom).Amount.Equal(amount))
 require.True(t,app.BankKeeper.GetSupply(dest.GetContext(),"yoke").Amount.Equal(yesSupply))
 t.Log("Canonical market admission, atomic partial fill, maker/taker fees, cancellation and custody reconciliation verified")

 // A reverse transfer burns vouchers before relay. A proven timeout must
 // restore them without releasing the original source escrow.
 recoveryAmount:=sdkmath.NewInt(2_000_000)
 timeoutHeight:=clienttypes.NewHeight(1,uint64(source.App.LastBlockHeight()+10))
 timeoutMsg:=transfertypes.NewMsgTransfer("transfer",path.EndpointA.ChannelID,sdk.NewCoin(denom,recoveryAmount),receiver.String(),sender.String(),timeoutHeight,0,"")
 txResult,err:=dest.SendMsgs(timeoutMsg)
 require.NoError(t,err)
 packet,err:=evmibctesting.ParsePacketFromEvents(txResult.Events)
 require.NoError(t,err)
 bankBalance(receiver,denom,amount.Sub(recoveryAmount).String())
 require.True(t,app.BankKeeper.GetSupply(dest.GetContext(),denom).Amount.Equal(amount.Sub(recoveryAmount)))
 for uint64(source.App.LastBlockHeight())<=timeoutHeight.RevisionHeight {coord.IncrementTime();source.NextBlock()}
 require.NoError(t,path.EndpointA.UpdateClient())
 require.NoError(t,path.EndpointA.TimeoutPacket(packet))
 bankBalance(receiver,denom,amount.String())
 require.True(t,app.BankKeeper.GetSupply(dest.GetContext(),denom).Amount.Equal(amount))
 require.True(t,sourceApp.BankKeeper.GetBalance(source.GetContext(),escrow,sourceDenom).Amount.Equal(amount))
 require.Empty(t,app.IBCKeeper.ChannelKeeper.GetPacketCommitment(dest.GetContext(),packet.GetSourcePort(),packet.GetSourceChannel(),packet.GetSequence()))
 t.Log("Reverse IBC timeout restores burned vouchers without changing source escrow")

 relay(dest,source,path.EndpointA.ChannelID,sdk.NewCoin(denom,amount))
 require.True(t,app.BankKeeper.GetSupply(dest.GetContext(),denom).Amount.IsZero())
 require.True(t,app.BankKeeper.GetBalance(dest.GetContext(),receiver,denom).Amount.IsZero())
 require.True(t,sourceApp.BankKeeper.GetBalance(source.GetContext(),escrow,sourceDenom).Amount.IsZero())
 require.True(t,sourceApp.BankKeeper.GetBalance(source.GetContext(),sender,sourceDenom).Amount.Equal(amount))
 require.True(t,sourceApp.BankKeeper.GetSupply(source.GetContext(),sourceDenom).Amount.Equal(sourceSupply))
 require.True(t,app.BankKeeper.GetSupply(dest.GetContext(),"yoke").Amount.Equal(yesSupply))
 t.Log("ERC20/bank balance parity, return escrow release and exact supply reconciliation verified")

 // A forward timeout must unlock source escrow without minting vouchers.
 forwardHeight:=clienttypes.NewHeight(1,uint64(dest.App.LastBlockHeight()+10))
 txResult,err=source.SendMsgs(transfertypes.NewMsgTransfer("transfer",path.EndpointB.ChannelID,sdk.NewCoin(sourceDenom,recoveryAmount),sender.String(),receiver.String(),forwardHeight,0,""))
 require.NoError(t,err)
 packet,err=evmibctesting.ParsePacketFromEvents(txResult.Events)
 require.NoError(t,err)
 require.True(t,sourceApp.BankKeeper.GetBalance(source.GetContext(),escrow,sourceDenom).Amount.Equal(recoveryAmount))
 for uint64(dest.App.LastBlockHeight())<=forwardHeight.RevisionHeight {coord.IncrementTime();dest.NextBlock()}
 require.NoError(t,path.EndpointB.UpdateClient())
 require.NoError(t,path.EndpointB.TimeoutPacket(packet))
 require.True(t,sourceApp.BankKeeper.GetBalance(source.GetContext(),sender,sourceDenom).Amount.Equal(amount))
 require.True(t,sourceApp.BankKeeper.GetBalance(source.GetContext(),escrow,sourceDenom).Amount.IsZero())
 require.True(t,app.BankKeeper.GetSupply(dest.GetContext(),denom).Amount.IsZero())
 require.Empty(t,source.App.GetIBCKeeper().ChannelKeeper.GetPacketCommitment(source.GetContext(),packet.GetSourcePort(),packet.GetSourceChannel(),packet.GetSequence()))

 // An invalid destination address is rejected by the receiving application;
 // relay the error acknowledgement and verify the source refund.
 txResult,err=source.SendMsgs(transfertypes.NewMsgTransfer("transfer",path.EndpointB.ChannelID,sdk.NewCoin(sourceDenom,recoveryAmount),sender.String(),"invalid-receiver",dest.GetTimeoutHeight(),0,""))
 require.NoError(t,err)
 packet,err=evmibctesting.ParsePacketFromEvents(txResult.Events)
 require.NoError(t,err)
 _,ack,err:=path.RelayPacketWithResults(packet)
 require.NoError(t,err)
 var failedAck struct {Result []byte `json:"result"`; Error string `json:"error"`}
 require.NoError(t,json.Unmarshal(ack,&failedAck))
 require.NotEmpty(t,failedAck.Error)
 require.Empty(t,failedAck.Result)
 require.True(t,sourceApp.BankKeeper.GetBalance(source.GetContext(),sender,sourceDenom).Amount.Equal(amount))
 require.True(t,sourceApp.BankKeeper.GetBalance(source.GetContext(),escrow,sourceDenom).Amount.IsZero())
 require.True(t,sourceApp.BankKeeper.GetSupply(source.GetContext(),sourceDenom).Amount.Equal(sourceSupply))
 require.True(t,app.BankKeeper.GetSupply(dest.GetContext(),denom).Amount.IsZero())
 require.True(t,app.BankKeeper.GetSupply(dest.GetContext(),"yoke").Amount.Equal(yesSupply))
 require.Empty(t,source.App.GetIBCKeeper().ChannelKeeper.GetPacketCommitment(source.GetContext(),packet.GetSourcePort(),packet.GetSourceChannel(),packet.GetSequence()))
 t.Log("Forward timeout, error acknowledgement refund, commitment cleanup and exact supply verified")

}
