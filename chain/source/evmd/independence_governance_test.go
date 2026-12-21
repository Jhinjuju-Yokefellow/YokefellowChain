package evmd

import (
 "strings"
 "testing"

 "github.com/cosmos/cosmos-sdk/codec"
 codectypes "github.com/cosmos/cosmos-sdk/codec/types"
 govv1 "github.com/cosmos/cosmos-sdk/x/gov/types/v1"
 govlegacy "github.com/cosmos/cosmos-sdk/x/gov/types/v1beta1"
)

func TestYokefellowIndependenceGovernanceCodec(t *testing.T){
 reg:=codectypes.NewInterfaceRegistry()
 amino:=codec.NewLegacyAmino()
 govlegacy.RegisterInterfaces(reg);govv1.RegisterInterfaces(reg);govlegacy.RegisterLegacyAminoCodec(amino)
 registerIndependenceCodec(reg,amino)
 p:=&AdmitIndependentValidatorProposal{Title:"Admit independent operator",Description:"Disposable governance fixture",Validator:"yokevaloper1test",ConsentId:strings.Repeat("a",64),AmountYoke:"74999000000000000000000"}
 if err:=p.ValidateBasic();err!=nil{t.Fatal(err)}
 a,err:=codectypes.NewAnyWithValue(p);if err!=nil{t.Fatal(err)}
 if a.TypeUrl!="/yokefellow.independence.v1.AdmitIndependentValidatorProposal"{t.Fatal(a.TypeUrl)}
 c:=codec.NewProtoCodec(reg)
 msg:=&govv1.MsgExecLegacyContent{Content:a,Authority:"test-authority"}
 raw,err:=c.MarshalJSON(msg);if err!=nil{t.Fatal(err)}
 var decoded govv1.MsgExecLegacyContent
 if err:=c.UnmarshalJSON(raw,&decoded);err!=nil{t.Fatal(err)}
 content,err:=govv1.LegacyContentFromMessage(&decoded);if err!=nil{t.Fatal(err)}
 q,ok:=content.(*AdmitIndependentValidatorProposal)
 if !ok||q.ConsentId!=p.ConsentId||q.AmountYoke!=p.AmountYoke||q.Validator!=p.Validator||q.ProposalRoute()!=independenceGovRoute||q.ValidateBasic()!=nil{t.Fatal("proposal did not round trip")}
 for _,amount:=range []string{"0","-1","01","75000000000000000000000","100000000000000000000000"}{
  bad:=*p;bad.AmountYoke=amount;if bad.ValidateBasic()==nil{t.Fatalf("accepted invalid amount %q",amount)}
 }
}
