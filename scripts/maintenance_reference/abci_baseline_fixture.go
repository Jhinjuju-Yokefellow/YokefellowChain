// Offline, deterministic ABCI differential fixture. Never connect this program
// to a live node. Only use a fresh standalone ABCI server on the exact loopback
// address below. No P2P, signer keys, or real consensus votes are used.
package main

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"os"
	"time"

	abcicli "github.com/cometbft/cometbft/abci/client"
	abci "github.com/cometbft/cometbft/abci/types"
	cmtproto "github.com/cometbft/cometbft/proto/tendermint/types"
	cmttypes "github.com/cometbft/cometbft/types"
	genutiltypes "github.com/cosmos/cosmos-sdk/x/genutil/types"
)

const fixtureAddr = "tcp://127.0.0.1:27658"

type step struct {
	Height int64 `json:"height"`
	FinalizeHash string `json:"finalize_app_hash"`
	CommittedHash string `json:"committed_app_hash"`
	ResponseHash string `json:"finalize_response_hash"`
}
type result struct {
	InitResponseHash string `json:"init_response_hash"`
	ValidatorSetHash string `json:"validator_set_hash"`
	ValidatorCount int `json:"validator_count"`
	TotalVotingPower int64 `json:"total_voting_power"`
	Blocks []step `json:"blocks"`
}

func must(err error) {
	if err != nil {
		panic(err)
	}
}

func hashBytes(b []byte) string {
	sum := sha256.Sum256(b)
	return hex.EncodeToString(sum[:])
}

func main() {
	if len(os.Args) != 2 {
		panic("usage: offline-abci-fixture GENESIS_JSON")
	}
	appGenesis, err := genutiltypes.AppGenesisFromFile(os.Args[1])
	must(err)
	must(appGenesis.ValidateAndComplete())
	gen, err := appGenesis.ToGenesisDoc()
	must(err)
	if gen.ChainID != "yokefellow-testnet-2" || gen.InitialHeight != 1 {
		panic("unexpected fixture identity")
	}
	ctx, cancel := context.WithTimeout(context.Background(), 90*time.Second)
	defer cancel()
	client, err := abcicli.NewClient(fixtureAddr, "socket", true)
	must(err)
	must(client.Start())
	defer client.Stop()
	info, err := client.Info(ctx, &abci.RequestInfo{})
	must(err)
	if info.LastBlockHeight != 0 {
		panic("must use a fresh standalone fixture application")
	}
	genVals := make([]*cmttypes.Validator, len(gen.Validators))
	for i, v := range gen.Validators {
		genVals[i] = cmttypes.NewValidator(v.PubKey, v.Power)
	}
	var initialUpdates []abci.ValidatorUpdate
	if len(genVals) > 0 {
		initialUpdates = cmttypes.TM2PB.ValidatorUpdates(cmttypes.NewValidatorSet(genVals))
	}
	params := gen.ConsensusParams.ToProto()
	initRes, err := client.InitChain(ctx, &abci.RequestInitChain{
		Time: gen.GenesisTime, ChainId: gen.ChainID, InitialHeight: gen.InitialHeight,
		ConsensusParams: &params, Validators: initialUpdates,
		AppStateBytes: gen.AppState,
	})
	must(err)
	vals, err := cmttypes.PB2TM.ValidatorUpdates(initRes.Validators)
	must(err)
	if len(vals) != 18 {
		panic(fmt.Sprintf("expected 18 initialized validators, got %d", len(vals)))
	}
	set := cmttypes.NewValidatorSet(vals)
	if set.TotalVotingPower() != 18*750000 {
		panic(fmt.Sprintf("unexpected voting power %d", set.TotalVotingPower()))
	}
	for _, v := range set.Validators {
		if v.VotingPower != 750000 {
			panic("unexpected validator voting power")
		}
	}
	initBytes, err := initRes.Marshal()
	must(err)
	out := result{
		InitResponseHash: hashBytes(initBytes),
		ValidatorSetHash: hex.EncodeToString(set.Hash()),
		ValidatorCount: len(vals), TotalVotingPower: set.TotalVotingPower(),
	}
	for height := gen.InitialHeight; height < gen.InitialHeight+4; height++ {
		commit := abci.CommitInfo{}
		if height > gen.InitialHeight {
			for i, v := range set.Validators {
				flag := cmtproto.BlockIDFlagCommit
				// Simulate one missed signing opportunity at height 2. This is
				// an offline ABCI input, not a signed or broadcast network vote.
				if height == gen.InitialHeight+1 && i == 0 {
					flag = cmtproto.BlockIDFlagAbsent
				}
				commit.Votes = append(commit.Votes, abci.VoteInfo{
					Validator: abci.Validator{Address: v.Address, Power: v.VotingPower},
					BlockIdFlag: flag,
				})
			}
		}
		blockHash := sha256.Sum256([]byte(fmt.Sprintf("offline-baseline-%d", height)))
		resp, err := client.FinalizeBlock(ctx, &abci.RequestFinalizeBlock{
			Height: height, Time: gen.GenesisTime.Add(time.Duration(height-1)*5*time.Second),
			Hash: blockHash[:], NextValidatorsHash: set.Hash(),
			ProposerAddress: set.GetProposer().Address, DecidedLastCommit: commit,
		})
		must(err)
		if len(resp.AppHash) != sha256.Size || len(resp.ValidatorUpdates) != 0 || len(resp.TxResults) != 0 {
			panic("unexpected application hash, validator-set change, or transaction in empty deterministic fixture")
		}
		respBytes, err := resp.Marshal()
		must(err)
		_, err = client.Commit(ctx, &abci.RequestCommit{})
		must(err)
		committed, err := client.Info(ctx, &abci.RequestInfo{})
		must(err)
		if committed.LastBlockHeight != height || !bytes.Equal(resp.AppHash, committed.LastBlockAppHash) {
			panic("committed state does not match FinalizeBlock")
		}
		out.Blocks = append(out.Blocks, step{
			Height: height, FinalizeHash: hex.EncodeToString(resp.AppHash),
			CommittedHash: hex.EncodeToString(committed.LastBlockAppHash),
			ResponseHash: hashBytes(respBytes),
		})
		set.IncrementProposerPriority(1)
	}
	must(json.NewEncoder(os.Stdout).Encode(out))
}
