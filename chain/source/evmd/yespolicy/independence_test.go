package yespolicy
import("testing";"time")
func TestIndependenceAdmissionAmount(t *testing.T){
 for _,c:=range []struct{owned,want string}{{MinimumOperatorBond,"74999000000000000000000"},{"25000000000000000000000","50000000000000000000000"}}{got,e:=AdmissionAmount(c.owned);if e!=nil||got!=c.want{t.Fatalf("%s: %s %v",c.owned,got,e)}}
 for _,s:=range []string{"0","01",SupportedBond,"-1"}{if _,e:=AdmissionAmount(s);e==nil{t.Fatal("invalid ownership accepted")}}
}
func TestIndependenceReserve(t *testing.T){
 r:=NewRevolvingReserve();if r.Fund("1")==nil{t.Fatal("incorrect initial funding accepted")};if e:=r.Fund(InitialRevolvingFunding);e!=nil{t.Fatal(e)}
 a,_:=AdmissionAmount(MinimumOperatorBond);for i:=0;i<13;i++{if e:=r.Deploy(a);e!=nil{t.Fatal(e)}};if r.Available!="25013000000000000000000"{t.Fatal(r)}
 before:=r;if r.Deploy(a)==nil||r!=before{t.Fatal("overspend or mutation")}
 if e:=r.Recover(a);e!=nil{t.Fatal(e)};if e:=r.Deploy(a);e!=nil{t.Fatal(e)};if e:=r.Validate();e!=nil{t.Fatal(e)}
}
func TestIndependenceRecoveryBeforeFunding(t *testing.T){
 r:=NewRevolvingReserve();if e:=r.Recover("17");e!=nil{t.Fatal(e)};if e:=r.Fund(InitialRevolvingFunding);e!=nil{t.Fatal(e)};if e:=r.Fund("5");e!=nil{t.Fatal(e)};if e:=r.Validate();e!=nil{t.Fatal(e)}
}
func TestIndependenceNotice(t *testing.T){
 var i Inactivity;days:=func(n int64)int64{return n*int64(24*time.Hour/time.Second)}
 if e:=i.Observe(true,days(13));e!=nil{t.Fatal(e)};if i.Notice("early")==nil{t.Fatal("early notice")}
 if e:=i.Observe(true,days(1));e!=nil{t.Fatal(e)};if e:=i.Notice("notice");e!=nil{t.Fatal(e)};if i.Recoverable(){t.Fatal("early recovery")}
 if e:=i.Observe(true,days(6));e!=nil{t.Fatal(e)};if i.Recoverable(){t.Fatal("early cure expiry")}
 if e:=i.Observe(true,days(1));e!=nil{t.Fatal(e)};if !i.Recoverable(){t.Fatal("cure not completed")}
 if e:=i.Observe(false,0);e!=nil{t.Fatal(e)};if i.Recoverable()||i.NoticeID!=""||i.ElapsedSeconds!=0{t.Fatal("recovery did not reset")}
}

func TestIndependentFundingPools(t *testing.T){
 company,governance:=NewRevolvingReserve(),NewRevolvingReserve()
 if e:=company.Fund(InitialRevolvingFunding);e!=nil{t.Fatal(e)}
 if e:=governance.FundGovernance("1000");e!=nil{t.Fatal(e)}
 before:=company
 if e:=governance.Deploy("1001");e==nil||company!=before{t.Fatal("unfunded governance allocation accepted or company affected")}
 if e:=governance.Deploy("1000");e!=nil{t.Fatal(e)}
 if e:=governance.Recover("900");e!=nil{t.Fatal(e)}
 if governance.Available!="900"||company!=before{t.Fatal("recovery attributed to wrong pool")}
 if e:=governance.Deploy("900");e!=nil{t.Fatal(e)}
 if e:=governance.Validate();e!=nil{t.Fatal(e)}
}
