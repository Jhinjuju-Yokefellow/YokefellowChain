package randomness

import (
 "crypto/sha256"
 "encoding/hex"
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

// Independent RFC9380 G1-signature vector from the upstream drand client's
// walkthrough beacon test. This is not a production group key.
// https://github.com/drand/drand-client/blob/a9c24d4c58e6bb90e198ed25c17fdaece65387ae/test/beacon-verification.test.ts#L158-L185
func TestUpstreamDrandWalkthroughRound38(t *testing.T) {
 key, err := hex.DecodeString("81d320f220ee9c79e60e19dedc838c31e3ab919b15481e9feb52f643628c4f6a13fdc52129493875a818109d767272ca0541cbcdcea9335f2870d781b39b845ba8cbd44fdfe4967781cf72ca5917fc9398bcf97ca0548ed5a709016c4b1ff0f3")
 if err != nil { t.Fatal(err) }
 sig, err := hex.DecodeString("95c93585c513ebbcb4777ff15599b3140e5ec0295faa0e483f3deadd88fa6d43f0d3703e3a4ce106e8fd6c6987f32126")
 if err != nil { t.Fatal(err) }
 ok, output := VerifyBeacon(38,key,sig)
 if !ok || hex.EncodeToString(output[:]) != "b2fc21325a24904a6a9e81a6c63f65f6cec3f0b2400df3f4a56b214770e9ccca" { t.Fatal("upstream beacon rejected") }
 if ok, _ := VerifyBeacon(55,key,sig); ok { t.Fatal("proof accepted for different round") }
}
