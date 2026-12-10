package evmd

import (
 "strings"
 "testing"

 "github.com/cosmos/cosmos-sdk/codec"
 codectypes "github.com/cosmos/cosmos-sdk/codec/types"
 govv1 "github.com/cosmos/cosmos-sdk/x/gov/types/v1"
 govlegacy "github.com/cosmos/cosmos-sdk/x/gov/types/v1beta1"
 transfertypes "github.com/cosmos/ibc-go/v11/modules/apps/transfer/types"
)
func ibcAssetFixture()*RegisterIBCAssetProposal{
 p:=&RegisterIBCAssetProposal{Title:"Register USDC",Description:"Disposable test fixture, not approval",SourceChainId:"injective-1",LocalChannelId:"channel-7",SourceChannelId:"channel-8",SourceDenom:"erc20:"+injectiveUSDCAddress,ConnectionId:"connection-1",ClientId:"07-tendermint-2",Name:"USD Coin",Symbol:"USDC",Decimals:6,EvidenceSha256:strings.Repeat("a",64)}
 p.DestinationDenom=transfertypes.Denom{Base:p.SourceDenom,Trace:[]transfertypes.Hop{transfertypes.NewHop("transfer",p.LocalChannelId)}}.IBCDenom()
 return p
}
func TestYokefellowIBCAssetValidation(t *testing.T){
 p:=ibcAssetFixture()
 if err:=p.ValidateBasic();err!=nil{t.Fatal(err)}
 m:=p.metadata();if m.Base!=p.DestinationDenom||m.Symbol!="USDC"||m.DenomUnits[1].Exponent!=6||m.URIHash!=p.EvidenceSha256{t.Fatal("wrong metadata")}
 for name,edit:=range map[string]func(*RegisterIBCAssetProposal){
 "wrong trace":func(p *RegisterIBCAssetProposal){p.LocalChannelId="channel-9"},
 "wrong chain":func(p *RegisterIBCAssetProposal){p.SourceChainId="other-1"},
 "wrong decimals":func(p *RegisterIBCAssetProposal){p.Decimals=18},
 "wrong source":func(p *RegisterIBCAssetProposal){p.SourceDenom="erc20:0x1111111111111111111111111111111111111111"},
 "fake asset":func(p *RegisterIBCAssetProposal){p.SourceDenom="tusd"},
 "zero evidence":func(p *RegisterIBCAssetProposal){p.EvidenceSha256=strings.Repeat("0",64)},
 "wrong symbol":func(p *RegisterIBCAssetProposal){p.Symbol="USD"},
 "bad client":func(p *RegisterIBCAssetProposal){p.ClientId="08-wasm-0"},
 }{t.Run(name,func(t *testing.T){q:=ibcAssetFixture();edit(q);if q.ValidateBasic()==nil{t.Fatal("invalid proposal accepted")}})}
 // A different source asset may be reviewed without a new software upgrade.
 other:=ibcAssetFixture();other.SourceChainId="example-1";other.SourceDenom="uother";other.Symbol="OTHER";other.Name="Other asset";other.DestinationDenom=transfertypes.Denom{Base:other.SourceDenom,Trace:[]transfertypes.Hop{transfertypes.NewHop("transfer",other.LocalChannelId)}}.IBCDenom()
 if err:=other.ValidateBasic();err!=nil{t.Fatal(err)}
 if string(assetSourceKey("injective-1","erc20:"+strings.ToUpper(injectiveUSDCAddress)))!=string(assetSourceKey("injective-1","erc20:"+injectiveUSDCAddress)){t.Fatal("duplicate source alias")}
}
func TestYokefellowIBCAssetGovernanceCodec(t *testing.T){
 reg:=codectypes.NewInterfaceRegistry()
 amino:=codec.NewLegacyAmino()
 govlegacy.RegisterInterfaces(reg);govv1.RegisterInterfaces(reg);govlegacy.RegisterLegacyAminoCodec(amino)
 registerIBCAssetCodec(reg,amino)
 p:=ibcAssetFixture()
 any,err:=codectypes.NewAnyWithValue(p);if err!=nil{t.Fatal(err)}
 if any.TypeUrl!="/yokefellow.asset.v1.RegisterIBCAssetProposal"{t.Fatalf("unexpected type %s",any.TypeUrl)}
 c:=codec.NewProtoCodec(reg)
 msg:=&govv1.MsgExecLegacyContent{Content:any,Authority:"test-authority"}
 raw,err:=c.MarshalJSON(msg);if err!=nil{t.Fatal(err)}
 var decoded govv1.MsgExecLegacyContent
 if err:=c.UnmarshalJSON(raw,&decoded);err!=nil{t.Fatal(err)}
 content,err:=govv1.LegacyContentFromMessage(&decoded);if err!=nil{t.Fatal(err)}
 actual,ok:=content.(*RegisterIBCAssetProposal)
 if !ok||actual.DestinationDenom!=p.DestinationDenom||actual.ProposalRoute()!=ibcAssetRoute||actual.ValidateBasic()!=nil{t.Fatal("governance proposal did not round trip")}
}
