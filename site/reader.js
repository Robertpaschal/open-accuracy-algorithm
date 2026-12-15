"use strict";
const el = id => document.getElementById(id);
let catalog, tab = "read", saved = [];
try { const value = JSON.parse(localStorage.getItem("saved-v1") || "[]"); if(Array.isArray(value)) saved = value; } catch {}
function link(text, url) {
  const node = document.createElement("a");
  node.href = url;
  node.target = "_blank";
  node.rel = "noreferrer";
  node.textContent = text;
  return node;
}
function draw() {
  el("news").hidden = tab === "compare";
  el("compare").hidden = tab !== "compare";
  const words = el("q").value.toLowerCase().trim().split(/\s+/);
  const all = tab === "saved" ? saved : catalog?.articles || [];
  const rows = all.filter(a => a && typeof a.url === "string" && a.url.startsWith("https://") &&
    words.every(word => (a.title + " " + a.publisher).toLowerCase().includes(word)));
  const list = el("list");
  list.replaceChildren();
  for (const row of rows) {
    const card = document.createElement("article");
    const meta = document.createElement("small");
    meta.textContent = row.publisher + "  ·  " + row.published;
    const h = document.createElement("h3");
    const title = link(row.title,row.url);
    title.className = "title";
    h.append(title);
    const actions = document.createElement("div");
    const save = document.createElement("button");
    const exists = saved.some(a => a.url === row.url);
    save.textContent = exists ? "Remove saved" : "Save";
    save.onclick = () => {
      const next = exists ? saved.filter(a=>a.url!==row.url) : [row,...saved];
      try { localStorage.setItem("saved-v1",JSON.stringify(next)); saved = next; draw(); }
      catch { el("status").textContent = "Saving is unavailable in this browser."; }
    };
    actions.append(link("Read report ↗",row.url),save);
    card.append(meta,h,actions);
    list.append(card);
  }
  if(!rows.length) list.textContent = tab==="saved" && !saved.length ? "Save reports to read them later." :
    "No match in these recent headlines. Try fewer words. Missing coverage tells us nothing about whether the claim is true.";
}
function compare() {
  const row = catalog?.records[el("area").selectedIndex];
  if(!row) return;
  const raw=el("amount").value.trim();
  const count=Number(raw.replaceAll(",",""));
  const valid=/^(0|[1-9][0-9]{0,11}|[1-9][0-9]{0,2}(,[0-9]{3}){1,3})$/.test(raw);
  const delta=count-row.count;
  const result = !raw ? "" : !valid ? "Check digits and comma placement. " : delta===0 ? "Matches the record. " :
    "Differs by " + Math.abs(delta).toLocaleString("en-US") + (delta>0 ? " above" : " below") + " the record. ";
  el("result").textContent = result + row.area + " · " + row.count.toLocaleString("en-US") + " residents";
  el("reference").href=row.url;
}
document.querySelectorAll("nav button").forEach(button=>button.onclick=()=>{
  tab = button.dataset.tab;
  document.querySelectorAll("nav button").forEach(b=>b.setAttribute("aria-pressed",String(b===button)));
  el("q").value="";
  draw();
});
el("q").oninput=draw;
el("amount").oninput=compare;
el("area").onchange=()=>{el("amount").value="";compare();};
async function load() {
  try {
    const response=await fetch("v1/catalog.json",{cache:"no-cache"});
    if(!response.ok) throw Error();
    const data=await response.json();
    if(data.schema!==1 || !data.records.length || !data.articles.length) throw Error();
    catalog=data;
    el("status").textContent="Updated "+new Date(data.generated).toLocaleString()+" · "+data.articles.length+" reports";
    el("status").className="muted";
    el("area").replaceChildren(...data.records.map(row=>new Option(row.area,row.record_id)));
    draw();compare();
  } catch {
    el("status").textContent="Could not load the catalog. ";
    const retry=document.createElement("button");
    retry.textContent="Retry";retry.onclick=load;el("status").append(retry);
  }
}
load();