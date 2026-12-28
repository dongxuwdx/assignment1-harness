// [details] run_viewer.html [details] el[details]$[details]api[details]openRun[details]records[details]store[details]
"use strict";

const FILES = {"agent/loop.py":["SYSTEM_PROMPT","SAFETY_PROMPT","MEMORY_PROMPT","Facts saved"], "agent/tools.py":["DESCRIPTIONS","\"email_qa\":","\"search_docs\":","\"run_terminal\":","\"remember\":"], "agent/memory.py":["def prompt_block","def search_facts"], "agent/terminal.py":["def _format","def _shorten"]};
const post = async (path, body) => {
  const res = await fetch("http://127.0.0.1:8765"+path, {method:"POST", headers:{"Content-Type":"application/json","X-Viewer-Token":window.VIEWER_TOKEN}, body:JSON.stringify(body||{})});
  const data = await res.json(); if(!res.ok) throw new Error(data.error||res.status); return data;
};
const button = (text, fn) => { const b=el("button","send",text); b.onclick=async()=>{ b.disabled=true; try{ await fn(); }catch(e){ alert(e.message); } b.disabled=false; }; return b; };

function tab(name){
  for(const id of ["main","edit","runner","compare"]) $(id).hidden = id!==name;
  [...$("tabs").children].forEach(b=>b.classList.toggle("on", b.dataset.tab===name));
  if(name==="edit") drawNotes();
  if(name==="compare") drawCompare();
  if(name==="runner") drawPicker();
}

// ---------- [details] ----------
let file="agent/loop.py", version="", dirty=false;
const code=el("textarea","code"), msg=el("div"), notes=el("div"), link=el("a","dim","[details] VS Code [details]"), jumps=el("div"), pick=el("select"), diffBox=el("pre","log"), advice=el("div");

