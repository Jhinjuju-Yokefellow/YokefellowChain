// Package randomness verifies the standard unchained BLS beacon transcript.
// It does not generate randomness, manage key shares, or trust a relay.
package randomness

import (
 "bytes"
 "crypto/sha256"
 "encoding/binary"

 bls "github.com/consensys/gnark-crypto/ecc/bls12-381"
)

// Compatible with drand's bls-unchained-g1-rfc9380 ciphersuite.
// Consensus pins the library through the upstream Go module dependency.
const domain = "BLS_SIG_BLS12381G1_XMD:SHA-256_SSWU_RO_NUL_"

func roundDigest(round uint64) [32]byte {
 var encoded [8]byte
 binary.BigEndian.PutUint64(encoded[:], round)
 return sha256.Sum256(encoded[:])
}

// VerifyBeacon checks canonical compressed G2 (96-byte) public keys and G1
// (48-byte) signatures. Reject infinity, invalid subgroup, noncanonical encoding
// and round zero. Never accept caller-supplied random bytes.
func VerifyBeacon(round uint64, publicKey, signature []byte) (bool, [32]byte) {
 var zero [32]byte
 if round == 0 || len(publicKey) != 96 || len(signature) != 48 {
  return false, zero
 }
 var pk bls.G2Affine
 var sig bls.G1Affine
 if n, err := pk.SetBytes(publicKey); err != nil || n != 96 {
  return false, zero
 }
 if n, err := sig.SetBytes(signature); err != nil || n != 48 {
  return false, zero
 }
 if pk.IsInfinity() || sig.IsInfinity() || !pk.IsOnCurve() || !sig.IsOnCurve() ||
  !pk.IsInSubGroup() || !sig.IsInSubGroup() {
  return false, zero
 }
 canonicalPK := pk.Bytes()
 canonicalSig := sig.Bytes()
 if !bytes.Equal(canonicalPK[:], publicKey) || !bytes.Equal(canonicalSig[:], signature) {
  return false, zero
 }
 digest := roundDigest(round)
 h, err := bls.HashToG1(digest[:], []byte(domain))
 if err != nil {
  return false, zero
 }
 _, _, _, g2 := bls.Generators()
 var neg bls.G1Affine
 neg.Neg(&sig)
 ok, err := bls.PairingCheck([]bls.G1Affine{h, neg}, []bls.G2Affine{pk, g2})
 if err != nil || !ok {
  return false, zero
 }
 return true, sha256.Sum256(signature)
}
