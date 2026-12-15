// Adapted from Cosmos SDK v0.54.3 x/gov/keeper/tally.go (Apache-2.0).
// Yokefellow excludes protocol-owned founding principal from governance only.
package evmd

import (
	"context"
	"fmt"

	"cosmossdk.io/collections"
	"cosmossdk.io/math"

	sdk "github.com/cosmos/cosmos-sdk/types"
	"github.com/cosmos/cosmos-sdk/x/gov/types"
 govkeeper "github.com/cosmos/cosmos-sdk/x/gov/keeper"
 authtypes "github.com/cosmos/cosmos-sdk/x/auth/types"
	v1 "github.com/cosmos/cosmos-sdk/x/gov/types/v1"
	stakingtypes "github.com/cosmos/cosmos-sdk/x/staking/types"
)

func foundingGovernanceTally(sk types.StakingKeeper) govkeeper.CalculateVoteResultsAndVotingPowerFn {
	return func(ctx context.Context, k govkeeper.Keeper, proposal v1.Proposal) (totalVoterPower math.LegacyDec, totalValPower math.Int, results map[v1.VoteOption]math.LegacyDec, err error) {
		// The fixed module has no signer. Read current shares, not the initial
        // nominal delegation: slashing and replacement change the live amount.
        fund := authtypes.NewModuleAddress(foundingModuleName)
        excluded := make(map[string]math.LegacyDec)
        if err := sk.IterateDelegations(ctx, fund, func(_ int64, d stakingtypes.DelegationI) bool {
            excluded[d.GetValidatorAddr()] = d.GetShares()
            return false
        }); err != nil { return math.LegacyZeroDec(), math.ZeroInt(), nil, err }
        var scanErr error
        // Fetch bonded validators; exclude funding shares from inherited votes and quorum.
		validators := make(map[string]v1.ValidatorGovInfo)
		totalValPower = math.ZeroInt()

		if err := sk.IterateBondedValidatorsByPower(ctx, func(index int64, validator stakingtypes.ValidatorI) (stop bool) {
			valBz, err := sk.ValidatorAddressCodec().StringToBytes(validator.GetOperator())
			if err != nil { scanErr=err; return true }
            validatorPower := validator.GetValidatorPower()
            shares := validator.GetDelegatorShares()
            deduction, ok := excluded[validator.GetOperator()]
            if !ok { deduction=math.LegacyZeroDec() }
            if deduction.IsNegative() || deduction.GT(shares) || !shares.IsPositive() {
                scanErr=fmt.Errorf("invalid governance delegation shares for %s",validator.GetOperator()); return true
            }
            excludedPower := deduction.MulInt(validatorPower).QuoTruncate(shares)
            // The integer quorum denominator rounds eligible power up by at
            // most one atomic unit per validator, never rounds excluded stake up.
            eligiblePower := validatorPower.Sub(excludedPower.TruncateInt())
			validators[validator.GetOperator()] = v1.NewValidatorGovInfo(
				valBz,
				validatorPower,
				shares,
                deduction,
				v1.WeightedVoteOptions{},
			)
			// Sum up total validator power from active (bonded) validators only
			totalValPower = totalValPower.Add(eligiblePower)
			return false
		}); err != nil {
			return math.LegacyZeroDec(), math.ZeroInt(), nil, err
		}

        if scanErr!=nil { return math.LegacyZeroDec(), math.ZeroInt(), nil, scanErr }
		totalVotingPower := math.LegacyZeroDec()

		results = make(map[v1.VoteOption]math.LegacyDec)
		results[v1.OptionYes] = math.LegacyZeroDec()
		results[v1.OptionAbstain] = math.LegacyZeroDec()
		results[v1.OptionNo] = math.LegacyZeroDec()
		results[v1.OptionNoWithVeto] = math.LegacyZeroDec()

		rng := collections.NewPrefixedPairRange[uint64, sdk.AccAddress](proposal.Id)
		votesToRemove := []collections.Pair[uint64, sdk.AccAddress]{}
		err = k.Votes.Walk(ctx, rng, func(key collections.Pair[uint64, sdk.AccAddress], vote v1.Vote) (bool, error) {
			// if validator, just record it in the map
			voter := key.K2()
            // Defensive even though the module cannot sign transactions.
            if voter.Equals(fund) {
                votesToRemove=append(votesToRemove,key)
                return false,nil
            }

			valAddrStr, err := sk.ValidatorAddressCodec().BytesToString(voter)
			if err != nil {
				return false, err
			}
			if val, ok := validators[valAddrStr]; ok {
				val.Vote = vote.Options
				validators[valAddrStr] = val
			}

			// iterate over all delegations from voter, deduct from any delegated-to validators
			err = sk.IterateDelegations(ctx, voter, func(index int64, delegation stakingtypes.DelegationI) (stop bool) {
				valAddrStr := delegation.GetValidatorAddr()

				if val, ok := validators[valAddrStr]; ok {
					// There is no need to handle the special case that validator address equal to voter address.
					// Because voter's voting power will tally again even if there will be deduction of voter's voting power from validator.
					val.DelegatorDeductions = val.DelegatorDeductions.Add(delegation.GetShares())
					validators[valAddrStr] = val

					// delegation shares * bonded / total shares
					votingPower := delegation.GetShares().MulInt(val.BondedTokens).QuoTruncate(val.DelegatorShares)

					for _, option := range vote.Options {
						weight, _ := math.LegacyNewDecFromStr(option.Weight)
						subPower := votingPower.MulTruncate(weight)
						results[option.Option] = results[option.Option].Add(subPower)
					}
					totalVotingPower = totalVotingPower.Add(votingPower)
				}

				return false
			})
			if err != nil {
				return false, err
			}

			votesToRemove = append(votesToRemove, key)
			return false, nil
		})
		if err != nil {
			return math.LegacyZeroDec(), math.ZeroInt(), nil, fmt.Errorf("error while iterating delegations: %w", err)
		}

		// remove all votes from store
		for _, key := range votesToRemove {
			if err := k.Votes.Remove(ctx, key); err != nil {
				return math.LegacyDec{}, math.ZeroInt(), nil, fmt.Errorf("error while removing vote (%d/%s): %w", key.K1(), key.K2(), err)
			}
		}

		// iterate over the validators again to tally their voting power
		for _, val := range validators {
			if len(val.Vote) == 0 {
				continue
			}

			sharesAfterDeductions := val.DelegatorShares.Sub(val.DelegatorDeductions)
            if sharesAfterDeductions.IsNegative() { return math.LegacyZeroDec(),math.ZeroInt(),nil,fmt.Errorf("governance deductions exceed validator shares") }
			votingPower := sharesAfterDeductions.MulInt(val.BondedTokens).QuoTruncate(val.DelegatorShares)

			for _, option := range val.Vote {
				weight, _ := math.LegacyNewDecFromStr(option.Weight)
				subPower := votingPower.MulTruncate(weight)
				results[option.Option] = results[option.Option].Add(subPower)
			}
			totalVotingPower = totalVotingPower.Add(votingPower)
		}

		return totalVotingPower, totalValPower, results, nil
	}
}

