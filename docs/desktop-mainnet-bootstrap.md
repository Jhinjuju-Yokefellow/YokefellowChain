# Founder desktop bootstrap

Temporary single-machine mainnet, four equal-voting validators, one public sentry and one separate RPC node. This is not decentralized or fault tolerant at the host level. A PC, WSL, power or internet outage can stop all block production. Keep the existing primary identity; never duplicate consensus keys or start a prepared node.

Run from the repository in WSL:

```bash
mkdir -p ~/yokefellow-mainnet
python3 scripts/prepare_desktop_bootstrap.py --binary .sandbox/yokefellow-mainnet/build/evmd --binary-sha ce7e52d35f04390ab6e2d4ec4cae5655c5a7dd421d84d6abd5fa7880a38b5461 > ~/yokefellow-mainnet/public-identities.json
```

Only the public identities are emitted to stdout; the private keys stay in their distinct node homes. The script can be resumed if prepared identity files already exist. It deliberately does not start services.

| Role | Instance | P2P | Local Comet RPC |
|---|---|---:|---:|
| validator 1 | primary | 26656 | 26657 |
| validator 2 | validator-2 | 26756 | 26757 |
| validator 3 | validator-3 | 26856 | 26857 |
| validator 4 | validator-4 | 26956 | 26957 |
| sentry | sentry-1 | 27056 | 27057 |
| RPC | rpc-1 | 27156 | 27157 |

RPC instance EVM HTTP 9045 / WS 9046. Validators in bootstrap mode listen on loopback and connect to the local sentry; the sentry lists the validator IDs as private persistent peers and allows multiple connections from the same IP. Use `--bootstrap-local --prepared` for each role's installation with the final genesis and reviewed peer list. Named validators require the explicit bootstrap flag. Keep validator keys and sign state separate, and do not advertise validator endpoints. Public connectivity needs separate validation: WSL networking, router/firewall, reachable public P2P (or relay) and HTTPS RPC proxy. Do not expose raw validator RPC. The previous distributed configuration remains supported.

Reward policy: funded from the treasury's existing allocation only; no issuance or fee changes. Before activation approve the number of awards, total budget, bond requirement, minimum participation period, objective uptime criteria, independent operator checks, and payout schedule. Record actual bonded validator and consensus identity, check participation from chain evidence, exclude founder nodes, prevent duplicate awards, and use treasury-authorized auditable payouts. A download or application alone earns nothing. Do not retire founder voting power until independent bonded voting power can maintain quorum with safety margin; no automatic retirement.

Neither an internet endpoint nor genesis is created by these changes. The shared-host configuration and resource use still require verification against the actual executable before starting.
