package yespolicy

import (
 "math/big"
 "testing"
)

func TestSupplyLedgerRecovery(t *testing.T){
 b:=big.NewInt
 s:=NewSupplyLedger(b(1000))
 if err:=s.Validate(b(1000),b(1000));err!=nil{t.Fatal(err)}
 if _,err:=s.Recover(b(1000),b(980));err==nil{t.Fatal("unfinalized loss recovered")}
 loss,err:=s.Observe(b(1000),b(980))
 if err!=nil || loss.Int64()!=20{t.Fatal("loss",loss,err)}
 if err:=s.RecordIssuance(b(100),b(1100));err!=nil{t.Fatal(err)}
 if err:=s.Validate(b(1100),b(1080));err!=nil{t.Fatal(err)}
 restored,err:=s.Recover(b(1100),b(1075))
 if err!=nil || restored.Int64()!=20{t.Fatal("recovery",restored,err)}
 if _,err:=s.Recover(b(1100),b(1095));err==nil{t.Fatal("duplicate recovery")}
 loss,err=s.Observe(b(1100),b(1095))
 if err!=nil || loss.Int64()!=5{t.Fatal("new loss",loss,err)}
 restored,err=s.Recover(b(1100),b(1095))
 if err!=nil || restored.Int64()!=5{t.Fatal("second recovery",restored,err)}
 if _,err=s.Observe(b(1100),b(1100));err!=nil{t.Fatal(err)}
 if s.Reduced!="25" || s.Restored!="25"{t.Fatal("bad cumulative recovery",s)}
 before:=s
 if _,err=s.Observe(b(1100),b(1101));err==nil || before!=s{t.Fatal("unexpected increase accepted")}
 if err=s.Validate(b(1100),b(1099));err==nil{t.Fatal("export mismatch accepted")}
}

func TestSupplyLedgerRejectsInvalid(t *testing.T){
 s:=SupplyLedger{Expected:"100",Reduced:"5",Restored:"6"}
 if err:=s.Validate(big.NewInt(100),nil);err==nil{t.Fatal("invalid restoration accepted")}
 s=NewSupplyLedger(big.NewInt(100))
 if err:=s.RecordIssuance(big.NewInt(10),big.NewInt(111));err==nil{t.Fatal("invalid issuance accepted")}
}
