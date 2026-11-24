package yespolicy

import (
 "fmt"
 "math/big"
)

// SupplyLedger records finalized net reductions of native bank supply.
// Expected is the last finalized supply plus explicitly authorized minting in
// the current block. It is never reset from an arbitrary current balance.
type SupplyLedger struct {
 Expected string `json:"expected_ayes"`
 Reduced string `json:"reduced_ayes"`
 Restored string `json:"restored_ayes"`
}

func NewSupplyLedger(initial *big.Int) SupplyLedger {
 return SupplyLedger{Expected:initial.String(),Reduced:"0",Restored:"0"}
}

func (s SupplyLedger) values()(expected,reduced,restored *big.Int,err error){
 vals:=[]string{s.Expected,s.Reduced,s.Restored}
 n:=make([]*big.Int,3)
 for i,v:=range vals{
  x,ok:=new(big.Int).SetString(v,10)
  if !ok || x.Sign()<0 || x.String()!=v{return nil,nil,nil,fmt.Errorf("invalid YES supply ledger")}
  n[i]=x
 }
 if n[2].Cmp(n[1])>0{return nil,nil,nil,fmt.Errorf("YES recovery exceeds recorded reduction")}
 return n[0],n[1],n[2],nil
}

func (s SupplyLedger) Validate(gross,actual *big.Int) error {
 expected,reduced,restored,err:=s.values()
 if err!=nil{return err}
 if gross==nil || gross.Sign()<0 || gross.Cmp(integer(MaxSupplyFellows))>0{return fmt.Errorf("invalid scheduled YES issuance")}
 pending:=new(big.Int).Sub(reduced,restored)
 if new(big.Int).Add(expected,pending).Cmp(gross)!=0{return fmt.Errorf("YES issuance and supply ledger disagree")}
 if actual!=nil && actual.Cmp(expected)!=0{return fmt.Errorf("YES actual supply differs from finalized ledger")}
 return nil
}

func (s *SupplyLedger) RecordIssuance(amount,newGross *big.Int) error{
 if amount==nil || amount.Sign()<=0{return fmt.Errorf("invalid scheduled mint")}
 if err:=s.Validate(new(big.Int).Sub(newGross,amount),nil);err!=nil{return err}
 expected,_,_,_:=s.values()
 next:=*s
 next.Expected=expected.Add(expected,amount).String()
 if err:=next.Validate(newGross,nil);err!=nil{return err}
 *s=next
 return nil
}

// Observe runs after all block modules and transactions settle. Net increases
// without explicit authorization halt the candidate rather than silently
// generating recovery credit or ignoring supply drift.
func(s *SupplyLedger) Observe(gross,actual *big.Int)(*big.Int,error){
 if err:=s.Validate(gross,nil);err!=nil{return nil,err}
 expected,reduced,_,_:=s.values()
 if actual==nil || actual.Sign()<0 || actual.Cmp(expected)>0{return nil,fmt.Errorf("unexpected native YES supply increase")}
 loss:=new(big.Int).Sub(expected,actual)
 next:=*s
 next.Expected=actual.String()
 next.Reduced=reduced.Add(reduced,loss).String()
 if err:=next.Validate(gross,actual);err!=nil{return nil,err}
 *s=next
 return loss,nil
}

// Recover returns only previously finalized, still-unrestored reductions.
// The actual in-block balance must not exceed the authorized expectation.
// No new reduction from the current block can be recovered until finalized.
func(s *SupplyLedger) Recover(gross,actual *big.Int)(*big.Int,error){
 if err:=s.Validate(gross,nil);err!=nil{return nil,err}
 expected,reduced,restored,_:=s.values()
 if actual==nil || actual.Sign()<0 || actual.Cmp(expected)>0{return nil,fmt.Errorf("unexpected native YES supply before recovery")}
 amount:=new(big.Int).Sub(reduced,restored)
 if amount.Sign()==0{return nil,fmt.Errorf("no finalized YES reduction available for recovery")}
 next:=*s
 next.Expected=expected.Add(expected,amount).String()
 next.Restored=restored.Add(restored,amount).String()
 if err:=next.Validate(gross,nil);err!=nil{return nil,err}
 *s=next
 return amount,nil
}
