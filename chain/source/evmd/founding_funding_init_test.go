package evmd_test

import (
 "encoding/json"
 "os"
 "strconv"
 "testing"
 "time"

 abci "github.com/cometbft/cometbft/abci/types"
 cmtproto "github.com/cometbft/cometbft/proto/tendermint/types"
 sdk "github.com/cosmos/cosmos-sdk/types"
 sdkmath "cosmossdk.io/math"
 evmante "github.com/cosmos/evm/ante/evm"
 "github.com/cosmos/evm/evmd"
 "github.com/cosmos/evm/evmd/config"
 "github.com/cosmos/evm/evmd/tests/integration"
)
 
// Only the disposable CLI-generated candidate is used. No node, sockets,
// production keys, or funds are involved.
func TestYokefellowFoundingInit(t *testing.T){
 path:=os.Getenv("YF_TEST_GENESIS")
 if path==""{t.Skip("set YF_TEST_GENESIS to disposable candidate")}
 raw,err:=os.ReadFile(path)
 if err!=nil{t.Fatal(err)}
 var g struct{
  GenesisTime time.Time `json:"genesis_time"`
  ChainID string `json:"chain_id"`
  AppState json.RawMessage `json:"app_state"`
 }
 if err:=json.Unmarshal(raw,&g);err!=nil{t.Fatal(err)}
 if g.ChainID!="yokefellow-1"{t.Fatal("unexpected fixture chain")}
 config.SetBech32Prefixes(sdk.GetConfig())
 app,ok:=integration.CreateEvmd(g.ChainID,9653).(*evmd.EVMD)
 if !ok{t.Fatal("integration harness did not return the concrete production application")}
 response,err:=app.InitChain(&abci.RequestInitChain{Time:g.GenesisTime,ChainId:g.ChainID,InitialHeight:1,AppStateBytes:g.AppState})
 if err!=nil{t.Fatal(err)}
 expected,err:=strconv.Atoi(os.Getenv("YF_TEST_VALIDATOR_COUNT"))
 if err!=nil||expected<5||expected>12{t.Fatal("expected validator count outside configured bounds")}
 if len(response.Validators)!=expected{t.Fatalf("expected %d validator updates, got %d",expected,len(response.Validators))}
 seen:=map[string]bool{}
 var totalPower int64
 for _,v:=range response.Validators{
  if v.Power!=1_000_000{t.Fatalf("wrong founding voting power: %d",v.Power)}
  key:=string(v.PubKey.GetEd25519())
  if key==""||seen[key]{t.Fatal("missing or duplicate consensus key")}
  seen[key]=true
  totalPower+=v.Power
 }
 if totalPower!=int64(expected)*1_000_000{t.Fatalf("unexpected total voting power: %d",totalPower)}
 t.Logf("verified %d distinct validators, %d total voting power",expected,totalPower)
 ctx:=app.NewContextLegacy(false,cmtproto.Header{ChainID:g.ChainID,Height:1,Time:g.GenesisTime})
 feeParams:=app.FeeMarketKeeper.GetParams(ctx)
 price:=sdkmath.LegacyNewDec(100_000_000_000)
 if !feeParams.NoBaseFee || !feeParams.MinGasPrice.Equal(price){t.Fatal("candidate global gas floor/no-base-fee mismatch")}
 gas:=sdkmath.LegacyNewDec(21_000)
 exact:=gas.Mul(price)
 if err:=evmante.CheckGlobalFee(exact.Sub(sdkmath.LegacyOneDec()),feeParams.MinGasPrice,gas);err==nil{t.Fatal("EVM below-floor fee accepted")}
 if err:=evmante.CheckGlobalFee(exact,feeParams.MinGasPrice,gas);err!=nil{t.Fatal("EVM exact-floor fee rejected",err)}
 app.CheckFoundingGovernanceFixture(t,ctx)
 app.CheckFoundingReplacementFixture(t,ctx)
 app.CheckFoundingRewardFixture(t,ctx)
 if expected==5{app.CheckIndependenceFixture(t,ctx);app.CheckFoundingSignedFixture(t,ctx)}
}
