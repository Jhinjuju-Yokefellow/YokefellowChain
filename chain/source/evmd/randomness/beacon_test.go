package randomness

import (
 "crypto/sha256"
 "math/big"
 "testing"

 bls "github.com/consensys/gnark-crypto/ecc/bls12-381"
)

// Deterministic unit-test key only. No single-key production beacon is implied.
func fixture(t *testing.T, round uint64, scalar int64) ([]byte, []byte) {
 t.Helper()
 secret := big.NewInt(scalar)
 var key bls.G2Affine
 key.ScalarMultiplicationBase(secret)
 d := roundDigest(round)
 h, err := bls.HashToG1(d[:], []byte(domain))
 if err != nil { t.Fatal(err) }
 var sig bls.G1Affine
 sig.ScalarMultiplication(&h, secret)
 k, s := key.Bytes(), sig.Bytes()
 return k[:], s[:]
}

func TestBeaconProof(t *testing.T) {
 key, sig := fixture(t, 42, 17)
 ok, randomness := VerifyBeacon(42, key, sig)
 if !ok || randomness != sha256.Sum256(sig) { t.Fatal("valid proof rejected") }
 other, _ := fixture(t, 42, 18)
 badSig := append([]byte(nil), sig...)
 badSig[47] ^= 1
 infinitySig := make([]byte, 48); infinitySig[0] = 0xc0
 infinityKey := make([]byte, 96); infinityKey[0] = 0xc0
 cases := []struct{ round uint64; key, sig []byte }{
  {0,key,sig}, {43,key,sig}, {42,other,sig}, {42,key,badSig},
  {42,key[:95],sig}, {42,key,sig[:47]}, {42,infinityKey,sig}, {42,key,infinitySig},
 }
 for i, c := range cases {
  ok, value := VerifyBeacon(c.round,c.key,c.sig)
  if ok || value != ([32]byte{}) { t.Fatalf("invalid proof %d accepted",i) }
 }
}
