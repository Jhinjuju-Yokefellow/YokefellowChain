package evmd

import (
 "fmt"
 "strings"

 sdk "github.com/cosmos/cosmos-sdk/types"
 storetypes "github.com/cosmos/cosmos-sdk/store/v2/types"
 cmn "github.com/cosmos/evm/precompiles/common"
 "github.com/cosmos/evm/evmd/randomness"
 "github.com/ethereum/go-ethereum/accounts/abi"
 "github.com/ethereum/go-ethereum/common"
 "github.com/ethereum/go-ethereum/core/vm"
)

// A stateless cryptographic verifier. The coordinator selects the approved
// beacon key and round; this precompile cannot authorize a provider itself.
var randomnessVerifierAddress = common.HexToAddress("0x0000000000000000000000000000000000000902")

type randomnessVerifierPrecompile struct { cmn.Precompile; abi.ABI }
var _ vm.PrecompiledContract = (*randomnessVerifierPrecompile)(nil)

func (app *EVMD) newRandomnessVerifierPrecompile() *randomnessVerifierPrecompile {
 api, err := abi.JSON(strings.NewReader(randomnessVerifierABI))
 if err != nil { panic(err) }
 return &randomnessVerifierPrecompile{Precompile: cmn.Precompile{
  ContractAddress: randomnessVerifierAddress,
  KvGasConfig: storetypes.KVGasConfig(),
  TransientKVGasConfig: storetypes.TransientGasConfig(),
  BalanceHandlerFactory: cmn.NewBalanceHandlerFactory(app.BankKeeper),
 }, ABI: api}
}

func (p *randomnessVerifierPrecompile) Name() string { return "yokefellow_randomness_verifier" }

// Candidate fixed gas cost; benchmark and calibrate before activating in
// release genesis. Reject oversized inputs before decoding.
func (p *randomnessVerifierPrecompile) RequiredGas(input []byte) uint64 {
 return 300000 + uint64(len(input))*16
}

func (p *randomnessVerifierPrecompile) Run(evm *vm.EVM, c *vm.Contract, readonly bool) ([]byte,error) {
 if len(c.Input) != 324 || c.Value().Sign() != 0 {
  return nil, fmt.Errorf("invalid beacon verifier calldata or value")
 }
 return p.RunNativeAction(evm,c,func(_ sdk.Context)([]byte,error){
  m,a,err := cmn.SetupABI(p.ABI,c,readonly,func(_ *abi.Method)bool{return false})
  if err != nil { return nil,err }
  if m.Name != "verifyBeacon" { return nil,fmt.Errorf("unknown beacon verifier method") }
  valid, output := randomness.VerifyBeacon(a[0].(uint64),a[1].([]byte),a[2].([]byte))
  return m.Outputs.Pack(valid,output)
 })
}

const randomnessVerifierABI = `[{"type":"function","name":"verifyBeacon","stateMutability":"view","inputs":[{"name":"round","type":"uint64"},{"name":"publicKey","type":"bytes"},{"name":"signature","type":"bytes"}],"outputs":[{"name":"valid","type":"bool"},{"name":"randomness","type":"bytes32"}]}]`
