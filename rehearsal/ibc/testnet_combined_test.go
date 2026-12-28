// Disposable two-chain fixture exercising the real combined upgrade handler.
package ibc

import (
    "encoding/json"
    "strings"
    "testing"
    "time"

    "cosmossdk.io/core/header"
    sdkmath "cosmossdk.io/math"
    sdk "github.com/cosmos/cosmos-sdk/types"
    minttypes "github.com/cosmos/cosmos-sdk/x/mint/types"
    upgradetypes "github.com/cosmos/cosmos-sdk/x/upgrade/types"
    "github.com/cosmos/evm/evmd"
    "github.com/cosmos/evm/evmd/tests/integration"
    evmibctesting "github.com/cosmos/evm/testutil/ibc"
    erc20types "github.com/cosmos/evm/x/erc20/types"
    evmtypes "github.com/cosmos/evm/x/vm/types"
    transfertypes "github.com/cosmos/ibc-go/v11/modules/apps/transfer/types"
    ibctesting "github.com/cosmos/ibc-go/v11/testing"
    "github.com/stretchr/testify/require"
)

func TestYokefellowCombinedSettlementIBC(t *testing.T) {
    const sourceDenom = "erc20:0x0C382e685bbeeFE5d3d9C29e29E341fEE8E84C5d"
    const voucher = "ibc/2547906198C60129474CC58DEA82084E5B6D39E993D29E345D83925C2B988A7F"
    amount := sdkmath.NewInt(1_000_000)
    coord := &evmibctesting.Coordinator{T:t,CurrentTime:time.Date(2020,1,2,0,0,0,0,time.UTC),Chains:map[string]*evmibctesting.TestChain{}}
    previous := ibctesting.DefaultTestingAppInit
    defer func(){ibctesting.DefaultTestingAppInit=previous}()
    evmtypes.NewEVMConfigurator().ResetTestConfig()
    ibctesting.DefaultTestingAppInit=integration.SetupEvmd
    dest:=evmibctesting.NewTestChain(t,true,coord,"yokefellow-testnet-2")
    coord.Chains[dest.ChainID]=dest
    ibctesting.DefaultTestingAppInit=ibctesting.SetupTestingApp
    source:=evmibctesting.NewTestChain(t,false,coord,"injective-888")
    coord.Chains[source.ChainID]=source
    app:=dest.App.(*evmd.EVMD)
    sourceApp:=source.GetSimApp()
    sender:=source.SenderAccount.GetAddress()
    receiver:=dest.SenderAccount.GetAddress()
    coins:=sdk.NewCoins(sdk.NewCoin(sourceDenom,amount))
    require.NoError(t,sourceApp.BankKeeper.MintCoins(source.GetContext(),minttypes.ModuleName,coins))
    require.NoError(t,sourceApp.BankKeeper.SendCoinsFromModuleToAccount(source.GetContext(),minttypes.ModuleName,sender,coins))
    source.NextBlock()
    dest.NextBlock()
    // The upstream test helper deliberately overwrites the channel counter
    // with process-unique IDs by default. Disable that behavior so this
    // fixture tests the actual approved route, not a substitute voucher.
    path:=evmibctesting.NewTransferPath(dest,source).DisableUniqueChannelIDs()
    path.SetupConnections()
    _,localExists:=app.IBCKeeper.ChannelKeeper.GetChannel(dest.GetContext(),"transfer","channel-0")
    _,remoteExists:=sourceApp.IBCKeeper.ChannelKeeper.GetChannel(source.GetContext(),"transfer","channel-77200")
    require.False(t,localExists)
    require.False(t,remoteExists)
    app.IBCKeeper.ChannelKeeper.SetNextChannelSequence(dest.GetContext(),0)
    sourceApp.IBCKeeper.ChannelKeeper.SetNextChannelSequence(source.GetContext(),77200)
    path.CreateChannels()
    t.Logf("fixture path: local %s/%s/%s, remote %s/%s/%s",path.EndpointA.ClientID,path.EndpointA.ConnectionID,path.EndpointA.ChannelID,path.EndpointB.ClientID,path.EndpointB.ConnectionID,path.EndpointB.ChannelID)
    require.Equal(t,"channel-0",path.EndpointA.ChannelID)
    require.Equal(t,"channel-77200",path.EndpointB.ChannelID)
    require.Equal(t,"connection-0",path.EndpointA.ConnectionID)
    require.Equal(t,"07-tendermint-0",path.EndpointA.ClientID)
    trace:=transfertypes.Denom{Base:sourceDenom,Trace:[]transfertypes.Hop{transfertypes.NewHop("transfer",path.EndpointA.ChannelID)}}
    require.Equal(t,voucher,trace.IBCDenom())
    msg:=transfertypes.NewMsgTransfer("transfer",path.EndpointB.ChannelID,sdk.NewCoin(sourceDenom,amount),sender.String(),receiver.String(),dest.GetTimeoutHeight(),0,"")
    res,err:=source.SendMsgs(msg)
    require.NoError(t,err)
    packet,err:=evmibctesting.ParsePacketFromEvents(res.Events)
    require.NoError(t,err)
    _,ack,err:=path.RelayPacketWithResults(packet)
    require.NoError(t,err)
    var decoded struct{Result []byte `json:"result"`; Error string `json:"error"`}
    require.NoError(t,json.Unmarshal(ack,&decoded))
    require.NotEmpty(t,decoded.Result)
    require.Empty(t,decoded.Error)
    ctx:=dest.GetContext()
    // GetContext uses NewContextLegacy, which populates Comet's header but
    // not the SDK's header.Info. Actual FinalizeBlock supplies both.
    // Mirror the real current header, rather than invent an upgrade height.
    require.Positive(t,ctx.BlockHeight())
    ctx=ctx.WithHeaderInfo(header.Info{Height:ctx.BlockHeight(), Time:ctx.BlockTime(), ChainID:ctx.ChainID()})
    require.True(t,app.BankKeeper.GetBalance(ctx,receiver,voucher).Amount.Equal(amount))
    yesSupply:=app.BankKeeper.GetSupply(ctx,"yoke").Amount
    voucherSupply:=app.BankKeeper.GetSupply(ctx,voucher).Amount
    digest:=strings.Repeat("b",64)
    plan:=upgradetypes.Plan{Name:"yokefellow-testnet-maintenance-settlement-v1", Height:ctx.HeaderInfo().Height, Info:"yokefellow-testnet-usdc-evidence-sha256="+digest}
    require.Positive(t,plan.Height)
    require.NoError(t,app.UpgradeKeeper.ScheduleUpgrade(ctx,plan))
    require.NoError(t,app.UpgradeKeeper.ApplyUpgrade(ctx,plan))
    for _,event:=range ctx.EventManager().Events(){
        if strings.HasPrefix(event.Type,"yokefellow_testnet_usdc_") || event.Type=="yokefellow_ibc_asset_registered" { t.Logf("registration event: %+v",event) }
    }
    metadata,found:=app.BankKeeper.GetDenomMetaData(ctx,voucher)
    require.True(t,found)
    require.Equal(t,"Testnet USD Coin",metadata.Name)
    require.Equal(t,"USDC",metadata.Symbol)
    require.Equal(t,uint32(6),metadata.DenomUnits[1].Exponent)
    require.Equal(t,digest,metadata.URIHash)
    require.True(t,app.BankKeeper.GetSupply(ctx,"yoke").Amount.Equal(yesSupply))
    require.True(t,app.BankKeeper.GetSupply(ctx,voucher).Amount.Equal(voucherSupply))
    pair,err:=erc20types.NewTokenPairSTRv2(voucher)
    require.NoError(t,err)
    require.True(t,app.Erc20Keeper.IsDynamicPrecompileAvailable(ctx,pair.GetERC20Contract()))
    t.Log("Combined handler registered the exact proved voucher without changing supply")
}
