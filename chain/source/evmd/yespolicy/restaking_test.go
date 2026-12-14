package yespolicy
import("math/big";"testing")
func TestRestake(t *testing.T){
 for _,c:=range []struct{r int64;p int;b,l int64}{
 {1000,0,0,1000},{1000,50,500,500},{1000,60,600,400},{1000,100,1000,0},{11,50,5,6},{1,99,0,1},{0,100,0,0},
 }{r:=big.NewInt(c.r);b,l,e:=PlanRestake(r,c.p);if e!=nil||b.Int64()!=c.b||l.Int64()!=c.l||r.Int64()!=c.r{t.Fatalf("unexpected result %+v",c)}}
 for _,p:=range []int{-1,101}{if _,_,e:=PlanRestake(big.NewInt(1),p);e==nil{t.Fatal("invalid percentage accepted")}}
 if _,_,e:=PlanRestake(big.NewInt(-1),50);e==nil{t.Fatal("negative rewards accepted")}
 r,_:=new(big.Int).SetString("1000000000000000000000001",10)
 b,l,e:=PlanRestake(r,60)
 if e!=nil||b.String()!="600000000000000000000000"||l.String()!="400000000000000000000001"{t.Fatal("precision lost")}
}