function fill(data){
  code.value=data.text; version=data.version; dirty=false;
  link.href="vscode://file"+data.path;
  jumps.replaceChildren(...FILES[file].map(mark=>button("[details] "+mark.replace(/["':]|def /g,""), ()=>{
    const at=code.value.indexOf(mark); if(at<0) return;
    code.focus(); code.setSelectionRange(at, at);
    const line=code.value.slice(0,at).split("\n").length;
    code.scrollTop=Math.max(0,(line-3)*parseFloat(getComputedStyle(code).lineHeight));
  })));
}
async function reload(){ fill(await api("/file?name="+encodeURIComponent(file))); msg.textContent=""; diffBox.textContent=(await api("/diff")).diff||"[details]"; }
async function save(){
  fill(await post("/save",{name:file, text:code.value, version}));
  msg.className="ok"; msg.textContent="[details]“[details] live [details]”[details]";
  diffBox.textContent=(await api("/diff")).diff;
}
// ---------- [details] ----------
let allRuns=[];
// [details] 1 [details]
const loadRounds = id => { try{ const v=JSON.parse(store("viewer:concl:"+id)||"[]"); return Array.isArray(v)?v:[v]; }catch(e){ return []; } };
const storeRounds = (id, rounds) => store("viewer:concl:"+id, JSON.stringify(rounds));
const loadConclusion = id => loadRounds(id).at(-1) || null;
const saveConclusion = (id, c) => storeRounds(id, [...loadRounds(id), {...c, at:new Date().toLocaleString("zh-CN",{month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hour12:false})}]);

// [details]
function verifyState(id, rounds, n){
  const c=rounds[n], next=rounds[n+1];
  const tried=allRuns.filter(r=>r.run>c.run && (!next || r.run<=next.run) && id in r.results);
  if(!tried.length) return ["dim", next?"[details]":"[details]"];
  const passed=tried.filter(r=>r.results[id]).length, last=tried[tried.length-1].results[id];
  return last ? ["ok",`[details] ${tried.length} [details] ${passed} [details]`]
              : ["bad",`[details] ${tried.length} [details] ${passed} [details]`];
}

// [details] Codex[details]
const pastRounds = id => loadRounds(id).map((c,n,all)=>`[details] ${n+1} [details] ${c.cause}[details] ${c.change}[details] ${verifyState(id,all,n)[1]}`).join("\n");

function conclusionCard(id){
  const card=el("div","box"), rounds=loadRounds(id);
  card.append(el("b","",id));
  if(!rounds.length){ card.append(el("div","dim","[details]“[details]”[details]")); return card; }
  for(let n=rounds.length-1; n>=0; n--){
    const c=rounds[n], latest=n===rounds.length-1, [cls,text]=verifyState(id,rounds,n);
    const round=el("details"); round.open=latest;
    round.append(el("summary",cls,`[details] ${n+1} [details]${c.at?" · "+c.at:""} · ${text}`), el("div","dim",`Codex [details]${c.verdict}[details]${c.why||""}`));
    for(const [key,label] of [["cause","[details]"],["change","[details]"]]){
      const area=el("textarea"); area.value=c[key]||""; area.style.minHeight="56px";
      area.oninput=()=>{ c[key]=area.value; storeRounds(id,rounds); };
      round.append(el("div","dim",label+(latest?"[details]":"")), area);
    }
    if(c.mine){ const d=el("details"); d.append(el("summary","","[details]"), el("pre","",c.mine)); round.append(d); }
    card.append(round);
  }
  return card;
}

// [details]
async function drawNotes(){
  allRuns=(await api("/matrix")).runs;
  const selected=document.querySelector(".item.on");
  notes.replaceChildren(selected?conclusionCard(selected.dataset.id):el("div","dim","[details]"));
}
// [details]
$("list").addEventListener("click", ()=>{ if(!$("edit").hidden) drawNotes(); if(!$("runner").hidden) drawPicker(); });
// [details]
async function checkWording(){
  const d=(await api("/diff")).diff, selected=document.querySelector(".item.on");
  const c=selected&&loadConclusion(selected.dataset.id);
  if(selected) carryOver(selected.dataset.id);
  const note=selected?store("viewer:note:"+selected.dataset.id):"";
  if(!d && !c && !note){ advice.textContent="[details]"; return; }
  advice.textContent="Codex [details]…";
  const record=`[details]${selected?selected.dataset.id:"[details]"}\n[details]${note||"[details]"}\n[details]\n${c?pastRounds(selected.dataset.id):"[details]"}\n[details]\n${d||"[details]"}`;
  const request='[details] JSON[details][{"mine":"[details]","issue":"[details] [details]","file":"[details]","suggest":"[details]"}]';
  const r=await post("/chat",{persona:selected?.dataset.id||"",kind:"[details]",record, history:[{role:"user",content:request}]});
  const found=r.reply.match(/\[[\s\S]*\]/);
  let rows; try{ rows=JSON.parse(found[0]); }catch(e){ advice.replaceChildren(el("div","msg",r.reply)); return; }
  advice.replaceChildren(...rows.map(x=>{
    const pair=el("div","pair"), left=el("div","box"), right=el("div","box");
    left.append(el("div","dim","[details]"), el("pre","",x.mine), el("div","bad",x.issue));
    right.append(el("div","dim","[details] → "+x.file), el("pre","",x.suggest),
      button("[details]", ()=>navigator.clipboard.writeText("    "+JSON.stringify(x.suggest+" ")+"\n")));
    pair.append(left,right); return pair;
  }));
}
// [details] Codex [details]
async function suggestCode(){
  const selected=document.querySelector(".item.on"); if(!selected){ advice.textContent="[details]"; return; }
  const id=selected.dataset.id, r=records.find(x=>x.persona_id===id); carryOver(id);
  const note=store("viewer:note:"+id), rounds=loadRounds(id);
  advice.textContent="Codex [details]…"; allRuns=(await api("/matrix")).runs;
  const record=recordText(r, `viewer:${r._run||run}:${id}`)+`\n[details]${note||"[details]"}\n[details]\n${rounds.length?pastRounds(id):"[details]"}`;
  const request='[details] agent/loop.py[details]agent/tools.py[details]agent/memory.py[details]agent/terminal.py[details] JSON[details][{"file":"agent/xxx.py","why":"[details]","old":"[details]","new":"[details]"}][details] [][details]';
  const reply=(await post("/chat",{persona:id,kind:"[details]",record,history:[{role:"user",content:request}]})).reply;
  let rows; try{ rows=JSON.parse(reply.match(/\[[\s\S]*\]/)[0]); }catch(e){ advice.replaceChildren(el("div","bad","[details]"), el("pre","",reply)); return; }
  if(!rows.length){ advice.textContent="Codex [details]"; return; }
  advice.replaceChildren(...rows.map(x=>{
    const pair=el("div","pair"), left=el("div","box"), right=el("div","box");
    left.append(el("div","dim","[details] · "+x.file), el("pre","mono",x.old));
    right.append(el("div","dim","[details]"), el("pre","mono",x.new), el("div","",x.why), button("[details]", ()=>applyChange(x)));
    pair.append(left,right); return pair;
  }));
}
async function applyChange(x){
  if(!FILES[x.file]) throw new Error("[details]"+x.file);
  if(x.file!==file){
    if(dirty) throw new Error("[details]");
    file=x.file; pick.value=file; await reload();
  }
  const parts=code.value.split(x.old);
  if(parts.length!==2) throw new Error(parts.length<2?"[details]":"[details]");
  code.value=parts.join(x.new); dirty=true;
  msg.className="dim"; msg.textContent="[details]“[details]”[details]";
  const at=parts[0].length; code.focus(); code.setSelectionRange(at, at+x.new.length);
  code.scrollTop=Math.max(0,(parts[0].split("\n").length-3)*parseFloat(getComputedStyle(code).lineHeight));
  code.scrollIntoView({block:"center"});
}
function buildEdit(){
  Object.keys(FILES).forEach(f=>pick.append(el("option","",f)));
  pick.onchange=()=>{ if(dirty && !confirm("[details]")){ pick.value=file; return; } file=pick.value; reload(); };
  code.spellcheck=false; code.oninput=()=>{ dirty=true; msg.className="dim"; msg.textContent="[details]⌘S [details]"; };
  code.onkeydown=e=>{
    if((e.metaKey||e.ctrlKey)&&e.key==="s"){ e.preventDefault(); save().catch(x=>alert(x.message)); }
    if(e.key==="Tab"){ e.preventDefault(); document.execCommand("insertText",false,"    "); }
  };
  const mine=el("details"); mine.open=true; mine.append(el("summary","","[details]"), notes);
  const changes=el("details"); changes.append(el("summary","","[details]"), diffBox);
  $("edit").append(mine, pick, jumps, code, link, msg,
    button("[details]", save),
    button("[details]", reload),
    button("[details]", async()=>fill(await post("/undo",{name:file}))),
    button("[details] live [details]", async()=>{ msg.className="dim"; msg.textContent="[details]…"; const r=await post("/test"); msg.className=r.ok?"ok":"bad"; msg.replaceChildren(el("pre","",r.output.slice(-1500))); }),
    button("[details] Codex [details]", checkWording),
    button("[details] Codex [details]", suggestCode),
    advice, changes);
}

// ---------- [details] ----------
const picker=el("div","box"), log=el("pre","log"), state=el("div","dim"), past=el("div");
let chosen=new Set(), timer=null;
// [details]onlyFailed [details] true [details]
function drawPicker(onlyFailed){
  const current=document.querySelector(".item.on")?.dataset.id;
  chosen=new Set(onlyFailed===true ? records.filter(r=>!r.success).map(r=>r.persona_id) : (current?[current]:[]));
  const quick=el("div");
  quick.append(button("[details]", ()=>drawPicker()), button("[details]", ()=>drawPicker(true)));
  picker.replaceChildren(el("div","dim","[details]"), quick);
  records.forEach(r=>{
    const label=el("label",r.success?"":"bad"), box=el("input"); box.type="checkbox"; box.checked=chosen.has(r.persona_id);
    box.onchange=()=>box.checked?chosen.add(r.persona_id):chosen.delete(r.persona_id);
    label.style.display="inline-block"; label.style.width="250px"; label.append(box," "+r.persona_id); picker.append(label);
  });
}
async function launch(kind, question){
  if(!confirm(question+"\n[details] Codex [details]")) return;
  if(dirty && !confirm("[details]")) return;
  const current=records.find(r=>r.persona_id===document.querySelector(".item.on")?.dataset.id);
  await post("/run",{kind, personas:[...chosen], run:current?._run||run}); poll();
}
async function poll(){
  clearTimeout(timer);
  const s=await api("/job"); const bottom=log.scrollTop+log.clientHeight>=log.scrollHeight-20;
  log.textContent=s.log||"[details]"; if(bottom) log.scrollTop=log.scrollHeight;
  state.textContent=s.running?`[details] → runs/${s.run}[details]`:(s.run?`[details]runs/${s.run}`:"");
  if(s.running) timer=setTimeout(()=>poll().catch(()=>{}),3000);
  else drawPast().catch(()=>{});
}
// [details]
async function drawPast(){
  let logs; try{ logs=(await api("/logs")).logs; }catch(e){ past.replaceChildren(el("div","bad","[details] viewer_server.py[details]")); return; }
  const open=new Set([...past.querySelectorAll("details[open]")].map(d=>d.dataset.name));
  past.replaceChildren(el("h2","",`[details]${logs.length} [details]`), ...logs.map(l=>{
    const d=el("details","box"); d.dataset.name=l.name; d.open=open.has(l.name);
    d.append(el("summary","",l.name), el("pre","log",l.text)); return d;
  }));
}
function buildRunner(){
  $("runner").append(picker,
    button("[details]", ()=>launch("only",`[details] ${chosen.size} [details]`)),
    button("[details] 3 [details]", ()=>launch("slice","[details] 3 [details]")),
    button("[details] 20 [details]", ()=>launch("all","[details] 20 [details]")),
    button("[details] sol [details]", ()=>launch("rescore","[details]")),
    button("[details]", async()=>{ await post("/stop"); poll(); }),
    button("[details]", async()=>{ await refreshRuns(); await openRun(LATEST); tab("main"); }),
    state, log, past);
}

// ---------- [details] ----------
async function refreshRuns(){
  fillRuns((await api("/runs")).runs); $("runs").value=run;
}
async function drawCompare(){
  const {runs}=await api("/matrix"), recent=runs.slice(-8), table=el("table"), head=el("tr");
  const names=[...new Set(recent.flatMap(r=>Object.keys(r.results)))].sort();
  head.append(el("th","","[details]"), ...recent.map(r=>el("th","",r.run.slice(8)))); table.append(head);
  names.forEach(name=>{
    const row=el("tr"); row.append(el("td","",name));
    recent.forEach(r=>{
      const v=r.results[name], cell=el("td", v===undefined?"dim":"c "+(v?"ok":"bad"), v===undefined?"·":(v?"✓":"✗"));
      if(v!==undefined) cell.onclick=async()=>{ store("viewer:lastRecord",name); await openRun(r.run); tab("main"); };
      row.append(cell);
    });
    table.append(row);
  });
  const total=el("tr"); total.append(el("td","","[details]"), ...recent.map(r=>el("td","",`${Object.values(r.results).filter(Boolean).length}/${Object.keys(r.results).length}`))); table.append(total);
  $("compare").replaceChildren(el("p","dim","[details] 8 [details] ✓ [details] ✗ [details] ·[details]"), table);
}

// [details] Codex [details]
function talkHistory(persona){
  const box=el("details","box"), list=el("div");
  box.append(el("summary","","[details] Codex [details]"), list);
  box.ontoggle=async()=>{
    if(!box.open) return;
    try{
      const {talks}=await api("/talks?persona="+encodeURIComponent(persona));
      list.replaceChildren(...(talks.length?[...talks].reverse().map(t=>{
        const d=el("details"); d.append(el("summary","",`${t.time} · ${t.kind} · ${t.asked.slice(0,40)}`), el("div","dim","[details]"), el("pre","",t.asked), el("div","dim","Codex"), el("pre","",t.reply)); return d;
      }):[el("div","dim","[details]")]));
    }catch(e){ list.textContent="[details] viewer_server.py[details]"; }
  };
  return box;
}
// [details]
async function importOldChats(){
  for(const key of Object.keys(localStorage)){
    const m=key.match(/^viewer:(?:sim[^:]*:([^:]+):chat|chat:([^:]+))$/); if(!m) continue;
    let history=[]; try{ history=JSON.parse(localStorage.getItem(key)); }catch(e){}
    if(history.length) await post("/import",{persona:m[1]||m[2], source:key, history});
  }
}
async function startApp(){
  if(!window.VIEWER_TOKEN) return;
  try{ await api("/job"); }catch(e){ $("main").prepend(el("p","bad","[details] Ctrl+C [details] viewer_server.py[details]")); return; }
  buildEdit(); buildRunner();
  [["main","① [details]"],["edit","② [details]"],["runner","③ [details]"],["compare","④ [details]"]].forEach(([id,label])=>{ const b=el("button","send",label); b.dataset.tab=id; b.onclick=()=>tab(id); $("tabs").append(b); });
  $("tabs").hidden=false; tab("main");
  await reload(); await poll();
  importOldChats().catch(()=>{});  // [details]
  allRuns=(await api("/matrix")).runs;
}
startApp();
window.onbeforeunload=e=>{ if(dirty){ e.preventDefault(); e.returnValue=""; } };
