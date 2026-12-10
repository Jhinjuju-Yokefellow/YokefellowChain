"use strict";
const el=id=>document.getElementById(id);
function atom(value){const x=BigInt(value);return (x/10n**18n).toLocaleString("en-US")+"."+String(x%10n**18n).padStart(18,"0").replace(/0+$/,"").padEnd(1,"0");}
function card(parent,label,value){const d=document.createElement("div");d.className="metric";const l=document.createElement("span");l.textContent=label;const v=document.createElement("strong");v.textContent=value;d.append(l,v);parent.append(d);}
function row(parent,values){const tr=document.createElement("tr");for(const value of values){const td=document.createElement("td");td.textContent=value;tr.append(td);}parent.append(tr);}
async function get(path){const r=await fetch(path,{cache:"no-store",redirect:"error"});if(!r.ok)throw Error("Request unavailable");return r.json();}
async function refresh(){
 for(const id of ["metrics","blocks","validators","platform"])el(id).replaceChildren();
 try{
  const s=await get("/api/status");el("health").textContent=s.status==="healthy"?"Chain operational":s.status==="degraded"?"Chain degraded":"Chain unavailable";
  el("health").dataset.state=s.status;
  el("comparison").textContent=s.independent_comparison==="matched"?"Independent endpoint comparison matched":s.independent_comparison==="not_configured"?"Single-source observation":"";
  el("updated").textContent=s.observed_at?new Date(s.observed_at*1000).toISOString():"";
  if(!s.recent_blocks){el("limits").textContent=s.reason??"No verified sample.";return;}
  const m=el("metrics");
  for(const [k,v] of [["Confirmed height",s.height.toLocaleString()],["Native YES supply",atom(s.yes_supply_atoms)],["Mean sampled block time",s.sample_mean_block_seconds===null?"Unavailable":s.sample_mean_block_seconds+" s"],["Active validators",s.validator_count],["Signed voting power",s.signed_voting_power+" / "+s.voting_power],["Consensus tx/s (sample)",s.sample_consensus_tx_per_second??"Unavailable"],["Latest block age",s.block_age_seconds+" s"]])card(m,k,v);
  for(const b of s.recent_blocks)row(el("blocks"),[b.height,b.time,b.transactions,b.hash]);
  for(const v of s.validators)row(el("validators"),[v.address,v.voting_power,v.signed_commit?"Signed":"Absent / nil"]);
  if(s.platform){for(const [k,v] of Object.entries(s.platform))card(el("platform"),k.replace(/([A-Z])/g," $1"),v?"Ready":"Not reported ready");}else card(el("platform"),"Network API","Not connected");
  el("limits").textContent=s.limitations.join(" · ");
 }catch{el("health").textContent="Explorer unavailable";el("health").dataset.state="unavailable";el("comparison").textContent="";el("updated").textContent="";el("limits").textContent="No current verified sample.";}
}
el("search").addEventListener("submit",async e=>{e.preventDefault();const v=el("query").value.trim();let kind;if(/^[1-9][0-9]{0,15}$/.test(v))kind="block";else if(/^0x[0-9a-f]{64}$/i.test(v))kind="transaction";else if(/^0x[0-9a-f]{40}$/i.test(v))kind="account";else{el("result").textContent="Enter a block height, EVM transaction hash or EVM address.";return;}try{el("result").textContent=JSON.stringify(await get("/api/"+kind+"/"+v),null,2);}catch{el("result").textContent="Lookup unavailable or not confirmed. Check the chain status."; }});
refresh();setInterval(refresh,20000);
