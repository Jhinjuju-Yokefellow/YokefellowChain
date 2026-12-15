package evmd

import (
 "fmt"
 "strings"

 sdkmath "cosmossdk.io/math"
 "github.com/cosmos/cosmos-sdk/codec"
 codectypes "github.com/cosmos/cosmos-sdk/codec/types"
 sdk "github.com/cosmos/cosmos-sdk/types"
 govlegacy "github.com/cosmos/cosmos-sdk/x/gov/types/v1beta1"
 "github.com/cosmos/evm/evmd/yespolicy"
)
const independenceGovRoute="yokefellowindependence"
var _ govlegacy.Content=(*AdmitIndependentValidatorProposal)(nil)
func init(){govlegacy.RegisterProposalType("YokefellowAdmitIndependentValidator")}
func(*AdmitIndependentValidatorProposal) ProposalRoute()string{return independenceGovRoute}
func(*AdmitIndependentValidatorProposal) ProposalType()string{return "YokefellowAdmitIndependentValidator"}
func(p *AdmitIndependentValidatorProposal) ValidateBasic()error{
 if p==nil{return fmt.Errorf("nil independence proposal")}
 if err:=govlegacy.ValidateAbstract(p);err!=nil{return err}
 if !independenceID.MatchString(p.ConsentId)||p.ConsentId==strings.Repeat("0",64)||len(p.Validator)==0||len(p.Validator)>128||strings.TrimSpace(p.Validator)!=p.Validator{return fmt.Errorf("invalid validator or consent ID")}
 n,ok:=sdkmath.NewIntFromString(p.AmountYoke)
 cap,_:=sdkmath.NewIntFromString(yespolicy.SupportedBond)
 if !ok||!n.IsPositive()||n.String()!=p.AmountYoke||!n.LT(cap){return fmt.Errorf("invalid supported amount")}
 return nil
}
func registerIndependenceCodec(reg codectypes.InterfaceRegistry,amino *codec.LegacyAmino){
 reg.RegisterImplementations((*govlegacy.Content)(nil),&AdmitIndependentValidatorProposal{})
 amino.RegisterConcrete(&AdmitIndependentValidatorProposal{},"yokefellow/AdmitIndependentValidator",nil)
}
func(app *EVMD) independenceGovHandler(ctx sdk.Context,content govlegacy.Content)error{
 p,ok:=content.(*AdmitIndependentValidatorProposal);if !ok{return fmt.Errorf("unsupported independence proposal")}
 if err:=p.ValidateBasic();err!=nil{return err}
 if ctx.ChainID()!="yokefellow-1"{return fmt.Errorf("independence governance unavailable")}
 cache,write:=ctx.CacheContext()
 c,err:=app.foundingConfig(cache);if err!=nil{return err};if c==nil{return fmt.Errorf("missing founding configuration")}
 var consent independenceConsent
 found,err:=app.independenceRead(cache,independenceKey("consent",p.ConsentId),&consent);if err!=nil{return err}
 if !found||consent.Amount!=p.AmountYoke||consent.Validator!=p.Validator||consent.Pool!=governancePool{return fmt.Errorf("proposal does not match governance-pool consent")}
 if err:=app.admitIndependence(cache,c,p.ConsentId,p.Validator,governancePool);err!=nil{return err}
 write();return nil
}
