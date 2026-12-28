package evmd

import (
    "strings"
    "testing"
    transfertypes "github.com/cosmos/ibc-go/v11/modules/apps/transfer/types"
)

func testnetUSDCFixture() *RegisterIBCAssetProposal {
    p := ibcAssetFixture()
    p.Name = "Testnet USD Coin"
    p.SourceChainId = testnetSettlementSourceChain
    p.SourceDenom = testnetSettlementSourceDenom
    p.LocalChannelId = "channel-0"
    p.SourceChannelId = "channel-77200"
    p.ClientId = "07-tendermint-0"
    p.ConnectionId = "connection-0"
    p.DestinationDenom = transfertypes.Denom{Base:p.SourceDenom, Trace:[]transfertypes.Hop{transfertypes.NewHop("transfer", p.LocalChannelId)}}.IBCDenom()
    return p
}

func TestYokefellowTestnetSettlementVerifiedRoute(t *testing.T) {
    p := testnetUSDCFixture()
    if p.DestinationDenom != testnetSettlementVoucher { t.Fatal("verified voucher hash mismatch") }
    if err := p.ValidateBasic(); err != nil { t.Fatal(err) }
    if !isApprovedTestnetUSDC(p) { t.Fatal("verified route rejected") }
    if err := validateTestnetSettlementRegistration(false, p); err == nil {
        t.Fatal("testnet asset accepted before upgrade")
    }
    if err := validateTestnetSettlementRegistration(true, p); err != nil { t.Fatal(err) }
    mainnet := ibcAssetFixture()
    if err := validateTestnetSettlementRegistration(false, mainnet); err != nil { t.Fatal("pre-upgrade policy unexpectedly changed",err) }
    if err := validateTestnetSettlementRegistration(true, mainnet); err == nil { t.Fatal("mainnet quote accepted on activated testnet") }
}

func TestYokefellowTestnetSettlementRejectAliases(t *testing.T) {
    for label, change := range map[string]func(*RegisterIBCAssetProposal){
        "wrong symbol": func(p *RegisterIBCAssetProposal){p.Symbol="FAKE"},
        "wrong name": func(p *RegisterIBCAssetProposal){p.Name="USD Coin"},
        "wrong chain": func(p *RegisterIBCAssetProposal){p.SourceChainId="injective-1"},
        "wrong decimal": func(p *RegisterIBCAssetProposal){p.Decimals=18},
        "wrong source case": func(p *RegisterIBCAssetProposal){p.SourceDenom=strings.ToLower(p.SourceDenom)},
        "wrong remote channel": func(p *RegisterIBCAssetProposal){p.SourceChannelId="channel-77201"},
        "wrong local channel": func(p *RegisterIBCAssetProposal){p.LocalChannelId="channel-1"},
        "wrong client": func(p *RegisterIBCAssetProposal){p.ClientId="07-tendermint-1"},
        "wrong connection": func(p *RegisterIBCAssetProposal){p.ConnectionId="connection-1"},
        "wrong voucher": func(p *RegisterIBCAssetProposal){p.DestinationDenom="ibc/"+strings.Repeat("A",64)},
    } {
        t.Run(label,func(t *testing.T){
            p:=testnetUSDCFixture()
            change(p)
            if isApprovedTestnetUSDC(p) { t.Fatal("alias accepted") }
            if err:=p.ValidateBasic();err==nil { t.Fatal("invalid proposal accepted") }
        })
    }
}


func TestYokefellowTestnetSettlementCombinedAuthorization(t *testing.T) {
    hash := strings.Repeat("b",64)
    p,err := testnetCombinedRegistrationProposal(testnetRegistrationInfoPrefix+hash)
    if err != nil || !isApprovedTestnetUSDC(p) { t.Fatalf("valid combined registration rejected: %v",err) }
    if p.EvidenceSha256 != hash { t.Fatal("evidence digest changed") }
    for _,info := range []string{"", hash, testnetRegistrationInfoPrefix+strings.Repeat("0",64),
        testnetRegistrationInfoPrefix+strings.ToUpper(hash), testnetRegistrationInfoPrefix+hash+"x",
        testnetRegistrationInfoPrefix+"bad"} {
        if _,err:=testnetCombinedRegistrationProposal(info);err==nil { t.Fatal("malformed or absent authorization accepted") }
    }
}
