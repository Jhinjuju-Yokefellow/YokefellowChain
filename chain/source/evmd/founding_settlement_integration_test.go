package evmd

import (
 "testing"
 "encoding/json"
 "os"
 "os/exec"
 "path/filepath"
 "strconv"
 "strings"
 "github.com/ethereum/go-ethereum/common"
 "github.com/holiman/uint256"
 banktypes "github.com/cosmos/cosmos-sdk/x/bank/types"
 "time"
 distrtypes "github.com/cosmos/cosmos-sdk/x/distribution/types"
 sdkmath "cosmossdk.io/math"
 sdk "github.com/cosmos/cosmos-sdk/types"
 authtypes "github.com/cosmos/cosmos-sdk/x/auth/types"
)

// This test-only method is called on the initialized production fixture.
// No private key, live stake, minting or external node is used.
func (app *EVMD) CheckFoundingReplacementFixture(t *testing.T,ctx sdk.Context){
 t.Helper()
 config,err:=app.foundingConfig(ctx)
 if err!=nil||config==nil{t.Fatalf("missing founding config: %v",err)}
 fund:=authtypes.NewModuleAddress(foundingModuleName)
 if app.AccountKeeper.GetModuleAddress(foundingModuleName)==nil{t.Fatal("unregistered module")}
 account,ok:=app.AccountKeeper.GetAccount(ctx,fund).(sdk.ModuleAccountI)
 if !ok||account.GetName()!=foundingModuleName||len(account.GetPermissions())!=0{t.Fatal("fund not controlled by module")}
 if account.SetPubKey(nil)==nil{t.Fatal("module allowed a signer")}
 probe,_:=ctx.CacheContext()
 if err:=app.EVMKeeper.SetBalance(probe,common.BytesToAddress(fund),uint256.NewInt(1));err==nil{t.Fatal("EVM allowed module balance mutation")}
 if !app.BankKeeper.GetBalance(ctx,fund,yesDenom).Amount.IsZero(){t.Fatal("genesis reserve not fully bonded")}
 entry:=config.Delegations[0]
 raw,err:=app.StakingKeeper.ValidatorAddressCodec().StringToBytes(entry.ValidatorAddress)
 if err!=nil{t.Fatal(err)}
 owner,err:=app.AccountKeeper.AddressCodec().BytesToString(raw)
 if err!=nil{t.Fatal(err)}
 val:=sdk.ValAddress(raw)
 amount:=sdkmath.NewInt(1_000_000_000_000_000_000)
 before,err:=app.StakingKeeper.GetValidator(ctx,val)
 if err!=nil{t.Fatal(err)}
 supply:=app.BankKeeper.GetSupply(ctx,yesDenom).Amount
 // Exercise actual staking keeper delegation and unbonding using the
 // operator's genesis operating balance. Test cache is discarded afterward.
 cache,_:=ctx.CacheContext()
 if err:=app.voluntaryFoundingBuyout(cache,owner,amount);err!=nil{t.Fatal(err)}
 after,err:=app.StakingKeeper.GetValidator(cache,val)
 if err!=nil||!after.Tokens.Equal(before.Tokens){t.Fatalf("voting stake changed: %v",err)}
 owned,err:=app.StakingKeeper.GetDelegation(cache,sdk.AccAddress(raw),val)
 if err!=nil||!after.TokensFromShares(owned.Shares).TruncateInt().Equal(amount.MulRaw(2)){t.Fatalf("operator stake not credited: %v",err)}
 delegation,err:=app.StakingKeeper.GetDelegation(cache,fund,val)
 if err!=nil||!after.TokensFromShares(delegation.Shares).TruncateInt().Equal(before.Tokens.Sub(amount.MulRaw(2))){t.Fatalf("principal mismatch: %v",err)}
 pending,err:=app.StakingKeeper.GetUnbondingDelegation(cache,fund,val)
 if err!=nil||len(pending.Entries)!=1||!pending.Entries[0].Balance.Equal(amount){t.Fatalf("unbonding mismatch: %v",err)}
 if !app.BankKeeper.GetBalance(cache,fund,yesDenom).Amount.IsZero()||!app.BankKeeper.GetSupply(cache,yesDenom).Amount.Equal(supply){t.Fatal("early release or supply change")}
 companyRaw,err:=app.StakingKeeper.ValidatorAddressCodec().StringToBytes(config.CompanyValidator)
 if err!=nil{t.Fatal(err)}
 company,err:=app.AccountKeeper.AddressCodec().BytesToString(companyRaw)
 if err!=nil{t.Fatal(err)}
 if err:=app.voluntaryFoundingBuyout(cache,company,amount);err==nil{t.Fatal("company buyout accepted")}
 if err:=app.voluntaryFoundingBuyout(cache,owner,before.Tokens);err==nil{t.Fatal("overbuyout accepted")}
 if err:=app.voluntaryFoundingBuyout(cache,owner,sdkmath.ZeroInt());err==nil{t.Fatal("zero buyout accepted")}
 t.Log("module custody, real keeper replacement, equal voting stake, pending unbonding and rejected buyouts verified")
}

