package evmd

import (
 "encoding/json"
 "fmt"
 "math/big"
 "time"

 sdkmath "cosmossdk.io/math"
 sdk "github.com/cosmos/cosmos-sdk/types"
 banktypes "github.com/cosmos/cosmos-sdk/x/bank/types"
 minttypes "github.com/cosmos/cosmos-sdk/x/mint/types"
 "github.com/cosmos/evm/evmd/yespolicy"
)

const yesIssuanceGenesisKey = "yokefellow_yes"
const yesIssuanceMemo = "yokefellow:mint-annual-v1"
const yesRecoveryMemo = "yokefellow:recover-supply-v1"
const yesDenom = "yoke"

// Separate, versioned key in the existing persistent mint store; no new store
// or local configuration can authorize minting on an existing devnet.
var yesIssuanceKey = []byte("yokefellow/yes-issuance/v1")

type yesIssuanceState struct {
 Treasury string `json:"treasury"`
 Start time.Time `json:"start"`
 IssuedThrough int `json:"issued_through"`
 GenesisCredit string `json:"genesis_credit"`
 ReserveStarts []time.Time `json:"reserve_starts,omitempty"`
 ReserveReleased string `json:"reserve_released,omitempty"`
 FeeRemainder int64 `json:"fee_remainder,omitempty"`
 InfrastructureCollected string `json:"infrastructure_collected,omitempty"`
 InfrastructurePaid string `json:"infrastructure_paid,omitempty"`
 Supply yespolicy.SupplyLedger `json:"supply"`
}

func (app *EVMD) readYESIssuance(ctx sdk.Context) (*yesIssuanceState,error) {
 raw := ctx.KVStore(app.keys[minttypes.StoreKey]).Get(yesIssuanceKey)
 if raw == nil { return nil,nil }
 var s yesIssuanceState
 if err:=json.Unmarshal(raw,&s);err!=nil{return nil,err}
 return &s,nil
}

func (app *EVMD) saveYESIssuance(ctx sdk.Context,s *yesIssuanceState) error {
 raw,err:=json.Marshal(s)
 if err!=nil{return err}
 ctx.KVStore(app.keys[minttypes.StoreKey]).Set(yesIssuanceKey,raw)
 return nil
}

func (app *EVMD) yesTreasury(ctx sdk.Context,address string) (sdk.AccAddress,error) {
 bytes,err:=app.AccountKeeper.AddressCodec().StringToBytes(address)
 if err!=nil{return nil,err}
 canonical,err:=app.AccountKeeper.AddressCodec().BytesToString(bytes)
 if err!=nil || canonical!=address {return nil,fmt.Errorf("invalid treasury address")}
 addr:=sdk.AccAddress(bytes)
 account:=app.AccountKeeper.GetAccount(ctx,addr)
 if account==nil || app.BankKeeper.BlockedAddr(addr) {return nil,fmt.Errorf("treasury must be an existing non-blocked account")}
 if _,ok:=account.(sdk.ModuleAccountI);ok {return nil,fmt.Errorf("treasury must not be a module account")}
 return addr,nil
}

// Initial genesis may specify just the treasury. Full exports carry the
// original start, issuance cursor and initial-supply credit unchanged.
func (app *EVMD) initYESIssuance(ctx sdk.Context,genesisTime time.Time, raw json.RawMessage) error {
 if len(raw)==0 {return nil} // Existing devnet remains issuance-disabled.
 var state yesIssuanceState
 if err:=json.Unmarshal(raw,&state);err!=nil{return err}
 if _,err:=app.yesTreasury(ctx,state.Treasury);err!=nil{return err}
 supply:=app.BankKeeper.GetSupply(ctx,yesDenom).Amount.BigInt()
 if state.Start.IsZero() {
  if state.IssuedThrough!=0 || state.GenesisCredit!="" || genesisTime.IsZero(){return fmt.Errorf("invalid initial YES issuance genesis")}
  state.Start=genesisTime.UTC()
  state.GenesisCredit=supply.String()
  state.ReserveReleased="0"
  state.Supply=yespolicy.NewSupplyLedger(supply)
 }
 credit,ok:=new(big.Int).SetString(state.GenesisCredit,10)
 if !ok || state.Start.After(genesisTime) {return fmt.Errorf("invalid YES genesis credit or start")}
 gross,err:=yespolicy.GrossIssued(state.IssuedThrough,credit)
 if err!=nil{return err}
 if supply.Cmp(gross)>0 || state.IssuedThrough>yespolicy.DueThrough(state.Start,genesisTime) {return fmt.Errorf("genesis supply exceeds issuance ledger")}
 if err:=app.validateYESRewards(ctx,&state,genesisTime);err!=nil{return err}
 if err:=state.Supply.Validate(gross,supply);err!=nil{return err}
 return app.saveYESIssuance(ctx,&state)
}

