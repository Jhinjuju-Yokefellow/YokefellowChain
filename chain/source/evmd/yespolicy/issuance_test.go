package yespolicy

import (
 "math/big"
 "testing"
 "time"
)

func TestAnnualSchedule(t *testing.T) {
 total := new(big.Int)
 var previous *big.Int
 for y := 1; y <= EmissionYears; y++ {
  amount, err := AnnualCap(y)
  if err != nil || amount.Sign() <= 0 { t.Fatalf("year %d: %v", y, err) }
  if y == 1 && amount.String() != YearOneFellows { t.Fatal("wrong first year") }
  if y > 1 && y < EmissionYears {
   want := new(big.Int).Quo(new(big.Int).Mul(previous, big.NewInt(95)), big.NewInt(100))
   if amount.Cmp(want) != 0 { t.Fatalf("wrong decay year %d", y) }
  }
  reserve, treasury, err := Allocation(amount)
  if err != nil || new(big.Int).Add(reserve, treasury).Cmp(amount) != 0 { t.Fatalf("allocation mismatch year %d", y) }
  if reserve.Cmp(new(big.Int).Quo(new(big.Int).Mul(amount, big.NewInt(5)), big.NewInt(100))) != 0 { t.Fatalf("wrong reserve year %d", y) }
  total.Add(total, amount)
  previous = amount
 }
 if total.String() != MaxSupplyFellows { t.Fatalf("wrong ceiling: %s", total) }
 for _, y := range []int{0,24} { if _, err := AnnualCap(y); err == nil { t.Fatal("invalid year accepted") } }
 if _, _, err := Allocation(big.NewInt(-1)); err == nil { t.Fatal("negative amount accepted") }
}

func TestEmissionTime(t *testing.T) {
 start := time.Unix(1800000000, 0)
 for _, tc := range []struct{ offset int64; want int }{{-1,0},{0,1},{YearSeconds-1,1},{YearSeconds,2},{22*YearSeconds,23},{24*YearSeconds,23}} {
  if got := DueThrough(start, start.Add(time.Duration(tc.offset)*time.Second)); got != tc.want { t.Fatalf("offset %d: got %d want %d",tc.offset,got,tc.want) }
 }
}
