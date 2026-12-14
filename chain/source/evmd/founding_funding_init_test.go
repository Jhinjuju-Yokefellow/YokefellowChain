package evmd_test

import (
 "encoding/json"
 "os"
 "testing"
 "time"

 abci "github.com/cometbft/cometbft/abci/types"
 sdk "github.com/cosmos/cosmos-sdk/types"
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
 app:=integration.CreateEvmd(g.ChainID,9653)
 response,err:=app.InitChain(&abci.RequestInitChain{Time:g.GenesisTime,ChainId:g.ChainID,InitialHeight:1,AppStateBytes:g.AppState})
 if err!=nil{t.Fatal(err)}
 if len(response.Validators)!=12{t.Fatalf("expected 12 validator updates, got %d",len(response.Validators))}
 for _,v:=range response.Validators{if v.Power!=1_000_000{t.Fatalf("wrong founding voting power: %d",v.Power)}}
}
