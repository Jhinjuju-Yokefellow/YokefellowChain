"""Explicit disposable devnet enrollment; secrets remain on the attached volume."""
import base64
import datetime
import json
import os
import re
import subprocess

BOND=100*10**18
FUND=101*10**18
NAME="railway-operator"
def write_once(path,value):
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"w") as f:
        json.dump(value,f)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
def prepare(binary,home):
    keyargs=["--home",str(home),"--keyring-backend","test"]
    def run(*args):
        return subprocess.check_output([str(binary),*args,*keyargs],stderr=subprocess.DEVNULL,text=True,timeout=30).strip()
    keys=json.loads(run("keys","list","--output","json")) or []
    public=home/"config"/"railway-validator-public.json"
    if NAME not in {k["name"] for k in keys}:
        if public.exists():
            raise ValueError("Operator key missing; refuse to replace existing identity")
        subprocess.run([str(binary),"keys","add",NAME,*keyargs,"--output","json"],
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=30)
    account=run("keys","show",NAME,"-a")
    operator=run("keys","show",NAME,"-a","--bech","val")
    if not re.fullmatch(r"yoke1[0-9a-z]{38}",account) or not re.fullmatch(r"yokevaloper1[0-9a-z]{38}",operator):
        raise ValueError("Invalid operator identity")
    k=json.loads((home/"config"/"priv_validator_key.json").read_text())
    pub=k["pub_key"]["value"]
    if k["pub_key"]["type"]!="tendermint/PubKeyEd25519" or len(base64.b64decode(pub,validate=True))!=32:
        raise ValueError("Invalid consensus key")
    manifest={"pubkey":{"@type":"/cosmos.crypto.ed25519.PubKey","key":pub},
              "amount":str(BOND)+"fellow","moniker":"yokefellow-railway",
              "website":"","security":"","details":"Disposable fast devnet independent validator",
              "commission-rate":"0.10","commission-max-rate":"0.20",
              "commission-max-change-rate":"0.01","min-self-delegation":"1"}
    path=home/"config"/"railway-validator.json"
    identity={"account":account,"operator":operator,"consensus_address":k["address"],
              "consensus_pubkey":pub,"bond_fellow":str(BOND),"fund_fellow":str(FUND),
              "commission_rate":"0.10"}
    for f,v in [(path,manifest),(public,identity)]:
        if f.exists():
            if json.loads(f.read_text())!=v: raise ValueError("Existing enrollment identity differs")
        else: write_once(f,v)
    print("VALIDATOR_PUBLIC "+json.dumps(identity),flush=True)
    return identity

def enroll(binary,home,port,identity,status,peers):
    approval=os.getenv("YF_REGISTER_VALIDATOR_ACCOUNT","")
    if not approval: return
    if approval!=identity["account"]: raise ValueError("Registration approval does not match operator")
    attempt=home/"config"/"railway-registration-attempt.json"
    if attempt.exists(): return
    s=status["sync_info"]
    if s["catching_up"] or int(s["latest_block_height"])<=96 or int(peers)<1: return
    ts=datetime.datetime.fromisoformat(s["latest_block_time"].replace("Z","+00:00"))
    if abs((datetime.datetime.now(datetime.timezone.utc)-ts).total_seconds())>30: return
    if int(status["validator_info"]["voting_power"])!=0: return
    node=f"tcp://127.0.0.1:{port}"
    def query(*args):
        result=subprocess.run([str(binary),"query",*args,"--node",node,"--output","json"],
                              capture_output=True,text=True,timeout=15)
        if result.returncode:
            # Read-only queries carry no signing secrets. Preserve bounded diagnostics.
            print("REGISTRATION_QUERY_FAILED "+json.dumps({"query":list(args[:2]),
                  "code":result.returncode,"error":result.stderr[-1200:]}),flush=True)
            result.check_returncode()
        return json.loads(result.stdout)
    validators=query("staking","validators")
    if any(v["operator_address"]==identity["operator"] or v.get("consensus_pubkey",{}).get("key")==identity["consensus_pubkey"] for v in validators["validators"]):
        print("REGISTRATION_ALREADY_EXISTS",flush=True)
        return
    if validators.get("pagination",{}).get("next_key"): raise ValueError("Incomplete validator list")
    coins=query("bank","balances",identity["account"])["balances"]
    if sum(int(c["amount"]) for c in coins if c["denom"]=="fellow")<FUND:
        print("REGISTRATION_WAITING_FOR_FUNDS",flush=True)
        return
    # A durable one-shot record before broadcasting: never blindly retry after uncertain results.
    write_once(attempt,{"account":approval,"height":s["latest_block_height"]})
    cmd=[str(binary),"tx","staking","create-validator",str(home/"config"/"railway-validator.json"),
         "--from",NAME,"--home",str(home),"--keyring-backend","test","--chain-id","yokefellow-dev-1",
         "--node",node,"--gas","600000","--fees","1000000fellow","--broadcast-mode","sync","--yes","--output","json"]
    try:
        result=subprocess.run(cmd,capture_output=True,text=True,timeout=30)
        if result.returncode: print("REGISTRATION_COMMAND_FAILED; inspect on-chain account before retry",flush=True); return
        tx=json.loads(result.stdout)
        write_once(home/"config"/"railway-registration-result.json",tx)
        print("REGISTRATION_BROADCAST "+json.dumps({"txhash":tx.get("txhash"),"code":tx.get("code")}),flush=True)
    except (OSError,ValueError,subprocess.SubprocessError):
        print("REGISTRATION_RESULT_UNCERTAIN; inspect on-chain account before retry",flush=True)
