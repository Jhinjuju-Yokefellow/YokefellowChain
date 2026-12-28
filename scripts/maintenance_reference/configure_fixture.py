"""Configure only disposable CI fixture homes; never touch a live node."""
import sys
from pathlib import Path
import os
import tomllib

# Use exactly the reviewed installer's fail-on-drift TOML editor.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "deploy" / "node"))
from node import set_toml


def configure(home: Path, runner_temp: Path) -> None:
    home = home.resolve()
    runner_temp = runner_temp.resolve()
    if home.parent.parent != runner_temp or not home.parent.name.startswith("rc3-fixtures.") or home.name not in {"original", "rebuilt"}:
        raise ValueError("refusing a non-disposable fixture path")
    config = home / "config" / "config.toml"
    app = home / "config" / "app.toml"
    set_toml(config, {
        ("mempool", "type"): "app",
        ("p2p", "laddr"): "tcp://127.0.0.1:27656",
        ("p2p", "persistent_peers"): "",
        ("p2p", "seeds"): "",
        ("p2p", "pex"): False,
        ("rpc", "laddr"): "tcp://127.0.0.1:27657",
        ("rpc", "unsafe"): False,
        ("statesync", "enable"): False,
        ("instrumentation", "prometheus"): False,
    })
    set_toml(app, {
        ("", "minimum-gas-prices"): "100000000000yoke",
        ("api", "enable"): False,
        ("grpc", "enable"): False,
        ("grpc-web", "enable"): False,
        ("json-rpc", "enable"): False,
        ("evm", "evm-chain-id"): 9653002,
    })
    assert tomllib.loads(config.read_text())["mempool"]["type"] == "app"
    assert tomllib.loads(app.read_text())["mempool"]["max-txs"] > -1


if __name__ == "__main__":
    if len(sys.argv) != 2 or "RUNNER_TEMP" not in os.environ:
        raise SystemExit("CI-only disposable fixture setup")
    configure(Path(sys.argv[1]), Path(os.environ["RUNNER_TEMP"]))
