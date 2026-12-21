package evmd

import (
 "encoding/json"
 "fmt"

 sdkmath "cosmossdk.io/math"
 abci "github.com/cometbft/cometbft/abci/types"
 sdk "github.com/cosmos/cosmos-sdk/types"
 authtypes "github.com/cosmos/cosmos-sdk/x/auth/types"
 minttypes "github.com/cosmos/cosmos-sdk/x/mint/types"
 stakingkeeper "github.com/cosmos/cosmos-sdk/x/staking/keeper"
 stakingtypes "github.com/cosmos/cosmos-sdk/x/staking/types"
)

const foundingGenesisKey = "yokefellow_founding"
const foundingModuleName = "yokefellow_founding"
const maxGenesisSupportedValidators = 19
const foundingBondYES = 750_000

// A registered module account has no wallet signer and no mint/burn privileges.
func foundingModulePermissions(original map[string][]string) map[string][]string {
 result:=make(map[string][]string,len(original)+1)
 for name,perms:=range original{result[name]=perms}
 result[foundingModuleName]=nil
 return result
}
var foundingRegistryKey = []byte("yokefellow/founding-funding/v1")

type foundingGenesisEntry struct {
 ValidatorAddress string `json:"validator_address"`
 Amount string `json:"amount_yoke"`
 Target string `json:"target_total_bond_yoke"`
}
type foundingGenesisConfig struct {
 Version int `json:"version"`
 CompanyValidator string `json:"company_validator"`
 FundingAccount string `json:"funding_account"`
 Delegations []foundingGenesisEntry `json:"delegations"`
}

// Only this fixed, registered module account may hold program principal.
func (app *EVMD) foundingFund(ctx sdk.Context,address string)(sdk.AccAddress,error){
 raw,err:=app.AccountKeeper.AddressCodec().StringToBytes(address)
 if err!=nil{return nil,err}
 canonical,err:=app.AccountKeeper.AddressCodec().BytesToString(raw)
 if err!=nil||canonical!=address{return nil,fmt.Errorf("invalid founding module address")}
 fund:=sdk.AccAddress(raw)
 if !fund.Equals(authtypes.NewModuleAddress(foundingModuleName)){return nil,fmt.Errorf("founding reserve must use the protocol module address")}
 account,ok:=app.AccountKeeper.GetAccount(ctx,fund).(sdk.ModuleAccountI)
 if !ok||account.GetName()!=foundingModuleName||len(account.GetPermissions())!=0{return nil,fmt.Errorf("invalid founding module account")}
 return fund,nil
}

func foundingAmounts()(sdkmath.Int,sdkmath.Int,sdkmath.Int){
 self:=sdkmath.NewInt(1_000_000_000_000_000_000)
 target:=self.MulRaw(foundingBondYES)
 return self,target.Sub(self),target
}

