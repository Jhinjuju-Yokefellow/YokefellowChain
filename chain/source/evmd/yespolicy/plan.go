package yespolicy

import (
 "fmt"
 "math/big"
 "time"
)

// AnnualPlan describes newly minted amounts only. Genesis funding is
// deducted from the first year's treasury allocation, never from the reserve.
type AnnualPlan struct {
 Through int
 Mint *big.Int
 Treasury *big.Int
 Reserve *big.Int
}

func Plan(start, now time.Time, issuedThrough int, genesisCredit *big.Int) (AnnualPlan, error) {
 p := AnnualPlan{Mint: new(big.Int), Treasury: new(big.Int), Reserve: new(big.Int)}
 if start.IsZero() || issuedThrough < 0 || issuedThrough > EmissionYears || genesisCredit == nil || genesisCredit.Sign() < 0 {
  return p, fmt.Errorf("invalid issuance state")
 }
 first, _ := AnnualCap(1)
 _, firstTreasury, _ := Allocation(first)
 if genesisCredit.Cmp(firstTreasury) > 0 { return p, fmt.Errorf("genesis exceeds first-year treasury allocation") }
 due := DueThrough(start, now)
 if due <= issuedThrough { return p, fmt.Errorf("no annual YES issuance due") }
 for y := issuedThrough + 1; y <= due; y++ {
  cap, _ := AnnualCap(y)
  reserve, treasury, _ := Allocation(cap)
  if y == 1 { treasury.Sub(treasury, genesisCredit) }
  p.Treasury.Add(p.Treasury, treasury)
  p.Reserve.Add(p.Reserve, reserve)
 }
 p.Mint.Add(p.Treasury, p.Reserve)
 p.Through = due
 return p, nil
}

// GrossIssued includes any initial supply credited to the first issuance.
// It deliberately does not derive mint authority from current bank supply.
func GrossIssued(through int, genesisCredit *big.Int) (*big.Int, error) {
 if through < 0 || through > EmissionYears || genesisCredit == nil || genesisCredit.Sign() < 0 { return nil, fmt.Errorf("invalid issuance ledger") }
 first, _ := AnnualCap(1)
 _, treasury, _ := Allocation(first)
 if genesisCredit.Cmp(treasury) > 0 { return nil, fmt.Errorf("invalid genesis credit") }
 if through == 0 { return new(big.Int).Set(genesisCredit), nil }
 total := new(big.Int)
 for year := 1; year <= through; year++ { cap, _ := AnnualCap(year); total.Add(total, cap) }
 return total, nil
}
