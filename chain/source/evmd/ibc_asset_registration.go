// Copyright Yokefellow Inc. Licensed under Apache-2.0.
package evmd

import (
 "crypto/sha256"
 "encoding/hex"
 "fmt"
 "regexp"
 "strings"

 "github.com/cosmos/cosmos-sdk/codec"
 codectypes "github.com/cosmos/cosmos-sdk/codec/types"
 sdk "github.com/cosmos/cosmos-sdk/types"
 banktypes "github.com/cosmos/cosmos-sdk/x/bank/types"
 govlegacy "github.com/cosmos/cosmos-sdk/x/gov/types/v1beta1"
 evmibc "github.com/cosmos/evm/ibc"
 erc20types "github.com/cosmos/evm/x/erc20/types"
 transfertypes "github.com/cosmos/ibc-go/v11/modules/apps/transfer/types"
 channeltypes "github.com/cosmos/ibc-go/v11/modules/core/04-channel/types"
 connectiontypes "github.com/cosmos/ibc-go/v11/modules/core/03-connection/types"
 ibcexported "github.com/cosmos/ibc-go/v11/modules/core/exported"
 ibctm "github.com/cosmos/ibc-go/v11/modules/light-clients/07-tendermint"
 "github.com/ethereum/go-ethereum/common"
)

const ibcAssetRoute = "yokefellowasset"
const ibcAssetMetadataURI = "urn:yokefellow:ibc-asset:v1"
const injectiveUSDCAddress = "0xa00c59ff5a080d2b954d0c75e46e22a0c371235a"
const ibcAssetRegistryPrefix = "ibcasset/v1/"
var (
 ibcAssetChannelPattern = regexp.MustCompile("^channel-(0|[1-9][0-9]{0,19})$")
 ibcAssetConnectionPattern = regexp.MustCompile("^connection-(0|[1-9][0-9]{0,19})$")
 ibcAssetClientPattern = regexp.MustCompile("^07-tendermint-(0|[1-9][0-9]{0,19})$")
 ibcAssetChainPattern = regexp.MustCompile("^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$")
 ibcAssetSymbolPattern = regexp.MustCompile("^[A-Z][A-Z0-9]{2,11}$")
 ibcAssetHashPattern = regexp.MustCompile("^[0-9a-f]{64}$")
 ibcAssetVoucherPattern = regexp.MustCompile("^ibc/[0-9A-F]{64}$")
)
var _ govlegacy.Content = (*RegisterIBCAssetProposal)(nil)