// Executed only in the production source preparation, after the signed
// create-validator gentxs and normal module initialization. The agreed
// genesis is the authorization for these exact treasury delegations.
// Never substitutes a post-genesis transfer or changes consensus weighting.
func (app *EVMD) initFoundingFunding(ctx sdk.Context, raw json.RawMessage)([]abci.ValidatorUpdate,error){
 if ctx.ChainID()!="yokefellow-1" {
  if len(raw)!=0{return nil,fmt.Errorf("founding funding is restricted to permanent chain genesis")}
  return nil,nil
 }
 if len(raw)==0{return nil,fmt.Errorf("permanent genesis requires explicit founding funding configuration")}
 var config foundingGenesisConfig
 if err:=json.Unmarshal(raw,&config);err!=nil{return nil,err}
 if config.Version!=3 || len(config.Delegations)<4 || len(config.Delegations)>maxGenesisSupportedValidators{return nil,fmt.Errorf("invalid founding funding configuration")}
 state,err:=app.readYESIssuance(ctx)
 if err!=nil{return nil,err}
 if state==nil || config.FundingAccount==state.Treasury{return nil,fmt.Errorf("funding account must be distinct from issuance treasury")}
 fund,err:=app.foundingFund(ctx,config.FundingAccount)
 if err!=nil{return nil,err}
 self,amount,target:=foundingAmounts()
 expected:=amount.MulRaw(int64(len(config.Delegations)))
 if !app.BankKeeper.GetBalance(ctx,fund,yesDenom).Amount.Equal(expected){return nil,fmt.Errorf("founding funding balance mismatch")}
 params,err:=app.StakingKeeper.GetParams(ctx)
 if err!=nil{return nil,err}
 if params.BondDenom!=yesDenom || params.MaxValidators!=100{return nil,fmt.Errorf("unexpected founding staking parameters")}
 vals,err:=app.StakingKeeper.GetAllValidators(ctx)
 if err!=nil{return nil,err}
 if len(vals)!=len(config.Delegations)+1{return nil,fmt.Errorf("funding must cover every initial validator exactly once")}
 companyRaw,err:=app.StakingKeeper.ValidatorAddressCodec().StringToBytes(config.CompanyValidator)
 if err!=nil{return nil,err}
 companyCanonical,err:=app.StakingKeeper.ValidatorAddressCodec().BytesToString(companyRaw)
 if err!=nil||companyCanonical!=config.CompanyValidator||sdk.AccAddress(companyRaw).Equals(fund){return nil,fmt.Errorf("invalid company validator")}
 company,err:=app.StakingKeeper.GetValidator(ctx,sdk.ValAddress(companyRaw))
 if err!=nil{return nil,err}
 if !company.IsBonded()||company.Jailed||!company.Tokens.Equal(target)||!company.MinSelfDelegation.Equal(self){return nil,fmt.Errorf("company must self-bond exactly 750,000 YES")}
 companySelf,err:=app.StakingKeeper.GetDelegation(ctx,sdk.AccAddress(companyRaw),sdk.ValAddress(companyRaw))
 if err!=nil{return nil,err}
 if !company.TokensFromShares(companySelf.Shares).TruncateInt().Equal(target){return nil,fmt.Errorf("company self-delegation ownership mismatch")}
 seen:=map[string]bool{companyCanonical:true}
 for _,entry:=range config.Delegations {
  valAddr,err:=app.StakingKeeper.ValidatorAddressCodec().StringToBytes(entry.ValidatorAddress)
  if err!=nil{return nil,err}
  canonical,err:=app.StakingKeeper.ValidatorAddressCodec().BytesToString(valAddr)
  if err!=nil || canonical!=entry.ValidatorAddress || seen[canonical] || sdk.AccAddress(valAddr).Equals(fund){return nil,fmt.Errorf("invalid or duplicate founding validator")}
  seen[canonical]=true
  if entry.Amount!=amount.String() || entry.Target!=target.String(){return nil,fmt.Errorf("invalid founding delegation amount")}
  v,err:=app.StakingKeeper.GetValidator(ctx,sdk.ValAddress(valAddr))
  if err!=nil{return nil,err}
  if !v.IsBonded() || v.Jailed || !v.Tokens.Equal(self) || !v.MinSelfDelegation.Equal(self){return nil,fmt.Errorf("invalid initial self-bond")}
  d,err:=app.StakingKeeper.GetDelegation(ctx,sdk.AccAddress(valAddr),sdk.ValAddress(valAddr))
  if err!=nil{return nil,err}
  if !v.TokensFromShares(d.Shares).TruncateInt().Equal(self){return nil,fmt.Errorf("initial self-delegation ownership mismatch")}
 }
 // Standard staking message server updates delegation, bank pools and
 // distribution hooks. Use a cache so a rejected initialization does not
 // leave a partially applied founding program.
 cache,write:=ctx.CacheContext()
 supply:=app.BankKeeper.GetSupply(cache,yesDenom).Amount
 server:=stakingkeeper.NewMsgServerImpl(app.StakingKeeper)
 for _,entry:=range config.Delegations {
  _,err:=server.Delegate(cache,&stakingtypes.MsgDelegate{DelegatorAddress:config.FundingAccount,ValidatorAddress:entry.ValidatorAddress,Amount:sdk.NewCoin(yesDenom,amount)})
  if err!=nil{return nil,err}
  addr,err:=app.StakingKeeper.ValidatorAddressCodec().StringToBytes(entry.ValidatorAddress)
  if err!=nil{return nil,err}
  v,err:=app.StakingKeeper.GetValidator(cache,sdk.ValAddress(addr))
  if err!=nil{return nil,err}
  d,err:=app.StakingKeeper.GetDelegation(cache,fund,sdk.ValAddress(addr))
  if err!=nil{return nil,err}
  if !v.Tokens.Equal(target) || !v.TokensFromShares(d.Shares).TruncateInt().Equal(amount){return nil,fmt.Errorf("founding stake accounting mismatch")}
 }
 updates,err:=app.StakingKeeper.ApplyAndReturnValidatorSetUpdates(cache)
 if err!=nil{return nil,err}
 if len(updates)!=len(config.Delegations){return nil,fmt.Errorf("unexpected founding validator updates")}
 expectedPower:=target.Quo(sdk.DefaultPowerReduction).Int64()
 for _,update:=range updates {
  if update.Power!=expectedPower{return nil,fmt.Errorf("unexpected founding voting power")}
 }
 // The already fully bonded company validator is unchanged, so it is not
 // returned by the incremental staking update. Include it in InitChain.
 company,err=app.StakingKeeper.GetValidator(cache,sdk.ValAddress(companyRaw))
 if err!=nil{return nil,err}
 companyUpdate:=company.ABCIValidatorUpdate(sdk.DefaultPowerReduction)
 if companyUpdate.Power!=expectedPower{return nil,fmt.Errorf("unexpected company voting power")}
 updates=append(updates,companyUpdate)
 if !app.BankKeeper.GetBalance(cache,fund,yesDenom).Amount.IsZero() || !app.BankKeeper.GetSupply(cache,yesDenom).Amount.Equal(supply){return nil,fmt.Errorf("founding funding must conserve supply and fully delegate reserve")}
 encoded,err:=json.Marshal(config)
 if err!=nil{return nil,err}
 cache.KVStore(app.keys[minttypes.StoreKey]).Set(foundingRegistryKey,encoded)
 cache.KVStore(app.keys[minttypes.StoreKey]).Set(independenceGenesisPrincipalKey,[]byte(expected.String()))
 write()
 return updates,nil
}
