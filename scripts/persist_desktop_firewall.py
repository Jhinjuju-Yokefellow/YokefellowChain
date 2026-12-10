#!/usr/bin/env python3
"""Persist the six-node bootstrap firewall, without enabling or starting any chain service."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path("/etc/yokefellow")
NAMES = ["validator-2", "validator-3", "validator-4", "sentry-1", "rpc-1"]
TABLES = [("yokefellow", ROOT/"firewall.nft")] + [
    ("yf_"+n.replace("-","_"), ROOT/"instances"/n/"firewall.nft") for n in NAMES]
EXTRA = "yf_bootstrap_ingress"
UNITS = ["yokefellow-node.service"] + ["yokefellow-node-"+n+".service" for n in NAMES]
SERVICE = "yokefellow-bootstrap-firewall.service"
EXEC = Path("/usr/local/sbin/yokefellow-bootstrap-firewall")

def run(*args, **kw):
    return subprocess.run(args, check=True, text=True, **kw)

def trusted(path):
    for p in [path, *path.parents]:
        if p.is_symlink() or p.stat().st_uid != 0 or p.stat().st_mode & 0o022:
            raise ValueError("Untrusted firewall path: "+str(p))
    return path.read_text()

def load():
    rules = []
    for name, path in TABLES:
        contents = trusted(path)
        if not contents.startswith("table inet "+name+" {") or len(re.findall(r"\btable\s+inet\b", contents)) != 1:
            raise ValueError("Unexpected generated firewall table: "+name)
        rules.append(contents)
    # The RPC full node connects locally to the sentry; only the sentry is intended
    # for public P2P. Keep the RPC P2P listener inaccessible from non-loopback.
    rules.append("table inet "+EXTRA+" {\n chain input {\n"
                 "  type filter hook input priority -10; policy accept;\n"
                 '  iifname != "lo" tcp dport 27156 drop\n'
                 " }\n}\n")
    current = run("nft","list","tables",capture_output=True).stdout.splitlines()
    owned = [n for n,_ in TABLES]+[EXTRA]
    # Atomically replace only the explicitly managed Yokefellow tables.
    prefix = ["delete table inet "+n for n in owned if "table inet "+n in current]
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"rules.nft"
        path.write_text("\n".join(prefix+rules)+"\n")
        run("nft","-c","-f",str(path))
        run("nft","-f",str(path))
    print("PASS: seven managed firewall tables loaded; unrelated tables untouched.")

def install():
    for unit in UNITS:
        if subprocess.run(["systemctl","is-active","--quiet",unit]).returncode == 0:
            raise ValueError("Chain service already active: "+unit)
    if not shutil.which("nft"):
        raise ValueError("nftables required")
    for _,path in TABLES:
        trusted(path)
    # Validate and apply before attaching dependencies.
    load()
    run("install","-m","0755",str(Path(__file__).resolve()),str(EXEC))
    unitpath = Path("/etc/systemd/system")/SERVICE
    unitpath.write_text("[Unit]\nDescription=Yokefellow bootstrap firewall\n"
                        "After=nftables.service ufw.service\nBefore="+" ".join(UNITS)+"\n"
                        "[Service]\nType=oneshot\nExecStart="+str(EXEC)+" --load\n"
                        "RemainAfterExit=yes\n[Install]\nWantedBy=multi-user.target\n")
    unitpath.chmod(0o644)
    for unit in UNITS:
        path = Path("/etc/systemd/system")/(unit+".d")
        path.mkdir(mode=0o755,exist_ok=True)
        f = path/"10-bootstrap-firewall.conf"
        f.write_text("[Unit]\nRequires="+SERVICE+"\nAfter="+SERVICE+"\n")
        f.chmod(0o644)
    run("systemctl","daemon-reload")
    run("systemctl","enable","--now",SERVICE)
    print("PASS: firewall enabled at boot and required by all six nodes.")
    print("No chain service enabled or started. Windows/router and external reachability remain separate.")

if __name__ == "__main__":
    if os.geteuid() != 0:
        raise SystemExit("Run with sudo")
    if sys.argv[1:] == ["--install"]:
        install()
    elif sys.argv[1:] == ["--load"]:
        load()
    else:
        raise SystemExit("Use --install or --load")
