# Founding validators — Yokefellow Layer 1

**Status: pre-genesis | December 15, 2026**

Yokefellow Inc. is preparing an independent network that enables developers and operators to build customizable digital economies using Buckets, programmable assets, markets and application logic. We seek independent Cosmos infrastructure operators to participate in genesis or join the network shortly afterward.

## Network at a glance

| Parameter | Current preparation |
| --- | --- |
| Consensus | CometBFT proof of stake, Cosmos SDK and Cosmos EVM |
| EVM chain ID | 9653 |
| Cosmos chain ID | yokefellow-1 (working identity; confirm against final genesis) |
| Native currency | YES — Yokefellow Empowerment System |
| Base denomination | yoke; 18 decimals |
| Block profile | 5-second commit timeout; 30,000,000 max block gas; empty blocks enabled |
| Launch state | Production tooling prepared; permanent genesis not started |

The network has completed multi-validator development testing and fresh-chain continuous integration checks. We are coordinating the founding validator set and preparing for genesis. Independent operators are invited to participate in the initial validator set or join through staking after launch.

## Validator economics

The implemented issuance policy has 23 annual tranches and a lifetime issuance ceiling of 912,502,138 YES. Annual issuance decreases 5% with final rounding reconciliation. Year one: 65,871,016.074533234203852910 YES; 5% (3,293,550.803726661710192645 YES) reserved network-wide for validator distribution; 95% treasury before genesis credit. Reserve tranches vest over 365 days from actual issuance. Collected native YES fees are split 60% to Cosmos distribution (validators and delegators), 20% to the network infrastructure reserve and 20% to treasury. The separate platform service fee is 2%. Standard staking, commission and rounding rules apply. No guaranteed market value, individual reward or fiat return is promised. Founding incentives beyond protocol rewards, bonds, commission and allocations must be agreed and documented separately; no reward for application alone.

The [YES Tokenomics reference](https://yokefellow.io/papers/yes-tokenomics) provides all 23 annual issuance tranches, the cumulative scheduled supply, validator reserves, treasury allocations and exact downloadable data.

The proposed founding program supports up to 19 independently controlled validators plus one separate Yokefellow-owned validator outside the buyout program with a target total bond of 750,000 YES each, funded from the first-year treasury allocation. Standard stake-weighted consensus, top 100 eligible validators and a proposed 1 YES self-delegation minimum are retained; no fixed million-YES total stake minimum or reserved seats. The proposed 50/50 buyout uses net rewards attributable to the separately owned treasury delegation, after normal commission, for compensation and replacement bonded capital. See the [independence program](founding-independence-program.md) for verification, funding and release gates. The RC4 candidate retains the founding settlement, authorized post-genesis admission, signed voluntary exit, recovery, and governance exclusion. The prior RC3 offline keeper and signed transaction regressions passed; revised RC4 targets require verification; independent rehearsal and final release approval remain separate.

RC4 candidate native governance: protocol-owned `yokefellow_founding` delegations retain full consensus and reward weight but are excluded from governance votes (including inherited votes) and quorum. All other eligible bonded YES, including the company's own stake, operator-owned replacement stake and ordinary public delegations, follows standard Cosmos voting and delegation override rules. With four independent operators and one company validator at genesis, the company has 20% of consensus power and approximately 99.9995% of eligible governance weight; with nineteen, 5% and approximately 99.9975%, respectively. This is initial governance concentration, not a permanent veto or voting multiplier. Governance power changes as eligible ownership and bonds change. Software upgrades remain governance-controlled; these rules do not make economic policy immutable. Independent rehearsal and permanent release approval are pending.

## Operator expectations

Operate a dedicated Linux system with reliable power/connectivity, SSD capacity sized for actual workload, monitored systemd services and secure peer connectivity. Two trusted sentries across independent failure domains are strongly recommended, not mandatory. Shared sentries or reviewed equivalent protection are acceptable. Public RPC is optional and a separate role. Keep consensus signing keys and staking wallet separate. Use unique consensus keys, exclusive signing state and tested recovery; never clone or restore stale validator signing state. Agree on source/build verification, upgrades, monitoring and incident coordination. Hardware requirements and operating costs should be confirmed with operators, not advertised as benchmarked.

## Enrollment

**Rehearsal and genesis dates are pending final confirmation.** See the [founding validator onboarding package](founding-validator-package.md) for the enrollment process. Exact UTC scheduling, final genesis and allocations require approval. [RC3 offline verification](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/actions/runs/49672449314) is available for operator review.

1. [Submit an enrollment application](https://yokefellow.io/validators), or contact Yokefellow through [Discord](https://discord.gg/ykr5cbcfej) or [jhinjuju@yokefellow.io](mailto:jhinjuju@yokefellow.io), or the [official website](https://yokefellow.io) with organization, infrastructure/region, Cosmos experience, intended role, and contact method.
2. Agree on founding or post-genesis participation, staking funding, commission, voting power, connectivity and operating expectations. No funds or secrets are requested at introduction.
3. Review the [public YokefellowChain source](https://github.com/Jhinjuju-Yokefellow/YokefellowChain), [node operator guide](../deploy/node/README.md) and [mainnet release instructions](mainnet-release.md). Coordinate release artifacts and verified fingerprints through the agreed operator channel.
4. Generate your own node and consensus keys on the final host using the installer; send only the public enrollment record and public staking address. Never send keys, recovery phrase, keyring, or signing state.
5. For genesis, sign your own create-validator transaction against the agreed unsigned template; exchange only signed public gentx. If joining after genesis, independently verify the release and genesis, sync, and register through standard staking.
6. Verify exact final genesis digest, peer configuration and release approval before starting. No permanent launch date or public RPC is asserted here.

Technical references: [mainnet release and genesis](mainnet-release.md), [node installation and operations](../deploy/node/README.md), [protocol implementation](../chain/source/evmd/yespolicy/). A candidate is not an approved launch artifact.