func init(){ govlegacy.RegisterProposalType("YokefellowRegisterIBCAsset") }
func (*RegisterIBCAssetProposal) ProposalRoute() string { return ibcAssetRoute }
func (*RegisterIBCAssetProposal) ProposalType() string { return "YokefellowRegisterIBCAsset" }
func (p *RegisterIBCAssetProposal) ValidateBasic() error {
 if p == nil {return fmt.Errorf("nil asset proposal")}
 if err:=govlegacy.ValidateAbstract(p);err!=nil{return err}
 if !ibcAssetVoucherPattern.MatchString(p.DestinationDenom)||!ibcAssetChainPattern.MatchString(p.SourceChainId)||
 p.SourceChainId=="yokefellow-1"||!ibcAssetChannelPattern.MatchString(p.LocalChannelId)||!ibcAssetChannelPattern.MatchString(p.SourceChannelId)||
 !ibcAssetConnectionPattern.MatchString(p.ConnectionId)||!ibcAssetClientPattern.MatchString(p.ClientId) {
  return fmt.Errorf("explicit direct IBC route required")
 }
 if err:=sdk.ValidateDenom(p.SourceDenom);err!=nil{return err}
 if strings.HasPrefix(strings.ToLower(p.SourceDenom),"ibc/")||strings.HasPrefix(p.SourceDenom,"transfer/")||p.SourceDenom=="yoke"||strings.EqualFold(p.SourceDenom,"tusd"){return fmt.Errorf("native source asset required; multi-hop and disposable assets prohibited")}
 if !ibcAssetSymbolPattern.MatchString(p.Symbol)||p.Symbol=="YES"||p.Symbol=="YOKE"||p.Symbol=="TUSD"||p.Symbol=="UTUSD"||strings.TrimSpace(p.Name)!=p.Name||len(p.Name)<3||len(p.Name)>80||p.Decimals==0||p.Decimals>18 {
  return fmt.Errorf("invalid or reserved asset metadata")
 }
 if !ibcAssetHashPattern.MatchString(p.EvidenceSha256)||p.EvidenceSha256==strings.Repeat("0",64){return fmt.Errorf("nonzero reviewed evidence SHA-256 required")}
 trace:=transfertypes.Denom{Base:p.SourceDenom,Trace:[]transfertypes.Hop{transfertypes.NewHop("transfer",p.LocalChannelId)}}
 if trace.IBCDenom()!=p.DestinationDenom{return fmt.Errorf("destination denom does not match exact source trace")}
 // Reserve the settlement symbol for the actual Circle-issued Injective asset.
 // Address comparison is case-insensitive, but the bank denom and trace above
 // are case-sensitive and must be independently checked against Injective.
 if p.Symbol=="USDC" && (p.SourceChainId!="injective-1"||!strings.EqualFold(p.SourceDenom,"erc20:"+injectiveUSDCAddress)||p.Decimals!=6){
  return fmt.Errorf("USDC requires the canonical Injective source and six decimals")
 }
 if p.SourceChainId=="injective-1" && strings.EqualFold(p.SourceDenom,"erc20:"+injectiveUSDCAddress) && p.Symbol!="USDC"{
  return fmt.Errorf("canonical Injective USDC must use USDC metadata")
 }
 return p.metadata().Validate()
}
func (p *RegisterIBCAssetProposal) metadata() banktypes.Metadata {
 return banktypes.Metadata{
  Description:"Governance-reviewed direct IBC voucher; evidence digest is not independent proof of issuer backing.",
  Base:p.DestinationDenom,Display:p.Symbol,Name:p.Name,Symbol:p.Symbol,
  DenomUnits:[]*banktypes.DenomUnit{{Denom:p.DestinationDenom,Exponent:0},{Denom:p.Symbol,Exponent:p.Decimals}},
  URI:ibcAssetMetadataURI,URIHash:p.EvidenceSha256,
 }
}
func registerIBCAssetCodec(reg codectypes.InterfaceRegistry, amino *codec.LegacyAmino){
 reg.RegisterImplementations((*govlegacy.Content)(nil),&RegisterIBCAssetProposal{})
 amino.RegisterConcrete(&RegisterIBCAssetProposal{},"yokefellow/RegisterIBCAsset",nil)
}
func (app *EVMD) ibcAssetGovHandler(ctx sdk.Context, content govlegacy.Content) error{
 p,ok:=content.(*RegisterIBCAssetProposal)
 if !ok{return fmt.Errorf("unsupported Yokefellow asset proposal")}
 if err:=p.ValidateBasic();err!=nil{return err}
 if ctx.ChainID()!="yokefellow-1"{return fmt.Errorf("asset registration requires production chain identity")}
 // Explicit cache makes registration all-or-nothing; SDK governance also
 // executes its proposal messages in a cache. Invalid proposals never halt.
 cache,write:=ctx.CacheContext()
 if err:=app.registerIBCAsset(cache,p);err!=nil{return err}
 write()
 return nil
}
func assetSymbolKey(symbol string)[]byte{return []byte(ibcAssetRegistryPrefix+"symbol/"+symbol)}
func assetSourceKey(chain,denom string)[]byte{
 // Preserve bank denomination case for provenance. For Injective USDC,
 // canonicalize the address only for duplicate detection, not trace hashing.
 if chain=="injective-1"&&strings.EqualFold(denom,"erc20:"+injectiveUSDCAddress){denom="erc20:"+injectiveUSDCAddress}
 h:=sha256.Sum256([]byte(chain+"\x00"+denom))
 return []byte(ibcAssetRegistryPrefix+"source/"+hex.EncodeToString(h[:]))
}
func (app *EVMD) registerIBCAsset(ctx sdk.Context,p *RegisterIBCAssetProposal)error{
 store:=ctx.KVStore(app.keys[exchangeStoreKey])
 if store.Has(assetSymbolKey(p.Symbol))||store.Has(assetSourceKey(p.SourceChainId,p.SourceDenom))||store.Has([]byte(ibcAssetRegistryPrefix+"denom/"+p.DestinationDenom)){
  return fmt.Errorf("asset source, symbol or denomination already approved")
 }
 trace,err:=evmibc.GetDenom(app.TransferKeeper,ctx,p.DestinationDenom)
 if err!=nil{return fmt.Errorf("existing IBC trace required: %w",err)}
 if trace.Base!=p.SourceDenom||len(trace.Trace)!=1||trace.Trace[0].PortId!="transfer"||trace.Trace[0].ChannelId!=p.LocalChannelId||trace.IBCDenom()!=p.DestinationDenom{return fmt.Errorf("stored trace mismatch")}
 channel,found:=app.IBCKeeper.ChannelKeeper.GetChannel(ctx,"transfer",p.LocalChannelId)
 if !found||channel.State!=channeltypes.OPEN||channel.Ordering!=channeltypes.UNORDERED||channel.Version!="ics20-1"||channel.Counterparty.PortId!="transfer"||channel.Counterparty.ChannelId!=p.SourceChannelId||len(channel.ConnectionHops)!=1||channel.ConnectionHops[0]!=p.ConnectionId{return fmt.Errorf("open direct ICS-20 channel mismatch")}
 conn,found:=app.IBCKeeper.ConnectionKeeper.GetConnection(ctx,p.ConnectionId)
 if !found||conn.State!=connectiontypes.OPEN||conn.ClientId!=p.ClientId{return fmt.Errorf("open IBC connection mismatch")}
 client,found:=app.IBCKeeper.ClientKeeper.GetClientState(ctx,p.ClientId)
 tm,ok:=client.(*ibctm.ClientState)
 if !found||!ok||tm.ChainId!=p.SourceChainId||app.IBCKeeper.ClientKeeper.GetClientStatus(ctx,p.ClientId)!=ibcexported.Active{return fmt.Errorf("active Tendermint client mismatch")}
 supply:=app.BankKeeper.GetSupply(ctx,p.DestinationDenom).Amount
 yesSupply:=app.BankKeeper.GetSupply(ctx,"yoke").Amount
 if !supply.IsPositive(){return fmt.Errorf("receive actual IBC voucher before metadata registration")}
 if old,found:=app.BankKeeper.GetDenomMetaData(ctx,p.DestinationDenom);found&&old.URI==ibcAssetMetadataURI{return fmt.Errorf("previously approved metadata cannot be overwritten")}
 k:=&app.Erc20Keeper
 if !k.IsERC20Enabled(ctx){return fmt.Errorf("ERC20 module disabled")}
 expected,err:=erc20types.NewTokenPairSTRv2(p.DestinationDenom)
 if err!=nil{return err}
 addr:=expected.GetERC20Contract()
 if addr==(common.Address{})||addr==common.HexToAddress("0x0901")||k.IsNativePrecompileAvailable(ctx,addr){return fmt.Errorf("reserved ERC20 address")}
 for _,a:=range app.EVMKeeper.GetParams(ctx).ActiveStaticPrecompiles{if common.HexToAddress(a)==addr{return fmt.Errorf("static precompile collision")}}
 pair,found:=k.GetTokenPair(ctx,k.GetTokenPairID(ctx,p.DestinationDenom))
 if !found{
  if k.IsERC20Registered(ctx,addr)||k.IsDynamicPrecompileAvailable(ctx,addr)||app.EVMKeeper.GetAccount(ctx,addr)!=nil||len(app.BankKeeper.GetAllBalances(ctx,sdk.AccAddress(addr.Bytes())))!=0{return fmt.Errorf("ERC20 interface collision")}
  registered,err:=k.RegisterERC20Extension(ctx,p.DestinationDenom)
  if err!=nil{return err}
  pair=*registered
 }
 if pair.Denom!=p.DestinationDenom||pair.GetERC20Contract()!=addr||!pair.Enabled||!pair.IsNativeCoin()||!k.IsDynamicPrecompileAvailable(ctx,addr){return fmt.Errorf("existing pair is not the expected bank-backed interface")}
 app.BankKeeper.SetDenomMetaData(ctx,p.metadata())
 if !app.BankKeeper.GetSupply(ctx,p.DestinationDenom).Amount.Equal(supply)||!app.BankKeeper.GetSupply(ctx,"yoke").Amount.Equal(yesSupply){return fmt.Errorf("registration changed monetary supply")}
 store.Set(assetSymbolKey(p.Symbol),[]byte(p.DestinationDenom))
 store.Set(assetSourceKey(p.SourceChainId,p.SourceDenom),[]byte(p.DestinationDenom))
 store.Set([]byte(ibcAssetRegistryPrefix+"denom/"+p.DestinationDenom),[]byte(p.EvidenceSha256))
 ctx.EventManager().EmitEvent(sdk.NewEvent("yokefellow_ibc_asset_registered",sdk.NewAttribute("denom",p.DestinationDenom),sdk.NewAttribute("erc20",addr.Hex()),sdk.NewAttribute("source_chain",p.SourceChainId),sdk.NewAttribute("source_denom",p.SourceDenom),sdk.NewAttribute("channel",p.LocalChannelId),sdk.NewAttribute("evidence_sha256",p.EvidenceSha256)))
 return nil
}
func (app *EVMD) requireApprovedSettlementAsset(ctx sdk.Context,denom string)error{
 store:=ctx.KVStore(app.keys[exchangeStoreKey])
 if string(store.Get(assetSymbolKey("USDC")))!=denom{return fmt.Errorf("mainnet YES market requires governance-registered Injective USDC")}
 m,found:=app.BankKeeper.GetDenomMetaData(ctx,denom)
 if !found||m.URI!=ibcAssetMetadataURI||m.Symbol!="USDC"||m.Display!="USDC"||len(m.DenomUnits)!=2||m.DenomUnits[1].Exponent!=6||string(store.Get([]byte(ibcAssetRegistryPrefix+"denom/"+denom)))!=m.URIHash{return fmt.Errorf("registered settlement metadata mismatch")}
 k:=&app.Erc20Keeper
 expected,err:=erc20types.NewTokenPairSTRv2(denom)
 if err!=nil{return err}
 pair,found:=k.GetTokenPair(ctx,k.GetTokenPairID(ctx,denom))
 if !found||!pair.Enabled||!pair.IsNativeCoin()||pair.GetERC20Contract()!=expected.GetERC20Contract()||!k.IsDynamicPrecompileAvailable(ctx,pair.GetERC20Contract()){return fmt.Errorf("registered settlement interface unavailable")}
 return nil
}