// Exercise actual Cosmos distribution and staking keepers, including the
// commission split, reward-funded replacement and matured principal return.
// All state is isolated in a discarded cache; no production state changes.
func (app *EVMD) CheckFoundingRewardFixture(t *testing.T,ctx sdk.Context){
 t.Helper()
 config,err:=app.foundingConfig(ctx)
 if err!=nil||config==nil{t.Fatalf("missing founding config: %v",err)}
 state,err:=app.readYESIssuance(ctx)
 if err!=nil||state==nil{t.Fatalf("missing issuance: %v",err)}
 fund,err:=app.foundingFund(ctx,config.FundingAccount)
 if err!=nil{t.Fatal(err)}
 treasury,err:=app.yesTreasury(ctx,state.Treasury)
 if err!=nil{t.Fatal(err)}
 entry:=config.Delegations[0]
 raw,err:=app.StakingKeeper.ValidatorAddressCodec().StringToBytes(entry.ValidatorAddress)
 if err!=nil{t.Fatal(err)}
 val:=sdk.ValAddress(raw)
 operator:=sdk.AccAddress(raw)
 atom:=sdkmath.NewInt(1_000_000_000_000_000_000)
 cache,_:=ctx.CacheContext()
 cache=cache.WithBlockHeight(ctx.BlockHeight()+2).WithBlockTime(ctx.BlockTime().Add(foundingInterval))
 before,err:=app.StakingKeeper.GetValidator(cache,val)
 if err!=nil{t.Fatal(err)}
 supply:=app.BankKeeper.GetSupply(cache,yesDenom).Amount
 initialOperator:=app.BankKeeper.GetBalance(cache,operator,yesDenom).Amount
 // Move existing fixture YES into distribution, then use the real allocation
 // keeper. This is funded accounting, not a fabricated reward balance.
 gross:=atom.MulRaw(10)
 coins:=sdk.NewCoins(sdk.NewCoin(yesDenom,gross))
 if err:=app.BankKeeper.SendCoinsFromAccountToModule(cache,treasury,distrtypes.ModuleName,coins);err!=nil{t.Fatal(err)}
 if err:=app.DistrKeeper.AllocateTokensToValidator(cache,before,sdk.NewDecCoinsFromCoins(coins...));err!=nil{t.Fatal(err)}
 // 10% commission; the founding module owns 749,999 of 750,000 YES.
 net:=gross.MulRaw(9).QuoRaw(10).MulRaw(foundingBondYES-1).QuoRaw(foundingBondYES)
 replacement:=net.QuoRaw(2)
 // Exercise the actual scheduled settlement entrypoint.
 if err:=app.runRewardSettlement(cache);err!=nil{t.Fatal(err)}
 after,err:=app.StakingKeeper.GetValidator(cache,val)
 if err!=nil||!after.Tokens.Equal(before.Tokens){t.Fatalf("reward-funded replacement changed voting stake: %v",err)}
 owned,err:=app.StakingKeeper.GetDelegation(cache,operator,val)
 if err!=nil||!after.TokensFromShares(owned.Shares).TruncateInt().Equal(atom.Add(replacement)){t.Fatalf("reward replacement not bonded: %v",err)}
 remaining,err:=app.StakingKeeper.GetDelegation(cache,fund,val)
 if err!=nil||!after.TokensFromShares(remaining.Shares).TruncateInt().Equal(before.Tokens.Sub(atom).Sub(replacement)){t.Fatalf("remaining treasury stake mismatch: %v",err)}
 // Staking's distribution hook may also claim the operator's existing
 // self-delegation reward when their shares change. It is personal income,
 // not part of the mandatory founding split.
 personal:=gross.MulRaw(9).QuoRaw(10).QuoRaw(foundingBondYES)
 expectedLiquid:=initialOperator.Add(net.Sub(replacement)).Add(personal)
 if !app.BankKeeper.GetBalance(cache,operator,yesDenom).Amount.Equal(expectedLiquid){t.Fatalf("operator compensation mismatch: got %s want %s",app.BankKeeper.GetBalance(cache,operator,yesDenom).Amount,expectedLiquid)}
 commission,err:=app.DistrKeeper.GetValidatorAccumulatedCommission(cache,val)
 if err!=nil||!commission.Commission.AmountOf(yesDenom).Equal(sdkmath.LegacyNewDecFromInt(atom)){t.Fatalf("validator commission mismatch: %v",err)}
 pending,err:=app.StakingKeeper.GetUnbondingDelegation(cache,fund,val)
 if err!=nil||len(pending.Entries)!=1||!pending.Entries[0].Balance.Equal(replacement){t.Fatalf("reward-funded unbonding missing: %v",err)}
 // Ordinary wallet transfers are rejected; a separate distribution credit
 // must never be mistaken for the completion of an unbonding.
 extra:=atom
 if err:=app.BankKeeper.SendCoins(cache,treasury,fund,sdk.NewCoins(sdk.NewCoin(yesDenom,extra)));err==nil{t.Fatal("ordinary deposit accepted")}
 if err:=app.BankKeeper.SendCoinsFromAccountToModule(cache,treasury,distrtypes.ModuleName,sdk.NewCoins(sdk.NewCoin(yesDenom,extra)));err!=nil{t.Fatal(err)}
 if err:=app.BankKeeper.SendCoinsFromModuleToAccount(cache,distrtypes.ModuleName,fund,sdk.NewCoins(sdk.NewCoin(yesDenom,extra)));err!=nil{t.Fatal(err)}
 treasuryBefore:=app.BankKeeper.GetBalance(cache,treasury,yesDenom).Amount
 if err:=app.sweepFoundingReturns(cache,config);err!=nil{t.Fatal(err)}
 if !app.BankKeeper.GetBalance(cache,treasury,yesDenom).Amount.Equal(treasuryBefore){t.Fatal("treasury received principal before maturity")}
 // Check actual SDK slashing of pending unbonding in a separate branch of
 // the same fixture, before the original unbonding can mature.
 slashed,_:=cache.CacheContext()
 slashFactor:=sdkmath.LegacyNewDecWithPrec(1,1)
 cut:=replacement.QuoRaw(10)
 if _,err:=app.StakingKeeper.SlashUnbondingDelegation(slashed,pending,int64(pending.Entries[0].CreationHeight),slashFactor);err!=nil{t.Fatal(err)}
 reduced,err:=app.StakingKeeper.GetUnbondingDelegation(slashed,fund,val)
 if err!=nil||len(reduced.Entries)!=1||!reduced.Entries[0].Balance.Equal(replacement.Sub(cut)){t.Fatalf("slash-adjusted unbonding mismatch: %v",err)}
 for _,test:=range []struct{name string;state sdk.Context;released sdkmath.Int;expectedSupply sdkmath.Int}{
  {"slashed",slashed,replacement.Sub(cut),supply.Sub(cut)},
  {"normal",cache,replacement,supply},
 }{
  t.Run(test.name,func(t *testing.T){
   mature:=test.state.WithBlockHeight(test.state.BlockHeight()+1).WithBlockTime(pending.Entries[0].CompletionTime.Add(time.Second))
   // Actual staking EndBlock queue processing, then the following block's
   // return sweep. Pending stake is not a transferable bank balance.
   mature=mature.WithEventManager(sdk.NewEventManager())
   if _,err:=app.StakingKeeper.EndBlocker(mature);err!=nil{t.Fatal(err)}
   if !app.BankKeeper.GetBalance(mature,fund,yesDenom).Amount.Equal(test.released.Add(extra)){t.Fatal("matured principal did not reach founding module")}
   if err:=app.recordFoundingReturns(mature,mature.EventManager().ABCIEvents());err!=nil{t.Fatal(err)}
   if err:=app.sweepFoundingReturns(mature,config);err!=nil{t.Fatal(err)}
   reserve,err:=app.independenceReserve(mature)
   if err!=nil||reserve.Available!=test.released.String()||reserve.Recovered!=test.released.String(){t.Fatalf("revolving recovery mismatch: %v",err)}
   if !app.BankKeeper.GetBalance(mature,treasury,yesDenom).Amount.Equal(treasuryBefore){t.Fatal("revolving escrow left module custody")}
   if !app.BankKeeper.GetBalance(mature,fund,yesDenom).Amount.Equal(test.released.Add(extra)){t.Fatal("module custody mismatch")}
   if err:=app.sweepFoundingReturns(mature,config);err!=nil{t.Fatal(err)}
   second,err:=app.independenceReserve(mature);if err!=nil||second!=reserve{t.Fatal("duplicate recovery credit")}
   if err:=app.recordFoundingReturns(mature,mature.EventManager().ABCIEvents());err==nil{t.Fatal("replayed maturity evidence accepted")}
   if !app.BankKeeper.GetSupply(mature,yesDenom).Amount.Equal(test.expectedSupply){t.Fatal("unexpected supply change")}
  })
 }
 t.Log("real distribution, commission, 50/50 founding split, replacement bond, matured return and slash-adjusted recovery verified")
}

