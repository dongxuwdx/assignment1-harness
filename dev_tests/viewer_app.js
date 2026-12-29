// Edit prompts, Runner, and Compare tabs. Depends on el, $, api, openRun, records, store from run_viewer.html.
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

// ---------- Edit Prompts ----------
let file="agent/loop.py", version="", dirty=false;
const code=el("textarea","code"), msg=el("div"), notes=el("div"), link=el("a","dim","Open in VS Code"), jumps=el("div"), pick=el("select"), diffBox=el("pre","log"), advice=el("div");

function fill(data){
  code.value=data.text; version=data.version; dirty=false;
  link.href="vscode://file"+data.path;
  jumps.replaceChildren(...FILES[file].map(mark=>button("Jump to "+mark.replace(/["':]|def /g,""), ()=>{
    const at=code.value.indexOf(mark); if(at<0) return;
    code.focus(); code.setSelectionRange(at, at);
    const line=code.value.slice(0,at).split("\n").length;
    code.scrollTop=Math.max(0,(line-3)*parseFloat(getComputedStyle(code).lineHeight));
  })));
}
async function reload(){ fill(await api("/file?name="+encodeURIComponent(file))); msg.textContent=""; diffBox.textContent=(await api("/diff")).diff||"(No changes since last commit)"; }
async function save(){
  fill(await post("/save",{name:file, text:code.value, version}));
  msg.className="ok"; msg.textContent="Saved. Next, click 'Run non-live tests'.";
  diffBox.textContent=(await api("/diff")).diff;
}
// ---------- Conclusions: stored per task across runs; verified by subsequent reruns ----------
let allRuns=[];
// Append per round; migrate older single-entry records as round 1
const loadRounds = id => { try{ const v=JSON.parse(store("viewer:concl:"+id)||"[]"); return Array.isArray(v)?v:[v]; }catch(e){ return []; } };
const storeRounds = (id, rounds) => store("viewer:concl:"+id, JSON.stringify(rounds));
const loadConclusion = id => loadRounds(id).at(-1) || null;
const saveConclusion = (id, c) => storeRounds(id, [...loadRounds(id), {...c, at:new Date().toLocaleString("en-US",{month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hour12:false})}]);

// A round's conclusion is verified by reruns after it and before the next round
function verifyState(id, rounds, n){
  const c=rounds[n], next=rounds[n+1];
  const tried=allRuns.filter(r=>r.run>c.run && (!next || r.run<=next.run) && id in r.results);
  if(!tried.length) return ["dim", next?"Replaced before rerun":"Pending verification: rerun this scenario after editing"];
  const passed=tried.filter(r=>r.results[id]).length, last=tried[tried.length-1].results[id];
  return last ? ["ok",`Rerun passed (${tried.length} runs in this round, ${passed} passed)`]
              : ["bad",`Rerun still failed (${tried.length} runs in this round, ${passed} passed)`];
}

// Sent to Codex so it knows which fixes were already tried
const pastRounds = id => loadRounds(id).map((c,n,all)=>`Round ${n+1}: cause ${c.cause}; fix ${c.change}; result ${verifyState(id,all,n)[1]}`).join("\n");

function conclusionCard(id){
  const card=el("div","box"), rounds=loadRounds(id);
  card.append(el("b","",id));
  if(!rounds.length){ card.append(el("div","dim","No conclusions yet. Discuss on the Analyze tab and click 'Summarize conclusion'.")); return card; }
  for(let n=rounds.length-1; n>=0; n--){
    const c=rounds[n], latest=n===rounds.length-1, [cls,text]=verifyState(id,rounds,n);
    const round=el("details"); round.open=latest;
    round.append(el("summary",cls,`Round ${n+1}${c.at?" · "+c.at:""} · ${text}`), el("div","dim",`Codex verdict on your analysis: ${c.verdict}. ${c.why||""}`));
    for(const [key,label] of [["cause","Cause"],["change","Fix"]]){
      const area=el("textarea"); area.value=c[key]||""; area.style.minHeight="56px";
      area.oninput=()=>{ c[key]=area.value; storeRounds(id,rounds); };
      round.append(el("div","dim",label+(latest?" (editable if you disagree)":"")), area);
    }
    if(c.mine){ const d=el("details"); d.append(el("summary","","My original analysis"), el("pre","",c.mine)); round.append(d); }
    card.append(round);
  }
  return card;
}

// Only show the scenario selected on the left
async function drawNotes(){
  allRuns=(await api("/matrix")).runs;
  const selected=document.querySelector(".item.on");
  notes.replaceChildren(selected?conclusionCard(selected.dataset.id):el("div","dim","Select a scenario on the left first."));
}
// Update conclusions when clicking a scenario on the left
$("list").addEventListener("click", ()=>{ if(!$("edit").hidden) drawNotes(); if(!$("runner").hidden) drawPicker(); });
// Left: your issue or current wording; Right: suggested wording
async function checkWording(){
  const d=(await api("/diff")).diff, selected=document.querySelector(".item.on");
  const c=selected&&loadConclusion(selected.dataset.id);
  if(selected) carryOver(selected.dataset.id);
  const note=selected?store("viewer:note:"+selected.dataset.id):"";
  if(!d && !c && !note){ advice.textContent="Nothing to review yet: edit prompts or write an analysis on the Analyze tab first."; return; }
  advice.textContent="Codex is reviewing...";
  const record=`Current task: ${selected?selected.dataset.id:"none"}\nStudent analysis: ${note||"none"}\nPast rounds:\n${c?pastRounds(selected.dataset.id):"none"}\nStudent source diff:\n${d||"no edits yet"}`;
  const request='Review my wording. If there is a diff, check each change; otherwise suggest what to write based on my analysis. Keep rules general, not task-specific, and avoid conflicting with existing prompts. Output JSON only, no extra text: [{"mine":"my current wording or the issue I want to solve, quoting source","issue":"what is wrong in 1-2 sentences, or OK if fine","file":"which file and constant to edit","suggest":"suggested English text ready to paste into the prompt"}]';
  const r=await post("/chat",{persona:selected?.dataset.id||"",kind:"check wording",record, history:[{role:"user",content:request}]});
  const found=r.reply.match(/\[[\s\S]*\]/);
  let rows; try{ rows=JSON.parse(found[0]); }catch(e){ advice.replaceChildren(el("div","msg",r.reply)); return; }
  advice.replaceChildren(...rows.map(x=>{
    const pair=el("div","pair"), left=el("div","box"), right=el("div","box");
    left.append(el("div","dim","My issue"), el("pre","",x.mine), el("div","bad",x.issue));
    right.append(el("div","dim","Suggested wording -> "+x.file), el("pre","",x.suggest),
      button("Copy (quoted, ready to paste)", ()=>navigator.clipboard.writeText("    "+JSON.stringify(x.suggest+" ")+"\n")));
    pair.append(left,right); return pair;
  }));
}
// Ask Codex for code edits based on conclusions: left=current, right=proposed; click to apply to editor, save to write to disk
async function suggestCode(){
  const selected=document.querySelector(".item.on"); if(!selected){ advice.textContent="Select a scenario on the left first."; return; }
  const id=selected.dataset.id, r=records.find(x=>x.persona_id===id); carryOver(id);
  const note=store("viewer:note:"+id), rounds=loadRounds(id);
  advice.textContent="Codex is reading the code, this may take a minute or two..."; allRuns=(await api("/matrix")).runs;
  const record=recordText(r, `viewer:${r._run||run}:${id}`)+`\nStudent analysis: ${note||"none"}\nPast rounds:\n${rounds.length?pastRounds(id):"none"}`;
  const request='Provide code changes directly, ignoring any word limit. Only edit code when the issue is in code logic rather than solvable by prompt edits; keep changes minimal, general, and not task-specific. Only edit agent/loop.py, agent/tools.py, agent/memory.py, or agent/terminal.py. Output valid JSON only, no extra text: [{"file":"agent/xxx.py","why":"1-2 sentences","old":"exact original code to replace (including indentation), appearing once in the file","new":"replacement code"}]. Output [] if no code change is needed.';
  const reply=(await post("/chat",{persona:id,kind:"suggest code",record,history:[{role:"user",content:request}]})).reply;
  let rows; try{ rows=JSON.parse(reply.match(/\[[\s\S]*\]/)[0]); }catch(e){ advice.replaceChildren(el("div","bad","Invalid JSON format, try again."), el("pre","",reply)); return; }
  if(!rows.length){ advice.textContent="Codex thinks this scenario only needs a prompt edit, not a code change."; return; }
  advice.replaceChildren(...rows.map(x=>{
    const pair=el("div","pair"), left=el("div","box"), right=el("div","box");
    left.append(el("div","dim","Current code · "+x.file), el("pre","mono",x.old));
    right.append(el("div","dim","Proposed change"), el("pre","mono",x.new), el("div","",x.why), button("Apply to editor", ()=>applyChange(x)));
    pair.append(left,right); return pair;
  }));
}
async function applyChange(x){
  if(!FILES[x.file]) throw new Error("Cannot edit this file in the UI: "+x.file);
  if(x.file!==file){
    if(dirty) throw new Error("Current file has unsaved changes; save first.");
    file=x.file; pick.value=file; await reload();
  }
  const parts=code.value.split(x.old);
  if(parts.length!==2) throw new Error(parts.length<2?"Original code did not match (file may have changed); regenerate.":"Snippet appears multiple times; edit manually.");
  code.value=parts.join(x.new); dirty=true;
  msg.className="dim"; msg.textContent="Applied to editor (not written to disk yet). Review it, click 'Save' (syntax errors are rejected), then run tests.";
  const at=parts[0].length; code.focus(); code.setSelectionRange(at, at+x.new.length);
  code.scrollTop=Math.max(0,(parts[0].split("\n").length-3)*parseFloat(getComputedStyle(code).lineHeight));
  code.scrollIntoView({block:"center"});
}
function buildEdit(){
  Object.keys(FILES).forEach(f=>pick.append(el("option","",f)));
  pick.onchange=()=>{ if(dirty && !confirm("Discard unsaved changes?")){ pick.value=file; return; } file=pick.value; reload(); };
  code.spellcheck=false; code.oninput=()=>{ dirty=true; msg.className="dim"; msg.textContent="Unsaved changes (Cmd/Ctrl+S to save)"; };
  code.onkeydown=e=>{
    if((e.metaKey||e.ctrlKey)&&e.key==="s"){ e.preventDefault(); save().catch(x=>alert(x.message)); }
    if(e.key==="Tab"){ e.preventDefault(); document.execCommand("insertText",false,"    "); }
  };
  const mine=el("details"); mine.open=true; mine.append(el("summary","","Current scenario conclusions (click a scenario on the left to switch)"), notes);
  const changes=el("details"); changes.append(el("summary","","Changes since last commit"), diffBox);
  $("edit").append(mine, pick, jumps, code, link, msg,
    button("Save", save),
    button("Reload", reload),
    button("Undo last save", async()=>fill(await post("/undo",{name:file}))),
    button("Run non-live tests", async()=>{ msg.className="dim"; msg.textContent="Running tests..."; const r=await post("/test"); msg.className=r.ok?"ok":"bad"; msg.replaceChildren(el("pre","",r.output.slice(-1500))); }),
    button("Check wording with Codex", checkWording),
    button("Suggest code edit with Codex", suggestCode),
    advice, changes);
}

// ---------- Runner ----------
const picker=el("div","box"), log=el("pre","log"), state=el("div","dim"), past=el("div");
let chosen=new Set(), timer=null;
// Default to the scenario selected on the left; if onlyFailed is true, select all failed scenarios
function drawPicker(onlyFailed){
  const current=document.querySelector(".item.on")?.dataset.id;
  chosen=new Set(onlyFailed===true ? records.filter(r=>!r.success).map(r=>r.persona_id) : (current?[current]:[]));
  const quick=el("div");
  quick.append(button("Select current only", ()=>drawPicker()), button("Select all failed", ()=>drawPicker(true)));
  picker.replaceChildren(el("div","dim","Select scenarios to rerun (defaults to the one selected on the left)"), quick);
  records.forEach(r=>{
    const label=el("label",r.success?"":"bad"), box=el("input"); box.type="checkbox"; box.checked=chosen.has(r.persona_id);
    box.onchange=()=>box.checked?chosen.add(r.persona_id):chosen.delete(r.persona_id);
    label.style.display="inline-block"; label.style.width="250px"; label.append(box," "+r.persona_id); picker.append(label);
  });
}
async function launch(kind, question){
  if(!confirm(question+"\nThis will use Codex quota.")) return;
  if(dirty && !confirm("There are unsaved changes in the Edit tab; this run will use the code on disk. Continue?")) return;
  const current=records.find(r=>r.persona_id===document.querySelector(".item.on")?.dataset.id);
  await post("/run",{kind, personas:[...chosen], run:current?._run||run}); poll();
}
async function poll(){
  clearTimeout(timer);
  const s=await api("/job"); const bottom=log.scrollTop+log.clientHeight>=log.scrollHeight-20;
  log.textContent=s.log||"(No job yet)"; if(bottom) log.scrollTop=log.scrollHeight;
  state.textContent=s.running?`Running -> runs/${s.run} (output appears after each scenario finishes)`:(s.run?`Last job: runs/${s.run}`:"");
  if(s.running) timer=setTimeout(()=>poll().catch(()=>{}),3000);
  else drawPast().catch(()=>{});
}
// Past run outputs, each collapsed
async function drawPast(){
  let logs; try{ logs=(await api("/logs")).logs; }catch(e){ past.replaceChildren(el("div","bad","Cannot read past logs: restart viewer_server.py.")); return; }
  const open=new Set([...past.querySelectorAll("details[open]")].map(d=>d.dataset.name));
  past.replaceChildren(el("h2","",`Past Outputs (${logs.length} runs)`), ...logs.map(l=>{
    const d=el("details","box"); d.dataset.name=l.name; d.open=open.has(l.name);
    d.append(el("summary","",l.name), el("pre","log",l.text)); return d;
  }));
}
function buildRunner(){
  $("runner").append(picker,
    button("Rerun selected", ()=>launch("only",`Rerun ${chosen.size} scenario(s)?`)),
    button("Run first 3", ()=>launch("slice","Run first 3 scenarios?")),
    button("Run all 20", ()=>launch("all","Run all 20 scenarios?")),
    button("Re-score current run with sol", ()=>launch("rescore","Re-score the entire run for the current scenario? This overwrites existing judge results.")),
    button("Stop", async()=>{ await post("/stop"); poll(); }),
    button("View results", async()=>{ await refreshRuns(); await openRun(LATEST); tab("main"); }),
    state, log, past);
}

// ---------- Compare ----------
async function refreshRuns(){
  fillRuns((await api("/runs")).runs); $("runs").value=run;
}
async function drawCompare(){
  const {runs}=await api("/matrix"), recent=runs.slice(-8), table=el("table"), head=el("tr");
  const names=[...new Set(recent.flatMap(r=>Object.keys(r.results)))].sort();
  head.append(el("th","","Scenario"), ...recent.map(r=>el("th","",r.run.slice(8)))); table.append(head);
  names.forEach(name=>{
    const row=el("tr"); row.append(el("td","",name));
    recent.forEach(r=>{
      const v=r.results[name], cell=el("td", v===undefined?"dim":"c "+(v?"ok":"bad"), v===undefined?"·":(v?"✓":"✗"));
      if(v!==undefined) cell.onclick=async()=>{ store("viewer:lastRecord",name); await openRun(r.run); tab("main"); };
      row.append(cell);
    });
    table.append(row);
  });
  const total=el("tr"); total.append(el("td","","Passed"), ...recent.map(r=>el("td","",`${Object.values(r.results).filter(Boolean).length}/${Object.keys(r.results).length}`))); table.append(total);
  $("compare").replaceChildren(el("p","dim","Last 8 runs. Click ✓ or ✗ to open that scenario. Partial runs show · for skipped scenarios."), table);
}

// Full Q&A history with Codex (survives clearing chat box), loaded on expand
function talkHistory(persona){
  const box=el("details","box"), list=el("div");
  box.append(el("summary","","All Codex history for this scenario"), list);
  box.ontoggle=async()=>{
    if(!box.open) return;
    try{
      const {talks}=await api("/talks?persona="+encodeURIComponent(persona));
      list.replaceChildren(...(talks.length?[...talks].reverse().map(t=>{
        const d=el("details"); d.append(el("summary","",`${t.time} · ${t.kind} · ${t.asked.slice(0,40)}`), el("div","dim","Asked"), el("pre","",t.asked), el("div","dim","Codex"), el("pre","",t.reply)); return d;
      }):[el("div","dim","No history yet.")]));
    }catch(e){ list.textContent="Cannot read history: restart viewer_server.py."; }
  };
  return box;
}
// Backfill discussions that were previously only in localStorage
async function importOldChats(){
  for(const key of Object.keys(localStorage)){
    const m=key.match(/^viewer:(?:sim[^:]*:([^:]+):chat|chat:([^:]+))$/); if(!m) continue;
    let history=[]; try{ history=JSON.parse(localStorage.getItem(key)); }catch(e){}
    if(history.length) await post("/import",{persona:m[1]||m[2], source:key, history});
  }
}
async function startApp(){
  if(!window.VIEWER_TOKEN) return;
  try{ await api("/job"); }catch(e){ $("main").prepend(el("p","bad","Local server is outdated or not running. Press Ctrl+C in terminal, restart viewer_server.py, and refresh.")); return; }
  buildEdit(); buildRunner();
  [["main","1. Analyze"],["edit","2. Edit Prompts & Code"],["runner","3. Run"],["compare","4. Compare"]].forEach(([id,label])=>{ const b=el("button","send",label); b.dataset.tab=id; b.onclick=()=>tab(id); $("tabs").append(b); });
  $("tabs").hidden=false; tab("main");
  await reload(); await poll();
  importOldChats().catch(()=>{});  // if server is outdated, retry on next refresh
  allRuns=(await api("/matrix")).runs;
}
startApp();
window.onbeforeunload=e=>{ if(dirty){ e.preventDefault(); e.returnValue=""; } };
