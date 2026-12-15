package yespolicy

import (
 "fmt"
 "math/big"
 "time"
)

const InitialRevolvingFunding = "1000000000000000000000000"
const SupportedBond = "100000000000000000000000"
const MinimumOperatorBond = "1000000000000000000"
const MaxSupportedValidators = 100
const InactivityPeriod = 14*24*time.Hour
const CurePeriod = 7*24*time.Hour

func atomic(s string)(*big.Int,error){
 n,ok:=new(big.Int).SetString(s,10)
 if !ok||n.Sign()<0||n.String()!=s||n.BitLen()>256{return nil,fmt.Errorf("invalid atomic YES")}
 return n,nil
}

// Admission tops up operator-owned stake only, never appropriates public stake.
func AdmissionAmount(owned string)(string,error){
 n,err:=atomic(owned);if err!=nil{return "",err}
 min,_:=atomic(MinimumOperatorBond);target,_:=atomic(SupportedBond)
 if n.Cmp(min)<0||n.Cmp(target)>=0{return "",fmt.Errorf("operator self-bond outside support range")}
 return target.Sub(target,n).String(),nil
}

// Reserve tracks only escrowed treasury funds and actual matured recoveries.
// No nominal or pending principal may be credited. The adapter is responsible
// for authorization, custody, matching actual keeper events and atomic writes.
type RevolvingReserve struct{
 Available string `json:"available"`
 Funded string `json:"funded"`
 Recovered string `json:"recovered"`
 Deployed string `json:"deployed"`
}
func NewRevolvingReserve() RevolvingReserve{return RevolvingReserve{"0","0","0","0"}}
func(r RevolvingReserve) Validate()error{
 a,e:=atomic(r.Available);if e!=nil{return e};f,e:=atomic(r.Funded);if e!=nil{return e};c,e:=atomic(r.Recovered);if e!=nil{return e};d,e:=atomic(r.Deployed);if e!=nil{return e}
 if new(big.Int).Add(f,c).Cmp(new(big.Int).Add(a,d))!=0{return fmt.Errorf("revolving reserve conservation mismatch")};return nil
}
func(r *RevolvingReserve) credit(amount string,recovery,requireSeed bool)error{
 if e:=r.Validate();e!=nil{return e};n,e:=atomic(amount);if e!=nil||n.Sign()==0{return fmt.Errorf("positive credit required")}
 a,_:=atomic(r.Available);f,_:=atomic(r.Funded);c,_:=atomic(r.Recovered)
 if !recovery&&requireSeed&&f.Sign()==0{initial,_:=atomic(InitialRevolvingFunding);if n.Cmp(initial)!=0{return fmt.Errorf("initial treasury funding must equal 1,000,000 YES")}}
 a.Add(a,n);if recovery{c.Add(c,n)}else{f.Add(f,n)}
 next:=RevolvingReserve{a.String(),f.String(),c.String(),r.Deployed};if e:=next.Validate();e!=nil{return e};*r=next;return nil
}
func(r *RevolvingReserve) Fund(amount string)error{return r.credit(amount,false,true)}
// Governance receives only explicitly earmarked funds; no company seed is assumed.
func(r *RevolvingReserve) FundGovernance(amount string)error{return r.credit(amount,false,false)}
func(r *RevolvingReserve) Recover(amount string)error{return r.credit(amount,true,false)}
func(r *RevolvingReserve) Deploy(amount string)error{
 if e:=r.Validate();e!=nil{return e};n,e:=atomic(amount);if e!=nil||n.Sign()==0{return fmt.Errorf("positive deployment required")}
 a,_:=atomic(r.Available);d,_:=atomic(r.Deployed);if a.Cmp(n)<0{return fmt.Errorf("insufficient revolving reserve")}
 a.Sub(a,n);d.Add(d,n);next:=RevolvingReserve{a.String(),r.Funded,r.Recovered,d.String()};if e:=next.Validate();e!=nil{return e};*r=next;return nil
}

// Inactivity means continuously jailed or not bonded, observed on a running
// chain. A healthy observation resets both the inactivity and notice clocks.
// Caller supplies nondecreasing observed consensus time; gaps in chain progress
// must not be added to the clock.
type Inactivity struct{
 ElapsedSeconds int64 `json:"elapsed_seconds"`
 NoticeSeconds int64 `json:"notice_seconds"`
 NoticeID string `json:"notice_id,omitempty"`
}
func(i *Inactivity) Observe(inactive bool,elapsed int64)error{
 if elapsed<0||i.ElapsedSeconds<0||i.NoticeSeconds<0{return fmt.Errorf("invalid inactivity clock")}
 if !inactive{*i=Inactivity{};return nil}
 // Saturation keeps even very long inactivity bounded.
 max:=int64((InactivityPeriod+CurePeriod)/time.Second)
 if elapsed>max{elapsed=max};if i.ElapsedSeconds>max-elapsed{i.ElapsedSeconds=max}else{i.ElapsedSeconds+=elapsed}
 if i.NoticeID!=""{cure:=int64(CurePeriod/time.Second);if elapsed>cure||i.NoticeSeconds>cure-elapsed{i.NoticeSeconds=cure}else{i.NoticeSeconds+=elapsed}}
 return nil
}
func(i *Inactivity) Notice(id string)error{
 if id==""||len(id)>128||i.NoticeID!=""||i.ElapsedSeconds<int64(InactivityPeriod/time.Second){return fmt.Errorf("inactivity notice not eligible")}
 i.NoticeID=id;i.NoticeSeconds=0;return nil
}
func(i Inactivity) Recoverable()bool{return i.NoticeID!=""&&i.ElapsedSeconds>=int64(InactivityPeriod/time.Second)&&i.NoticeSeconds>=int64(CurePeriod/time.Second)}