// The bank MsgSend is authenticated by the standard SDK ante handler.
// Exactly one signed self-transfer of one yoke, with the explicit issuance
// memo, authorizes minting. No authz wrapper, EVM call or third-party sender
// can use this entry point. Standard transaction caching makes the bank
// writes and issuance cursor atomic on a successful finalized transaction.
func (app *EVMD) yesIssuancePostHandler(ctx sdk.Context,tx sdk.Tx,_ bool,success bool)(sdk.Context,error) {
 memoTx,ok:=tx.(sdk.TxWithMemo)
 if !ok || !success {return ctx,nil}
 memo:=memoTx.GetMemo()
 if memo!=yesIssuanceMemo && memo!=yesRecoveryMemo {return ctx,nil}
 state,err:=app.readYESIssuance(ctx)
 if err!=nil{return ctx,err}
 if state==nil{return ctx,fmt.Errorf("native YES issuance is not enabled in genesis")}
 msgs:=tx.GetMsgs()
 if len(msgs)!=1{return ctx,fmt.Errorf("issuance requires exactly one signed treasury self-transfer")}
 msg,ok:=msgs[0].(*banktypes.MsgSend)
 if !ok || msg.FromAddress!=state.Treasury || msg.ToAddress!=state.Treasury || len(msg.Amount)!=1 || msg.Amount[0].Denom!=yesDenom || !msg.Amount[0].Amount.Equal(sdkmath.OneInt()) {
  return ctx,fmt.Errorf("issuance requires a signed one-yoke treasury self-transfer")
 }
 treasury,err:=app.yesTreasury(ctx,state.Treasury)
 if err!=nil{return ctx,err}
 credit,ok:=new(big.Int).SetString(state.GenesisCredit,10)
 if !ok{return ctx,fmt.Errorf("corrupt YES genesis credit")}
 gross,err:=yespolicy.GrossIssued(state.IssuedThrough,credit)
 if err!=nil{return ctx,err}
 current:=app.BankKeeper.GetSupply(ctx,yesDenom).Amount.BigInt()
 if current.Cmp(gross)>0{return ctx,fmt.Errorf("YES supply exceeds issuance ledger")}
 if err:=state.Supply.Validate(gross,nil);err!=nil{return ctx,err}
 if memo==yesRecoveryMemo {return ctx,app.recoverYESSupply(ctx,state,current,gross)}
 plan,err:=yespolicy.Plan(state.Start,ctx.BlockTime(),state.IssuedThrough,credit)
 if err!=nil{return ctx,err}
 newGross,err:=yespolicy.GrossIssued(plan.Through,credit)
 if err!=nil{return ctx,err}
 if new(big.Int).Add(gross,plan.Mint).Cmp(newGross)!=0{return ctx,fmt.Errorf("YES issuance accounting mismatch")}
 if err:=app.MintKeeper.MintCoins(ctx,sdk.NewCoins(sdk.NewCoin(yesDenom,sdkmath.NewIntFromBigInt(plan.Mint))));err!=nil{return ctx,err}
 // The 5% reserve remains in the blocked mint module account and is
 // released by consensus block time, separately from transaction fees.
 if plan.Treasury.Sign()>0 {
  if err:=app.BankKeeper.SendCoinsFromModuleToAccount(ctx,minttypes.ModuleName,treasury,sdk.NewCoins(sdk.NewCoin(yesDenom,sdkmath.NewIntFromBigInt(plan.Treasury))));err!=nil{return ctx,err}
 }
 for y:=state.IssuedThrough+1;y<=plan.Through;y++ {state.ReserveStarts=append(state.ReserveStarts,ctx.BlockTime().UTC())}
 state.IssuedThrough=plan.Through
 if err:=state.Supply.RecordIssuance(plan.Mint,newGross);err!=nil{return ctx,err}
 if err:=app.saveYESIssuance(ctx,state);err!=nil{return ctx,err}
 ctx.EventManager().EmitEvent(sdk.NewEvent("yokefellow_annual_issuance",
  sdk.NewAttribute("through_year",fmt.Sprint(plan.Through)),
  sdk.NewAttribute("minted_yoke",plan.Mint.String()),
  sdk.NewAttribute("treasury_yoke",plan.Treasury.String()),
  sdk.NewAttribute("reserve_yoke",plan.Reserve.String())))
 return ctx,nil
}
