package evmd_test

import (
 "encoding/json"
 "os"
 "testing"
 "time"

 abci "github.com/cometbft/cometbft/abci/types"
 cmtproto "github.com/cometbft/cometbft/proto/tendermint/types"
 sdk "github.com/cosmos/cosmos-sdk/types"
 "github.com/cosmos/evm/evmd"
 "github.com/cosmos/evm/evmd/config"
 "github.com/cosmos/evm/evmd/tests/integration"
)

// Public signed gentxs are sufficient for isolated in-memory InitChain.
// No production or rehearsal consensus private keys are ever used.
func TestYokefellowMaintenanceActualGenesis(t *testing.T){
 path:=os.Getenv("YF_TEST_MAINTENANCE_GENESIS");if path==""{t.Skip("set checksummed Testnet-2 genesis")}
 raw,err:=os.ReadFile(path);if err!=nil{t.Fatal(err)}
 var g struct{GenesisTime time.Time `json:"genesis_time"`;ChainID string `json:"chain_id"`;AppState json.RawMessage `json:"app_state"`}
 if err:=json.Unmarshal(raw,&g);err!=nil{t.Fatal(err)}
 if g.ChainID!="yokefellow-testnet-2"{t.Fatal("wrong chain")}
 config.SetBech32Prefixes(sdk.GetConfig())
 app,ok:=integration.CreateEvmd(g.ChainID,9653002).(*evmd.EVMD);if !ok{t.Fatal("wrong app")}
 r,err:=app.InitChain(&abci.RequestInitChain{Time:g.GenesisTime,ChainId:g.ChainID,InitialHeight:1,AppStateBytes:g.AppState})
 if err!=nil||len(r.Validators)!=18{t.Fatalf("wrong initialized set: %v",err)}
 ctx:=app.NewContextLegacy(false,cmtproto.Header{ChainID:g.ChainID,Height:1,Time:g.GenesisTime})
 app.CheckValidatorMaintenanceFixture(t,ctx)
 app.CheckIndependenceFixture(t,ctx)
}
