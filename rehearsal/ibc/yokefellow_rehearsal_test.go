// Copyright Yokefellow Inc. Licensed under Apache-2.0.
package ibc

import (
 "math/big"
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
 relay(dest,source,path.EndpointA.ChannelID,sdk.NewCoin(denom,amount))
 require.True(t,app.BankKeeper.GetSupply(dest.GetContext(),denom).Amount.IsZero())
 require.True(t,app.BankKeeper.GetBalance(dest.GetContext(),receiver,denom).Amount.IsZero())
 require.True(t,sourceApp.BankKeeper.GetBalance(source.GetContext(),escrow,sourceDenom).Amount.IsZero())
 require.True(t,sourceApp.BankKeeper.GetBalance(source.GetContext(),sender,sourceDenom).Amount.Equal(amount))
 require.True(t,sourceApp.BankKeeper.GetSupply(source.GetContext(),sourceDenom).Amount.Equal(sourceSupply))
 require.True(t,app.BankKeeper.GetSupply(dest.GetContext(),"yoke").Amount.Equal(yesSupply))
 t.Log("ERC20/bank balance parity, return escrow release and exact supply reconciliation verified")
}
