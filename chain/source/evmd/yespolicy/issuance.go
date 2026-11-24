package yespolicy

import (
 "fmt"
 "math/big"
 "time"
)

const (
 EmissionYears = 23
 YearSeconds int64 = 365 * 24 * 60 * 60
 MaxSupplyFellows = "912502138000000000000000000"
 YearOneFellows = "65871016074533234203852910"
)

func integer(value string) *big.Int {
 n, ok := new(big.Int).SetString(value, 10)
 if !ok { panic("invalid YES policy constant") }
 return n
}

// AnnualCap returns the original YES issuance schedule in integer fellows.
// Year 23 reconciles all integer truncation against the original supply ceiling.
func AnnualCap(year int) (*big.Int, error) {
 if year < 1 || year > EmissionYears { return nil, fmt.Errorf("invalid emission year %d", year) }
 cap := integer(YearOneFellows)
 prior := new(big.Int)
 for y := 1; y < EmissionYears; y++ {
  if y == year { return cap, nil }
  prior.Add(prior, cap)
  cap.Mul(cap, big.NewInt(95)).Quo(cap, big.NewInt(100))
 }
 return new(big.Int).Sub(integer(MaxSupplyFellows), prior), nil
}

// Allocation gives the validator reserve 5% (rounded down to fellows),
// with every remaining fellow assigned to the treasury.
func Allocation(amount *big.Int) (reserve, treasury *big.Int, err error) {
 if amount == nil || amount.Sign() < 0 || amount.Cmp(integer(MaxSupplyFellows)) > 0 { return nil, nil, fmt.Errorf("invalid YES issuance amount") }
 reserve = new(big.Int).Mul(amount, big.NewInt(5))
 reserve.Quo(reserve, big.NewInt(100))
 treasury = new(big.Int).Sub(amount, reserve)
 return reserve, treasury, nil
}

// DueThrough uses consensus block time, never the local wall clock.
// Year one begins at genesis; overdue years remain available after year 23.
func DueThrough(genesis, block time.Time) int {
 if block.Before(genesis) { return 0 }
 // Compare calendar-independent 365-day boundaries; avoids Duration overflow.
 for year := EmissionYears; year >= 1; year-- {
  if !block.Before(genesis.Add(time.Duration(int64(year-1)*YearSeconds)*time.Second)) { return year }
 }
 return 0
}