// Sign with the disposable CLI keyring, then execute the real BaseApp
// finalize-mode transaction path (ante, message and post-handler). No node
// starts and no key material is exported. Run once for the smallest fixture.
func (app *EVMD) CheckFoundingSignedFixture(t *testing.T,ctx sdk.Context){
 t.Helper()
 binary:=os.Getenv("YF_TEST_BINARY")
 home:=os.Getenv("YF_TEST_SIGNER_HOME")
 otherHome:=os.Getenv("YF_TEST_OTHER_SIGNER_HOME")
 treasuryHome:=os.Getenv("YF_TEST_TREASURY_SIGNER_HOME")
 if binary==""||home==""||otherHome==""||treasuryHome==""{t.Fatal("missing disposable signer paths")}
 config,err:=app.foundingConfig(ctx)
 if err!=nil||config==nil{t.Fatalf("missing founding config: %v",err)}
 raw,err:=app.StakingKeeper.ValidatorAddressCodec().StringToBytes(config.Delegations[0].ValidatorAddress)
 if err!=nil{t.Fatal(err)}
 otherRaw,err:=app.StakingKeeper.ValidatorAddressCodec().StringToBytes(config.Delegations[1].ValidatorAddress)
 if err!=nil{t.Fatal(err)}
 owner,err:=app.AccountKeeper.AddressCodec().BytesToString(raw)
 if err!=nil{t.Fatal(err)}
 other,err:=app.AccountKeeper.AddressCodec().BytesToString(otherRaw)
 if err!=nil{t.Fatal(err)}
 fund,err:=app.foundingFund(ctx,config.FundingAccount)
 if err!=nil{t.Fatal(err)}
 val:=sdk.ValAddress(raw)
 atom:=sdkmath.NewInt(1_000_000_000_000_000_000)
 txConfig:=app.GetTxConfig()
 buildSignedWithFee:=func(from,to,signerHome,memo string, fee sdkmath.Int)[]byte{
  t.Helper()
  addr,err:=app.AccountKeeper.AddressCodec().StringToBytes(from)
  if err!=nil{t.Fatal(err)}
  account:=app.AccountKeeper.GetAccount(ctx,sdk.AccAddress(addr))
  if account==nil{t.Fatal("missing fixture signer")}
  builder:=txConfig.NewTxBuilder()
  if err:=builder.SetMsgs(&banktypes.MsgSend{FromAddress:from,ToAddress:to,Amount:sdk.NewCoins(sdk.NewCoin(yesDenom,sdkmath.OneInt()))});err!=nil{t.Fatal(err)}
  builder.SetMemo(memo)
  builder.SetGasLimit(2_000_000)
  builder.SetFeeAmount(sdk.NewCoins(sdk.NewCoin(yesDenom,fee)))
  unsigned,err:=txConfig.TxJSONEncoder()(builder.GetTx())
  if err!=nil{t.Fatal(err)}
  path:=filepath.Join(t.TempDir(),"unsigned.json")
  if err:=os.WriteFile(path,unsigned,0600);err!=nil{t.Fatal(err)}
  cmd:=exec.Command(binary,"tx","sign",path,"--from","fixture","--home",signerHome,"--keyring-backend","test","--chain-id",ctx.ChainID(),"--offline","--account-number",strconv.FormatUint(account.GetAccountNumber(),10),"--sequence",strconv.FormatUint(account.GetSequence(),10),"--sign-mode","direct","--output","json")
  signed,err:=cmd.Output()
  if err!=nil{t.Fatalf("disposable offline signing failed: %v",err)}
  return signed
 }
 fee:=sdkmath.NewInt(200_000_000_000_000_000) // 2M gas x 100 Gwei
 buildSigned:=func(from,to,signerHome,memo string)[]byte{return buildSignedWithFee(from,to,signerHome,memo,fee)}
 lowFee:=buildSignedWithFee(owner,owner,home,buyoutMemoPrefix+atom.String(),fee.SubRaw(1))
 valid:=buildSigned(owner,owner,home,buyoutMemoPrefix+atom.String())
 wrongSender:=buildSigned(other,owner,otherHome,buyoutMemoPrefix+atom.String())
 var altered map[string]json.RawMessage
 if err:=json.Unmarshal(valid,&altered);err!=nil{t.Fatal(err)}
 var body map[string]json.RawMessage
 if err:=json.Unmarshal(altered["body"],&body);err!=nil{t.Fatal(err)}
 body["memo"],err=json.Marshal(buyoutMemoPrefix+atom.MulRaw(2).String())
 if err!=nil{t.Fatal(err)}
 altered["body"],err=json.Marshal(body)
 if err!=nil{t.Fatal(err)}
 tampered,err:=json.Marshal(altered)
 if err!=nil{t.Fatal(err)}
 deliver:=func(raw []byte,want bool){
  t.Helper()
  tx,err:=txConfig.TxJSONDecoder()(raw)
  if err!=nil{t.Fatal(err)}
  _,_,err=app.SimDeliver(txConfig.TxEncoder(),tx)
  if (err==nil)!=want{t.Fatalf("signed transaction acceptance=%t, expected %t: %v",err==nil,want,err)}
 }
 principal:=func()sdkmath.Int{
  t.Helper()
  v,err:=app.StakingKeeper.GetValidator(ctx,val)
  if err!=nil{t.Fatal(err)}
  d,err:=app.StakingKeeper.GetDelegation(ctx,fund,val)
  if err!=nil{t.Fatal(err)}
  return v.TokensFromShares(d.Shares).TruncateInt()
 }
 before:=principal()
 supply:=app.BankKeeper.GetSupply(ctx,yesDenom).Amount
 deliver(lowFee,false)
 deliver(tampered,false)
 deliver(wrongSender,false)
 if !principal().Equal(before){t.Fatal("rejected transaction changed founding principal")}
 deliver(valid,true)
 if !principal().Equal(before.Sub(atom)){t.Fatal("valid signed buyout did not replace exactly one YES")}
 deliver(valid,false)
 if !principal().Equal(before.Sub(atom)){t.Fatal("replay changed founding principal")}
 if !app.BankKeeper.GetSupply(ctx,yesDenom).Amount.Equal(supply){t.Fatal("signed buyout changed supply")}
 // Signed owner departure, wrong sender, unauthorized funding and replay.
 invalidFunding:=buildSigned(owner,owner,home,independencePrefix+"fund:"+strings.Repeat("d",64)+":"+atom.MulRaw(1_000_000).String())
 deliver(invalidFunding,false)
 invalidExit:=buildSigned(other,owner,otherHome,independencePrefix+"exit:genesis")
 deliver(invalidExit,false)
 validExit:=buildSigned(owner,owner,home,independencePrefix+"exit:genesis")
 deliver(validExit,true)
 lifecycle,err:=app.independenceState(ctx,config.Delegations[0].ValidatorAddress)
 if err!=nil||lifecycle.Phase!="exit_requested"{t.Fatalf("signed departure did not set lifecycle: %v",err)}
 deliver(validExit,false)
 if !principal().Equal(before.Sub(atom)){t.Fatal("exit request prematurely moved principal")}
 // Credit actual fee collector balances using the same routine as BeginBlock.
 // Run after existing signed settlement regressions; no production key is used.
 state,err:=app.readYESIssuance(ctx)
 if err!=nil||state==nil{t.Fatalf("missing issuance state: %v",err)}
 treasury,err:=app.yesTreasury(ctx,state.Treasury)
 if err!=nil{t.Fatal(err)}
 collector:=app.AccountKeeper.GetModuleAddress(authtypes.FeeCollectorName)
 infrastructureAddr:=app.AccountKeeper.GetModuleAddress(infrastructureModule)
 if infrastructureAddr==nil{t.Fatal("missing infrastructure module")}
 coins:=sdk.NewCoins(sdk.NewCoin(yesDenom,sdkmath.NewInt(1000)))
 if err:=app.BankKeeper.SendCoins(ctx,treasury,infrastructureAddr,coins);err==nil{t.Fatal("ordinary donation accepted by protected reserve")}
 if err:=app.BankKeeper.SendCoinsFromAccountToModule(ctx,treasury,authtypes.FeeCollectorName,coins);err!=nil{t.Fatal(err)}
 feeBalance:=app.BankKeeper.GetBalance(ctx,collector,yesDenom).Amount.BigInt()
 beforeTreasury:=app.BankKeeper.GetBalance(ctx,treasury,yesDenom).Amount
 tr,inf,va,err:=app.routeYESNativeFees(ctx,state,feeBalance)
 if err!=nil||inf.Sign()<=0{t.Fatalf("fee routing failed: %v",err)}
 if !app.BankKeeper.GetBalance(ctx,treasury,yesDenom).Amount.Equal(beforeTreasury.Add(sdkmath.NewIntFromBigInt(tr)))||
  !app.BankKeeper.GetBalance(ctx,collector,yesDenom).Amount.Equal(sdkmath.NewIntFromBigInt(va))||
  !app.BankKeeper.GetBalance(ctx,infrastructureAddr,yesDenom).Amount.Equal(sdkmath.NewIntFromBigInt(inf)){t.Fatal("native fee routing did not reach all three real balances")}
 if err:=app.saveYESIssuance(ctx,state);err!=nil{t.Fatal(err)}
 award:=infrastructurePayoutPrefix+strings.Repeat("f",64)+":"+owner+":100"
 deliver(buildSigned(owner,owner,home,award),false)
 targetBalance:=app.BankKeeper.GetBalance(ctx,sdk.AccAddress(raw),yesDenom).Amount
 deliver(buildSigned(state.Treasury,state.Treasury,treasuryHome,award),true)
 if !app.BankKeeper.GetBalance(ctx,sdk.AccAddress(raw),yesDenom).Amount.Equal(targetBalance.Add(sdkmath.NewInt(100))){t.Fatal("signed award not paid to intended recipient")}
 deliver(buildSigned(state.Treasury,state.Treasury,treasuryHome,award),false)
 if !app.BankKeeper.GetBalance(ctx,sdk.AccAddress(raw),yesDenom).Amount.Equal(targetBalance.Add(sdkmath.NewInt(100))){t.Fatal("duplicate award paid")}
 excessive:=infrastructurePayoutPrefix+strings.Repeat("e",64)+":"+owner+":"+feeBalance.String()
 deliver(buildSigned(state.Treasury,state.Treasury,treasuryHome,excessive),false)
 wrongRecipient:=infrastructurePayoutPrefix+strings.Repeat("b",64)+":"+state.Treasury+":1"
 deliver(buildSigned(state.Treasury,state.Treasury,treasuryHome,wrongRecipient),false)
 state,err=app.readYESIssuance(ctx)
 if err!=nil{t.Fatal(err)}
 collected,paid,available,err:=app.infrastructureAvailable(ctx,state)
 if err!=nil||collected.Cmp(inf)!=0||paid.String()!="100"||!app.BankKeeper.GetBalance(ctx,infrastructureAddr,yesDenom).Amount.Equal(sdkmath.NewIntFromBigInt(available)){t.Fatalf("infrastructure ledger imbalance: %v",err)}
 if !app.BankKeeper.GetSupply(ctx,yesDenom).Amount.Equal(supply){t.Fatal("infrastructure fee routing or payouts changed supply")}
 t.Log("signed SDK buyout/departure and infrastructure award accepted; unauthorized, duplicate, treasury diversion and excessive awards rejected")
}
