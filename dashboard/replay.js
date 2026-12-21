"use strict";

// This controller uses actual recorded snapshots; it never invents intermediate events.
const replayState = {generation:-1,runs:[],start:0,end:0,playing:false,timer:null,
  seq:0,evidenceSeq:0,summary:null,kind:"all",flow:null,next:null,loaded:0,hits:[],busy:false};
const kindLabels = {all:"All requests",first_observed:"First observed",status_changed:"Status changed",
  other_changed:"Other fields changed",unchanged:"Unchanged endpoints"};
const statusName = s => s == null || s === "" ? "Missing status" : String(s);
const pathStart = p => p.first_observed ? "First observed" : statusName(p.from_status);
const pathLabel = p => pathStart(p) + " → " + statusName(p.to_status);
const replayActive = (g,seq) => !stale(g) && seq===replayState.seq;

function setPlayButtons() {
  const r=replayState, usable=r.runs.length>0;
  $("replay-prev").disabled=!usable||r.end<=r.start;
  $("replay-next").disabled=!usable||r.end>=r.runs.length-1;
  $("replay-play").disabled=!usable||r.start>=r.runs.length-1;
  $("replay-slider").disabled=!usable||r.start>=r.runs.length-1;
  $("replay-baseline").disabled=!usable;
  $("replay-play-icon").textContent=r.playing?"Ⅱ":"▶";
  $("replay-play-text").textContent=r.playing?"Pause":"Play";
  $("replay-play").setAttribute("aria-label",r.playing?"Pause capture replay":"Play capture replay");
}
function pauseReplay() {
  clearTimeout(replayState.timer);replayState.timer=null;replayState.playing=false;setPlayButtons();
}
function resetReplay() {
  pauseReplay();
  Object.assign(replayState,{generation:-1,runs:[],start:0,end:0,summary:null,kind:"all",
    flow:null,next:null,loaded:0,hits:[],busy:false});
  ++replayState.seq;++replayState.evidenceSeq;
  $("replay-data").hidden=true;$("replay-evidence").hidden=true;
  $("replay-frame-label").textContent="—";$("replay-target-time").textContent="—";
  $("replay-progress").textContent="";clear("replay-baseline");clear("replay-ticks");setPlayButtons();
}
function option(value, label) {
  const o=node("option",label);o.value=String(value);return o;
}
function renderScrubber() {
  const r=replayState;if(!r.runs.length){setPlayButtons();return;}
  $("replay-baseline").value=String(r.start);
  const slider=$("replay-slider");
  slider.min=String(r.start);slider.max=String(r.runs.length-1);slider.value=String(r.end);
  const pct=r.start===r.runs.length-1?0:(r.end-r.start)/(r.runs.length-1-r.start)*100;
  slider.style.background="linear-gradient(90deg,#719bff "+pct+"%,#384968 "+pct+"%)";
  $("replay-frame-label").textContent="Capture "+(r.end+1)+" / "+r.runs.length;
  $("replay-target-time").textContent=utc(r.runs[r.end].observed_at)+" UTC";
  slider.setAttribute("aria-valuetext","Capture "+r.runs[r.end].run_id+" · "+utc(r.runs[r.end].observed_at)+" UTC");
  const ticks=clear("replay-ticks"),last=r.runs.length-1;
  const indices=[...new Set([...Array.from({length:Math.min(7,last+1)},(_,i)=>Math.round(i*last/Math.max(1,Math.min(6,last)))),r.start,r.end])].sort((a,b)=>a-b);
  for(const i of indices){
    const b=node("button","#"+r.runs[i].run_id,"tick"+(i===r.end?" active":"")+(i===r.start?" baseline":""));
    b.type="button";b.disabled=i<r.start;b.title=utc(r.runs[i].observed_at)+" UTC";
    b.setAttribute("aria-label","View capture "+r.runs[i].run_id);
    b.addEventListener("click",()=>{pauseReplay();selectTarget(i);});
    ticks.append(b);
  }
  setPlayButtons();
}
function prepareReplay() {
  const r=replayState;
  if(r.generation===state.generation){if(r.summary)drawFlow();return;}
  r.generation=state.generation;r.runs=state.runs.slice(0,100).reverse();r.start=0;r.end=Math.max(0,r.runs.length-1);
  if(!r.runs.length){
    $("replay-intro").textContent="Collect this city's public service requests to begin recording its history.";
    $("replay-progress").textContent="No captured snapshots available. Refresh after collecting data.";
    setPlayButtons();return;
  }
  $("replay-intro").textContent=r.runs.length===1?"One capture recorded. Collect again to compare observations.":
    "Explore "+CITIES[state.city].label+"'s recorded changes through actual captured snapshots."+(state.runs.length>100?" Showing the latest 100 captures.":"");
  const select=clear("replay-baseline");
  r.runs.forEach((run,i)=>select.append(option(i,"#"+run.run_id+" · "+utc(run.observed_at)+" UTC")));
  renderScrubber();loadReplay();
}
function selectTarget(i) {
  const r=replayState;if(!r.runs.length)return;
  r.end=Math.max(r.start,Math.min(r.runs.length-1,i));renderScrubber();loadReplay();
}
function scheduleReplay() {
  const r=replayState;clearTimeout(r.timer);
  if(!r.playing||state.view!=="changes")return;
  if(r.end>=r.runs.length-1){pauseReplay();return;}
  r.timer=setTimeout(()=>{if(r.playing&&state.view==="changes")selectTarget(r.end+1);},Number($("replay-speed").value)||1800);
}
async function loadReplay() {
  const r=replayState;if(!r.runs.length)return;
  const g=state.generation,seq=++r.seq;++r.evidenceSeq;
  const start=r.runs[r.start].run_id,end=r.runs[r.end].run_id;
  r.summary=null;r.kind="all";r.flow=null;r.next=null;r.loaded=0;r.busy=true;r.hits=[];
  $("replay-progress").textContent="Loading observed snapshot #"+end+"…";
  $("replay-data").hidden=true;$("replay-evidence").hidden=true;
  try{
    const s=await get(endpoint("/replay"),{from_run:start,to_run:end});
    if(!replayActive(g,seq))return;
    r.summary=s;r.busy=false;
    $("replay-data").hidden=false;$("replay-evidence").hidden=false;
    $("replay-start-total").textContent=number(s.before_observed);
    $("replay-end-total").textContent=number(s.after_observed);
    $("replay-start-id").textContent="#"+s.from_run;
    $("replay-end-id").textContent="#"+s.to_run;
    for(const kind of Object.keys(s.counts)) $("count-"+kind).textContent=number(s.counts[kind]);
    $("replay-progress").textContent=start===end?"Same snapshot selected. Move the timeline forward to compare.":"Comparing #"+start+" → #"+end+" · "+number(s.observed_update_events)+" recorded update events";
    $("replay-events").textContent=number(s.observed_update_events)+" update events were recorded between these captures. Endpoint counts can differ because a request may change and later return to its starting state. Requests absent from a later capture are not treated as deletions.";
    renderPaths();updateReplayFilters();drawFlow();
    await loadEvidence();
    if(replayActive(g,seq))scheduleReplay();
  }catch(e){
    if(!replayActive(g,seq))return;
    r.busy=false;pauseReplay();
    $("replay-progress").textContent="Comparison unavailable: "+e.message+". Move the slider or refresh to retry.";
  }
}
function renderPaths(){
  const r=replayState,flows=r.summary.flows,select=clear("replay-flow-select"),list=clear("replay-paths");
  select.append(option("","All paths"));
  for(const p of flows)select.append(option(p.id,pathLabel(p)+" · "+number(p.count)));
  for(const p of flows.slice(0,6)){
    const b=node("button",null,"path-button");b.type="button";b.dataset.flow=p.id;
    b.append(node("span",pathLabel(p)),node("b",number(p.count)));
    b.addEventListener("click",()=>chooseFlow(r.flow===p.id?null:p.id));list.append(b);
  }
}
function chooseFlow(id){
  const r=replayState;if(!r.summary)return;
  pauseReplay();r.flow=id||null;updateReplayFilters();drawFlow();loadEvidence();
}
function updateReplayFilters(){
  const r=replayState;
  document.querySelectorAll("[data-replay-kind]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.replayKind===r.kind)));
  $("replay-flow-select").value=r.flow||"";
  for(const b of $("replay-paths").children)b.setAttribute("aria-pressed",String(b.dataset.flow===r.flow));
  const path=r.summary?.flows.find(p=>p.id===r.flow);
  $("replay-active-filter").hidden=r.kind==="all"&&!path;
  $("replay-active-filter").textContent=[r.kind!=="all"?kindLabels[r.kind]:null,path?pathLabel(path):null].filter(Boolean).join(" · ");
  $("replay-reset-filters").disabled=r.kind==="all"&&!path;
}

// Width-proportional ribbons; accessible equivalent in the path selector below.
function drawFlow(){
  const r=replayState,s=r.summary,canvas=$("flow-canvas"),w=$("flow-wrap").clientWidth;
  if(!s||!w)return;
  const shown=s.flows.slice(0,18);
  if(r.flow&&!shown.some(p=>p.id===r.flow)){
    const p=s.flows.find(p=>p.id===r.flow);if(p)shown[shown.length-1]=p;
  }
  const total=shown.reduce((sum,p)=>sum+p.count,0);
  $("flow-scope").textContent=shown.length===s.flows.length?number(total)+" requests · "+shown.length+" paths":
    "Showing "+shown.length+" of "+s.flows.length+" paths · "+number(total)+" requests";
  const left=new Map(),right=new Map();
  const leftKey=p=>JSON.stringify([p.first_observed,p.from_status]),rightKey=p=>JSON.stringify([p.to_status]);
  function group(map,key,label,p){
    if(!map.has(key))map.set(key,{label,count:0,y:0,cursor:0});
    map.get(key).count+=p.count;
  }
  for(const p of shown){group(left,leftKey(p),pathStart(p),p);group(right,rightKey(p),statusName(p.to_status),p);}
  const groups=Math.max(left.size,right.size),h=Math.max(225,groups*26+55),dpr=Math.min(window.devicePixelRatio||1,3);
  canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);canvas.style.height=h+"px";
  const ctx=canvas.getContext("2d");r.hits=[];
  if(!ctx)return;
  ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,w,h);
  if(!total){ctx.font="12px system-ui";ctx.fillStyle="#a7badb";ctx.textAlign="center";ctx.fillText("No observed requests in this snapshot.",w/2,h/2);return;}
  const labelWidth=Math.min(170,Math.max(60,w*.25)),x1=labelWidth+9,x2=w-labelWidth-9;
  const gap=14,pad=13,scale=(h-pad*2-Math.max(0,groups-1)*gap)/total;
  function position(map) {
    const arr=[...map.values()].sort((a,b)=>b.count-a.count||a.label.localeCompare(b.label));
    const used=total*scale+Math.max(0,arr.length-1)*gap;
    let y=(h-used)/2;
    for(const a of arr){a.y=y;a.cursor=y;y+=a.count*scale+gap;}
    return arr;
  }
  const l=position(left),rr=position(right);
  const paths=shown.slice().sort((a,b)=>left.get(leftKey(a)).y-left.get(leftKey(b)).y||right.get(rightKey(a)).y-right.get(rightKey(b)).y);
  const curves=[];
  for(const p of paths){
    const a=left.get(leftKey(p)),b=right.get(rightKey(p)),th=p.count*scale;
    const y1=a.cursor,y2=b.cursor;a.cursor+=th;b.cursor+=th;
    const color=p.first_observed?"#41d2b4":p.from_status!==p.to_status?"#f79d67":"#7096e7";
    curves.push({p,y1,y2,th,color});
  }
  for(const c of curves){
    const {p,y1,y2,th,color}=c,dx=x2-x1;
    ctx.globalAlpha=r.flow?(p.id===r.flow?0.96:0.15):0.63;
    ctx.fillStyle=color;ctx.beginPath();ctx.moveTo(x1,y1);
    ctx.bezierCurveTo(x1+dx/3,y1,x2-dx/3,y2,x2,y2);
    ctx.lineTo(x2,y2+th);
    ctx.bezierCurveTo(x2-dx/3,y2+th,x1+dx/3,y1+th,x1,y1+th);
    ctx.closePath();ctx.fill();
    r.hits.push({id:p.id,x1,x2,y1,y2,th});
  }
  ctx.globalAlpha=1;ctx.font="11px system-ui";ctx.textBaseline="middle";
  function label(s,max){let t=s;while(t.length>1&&ctx.measureText(t+(t===s?"":"…")).width>max)t=t.slice(0,-1);return t===s?t:t+"…";}
  for(const [arr,x,align] of [[l,x1,"right"],[rr,x2,"left"]]){
    for(const a of arr){
      ctx.fillStyle="#9db4de";ctx.fillRect(x+(align==="right"?-5:0),a.y,5,Math.max(1,a.count*scale));
      ctx.fillStyle="#d7e3fa";ctx.textAlign=align;
      ctx.fillText(label(a.label,labelWidth-9),x+(align==="right"?-9:9),a.y+a.count*scale/2);
    }
  }
}
function ribbonAt(ev){
  const cv=$("flow-canvas"),box=cv.getBoundingClientRect(),x=ev.clientX-box.left,y=ev.clientY-box.top;
  for(const h of replayState.hits.slice().reverse()){
    if(x<h.x1||x>h.x2)continue;
    const t=(x-h.x1)/(h.x2-h.x1),curve=t*t*(3-2*t),top=h.y1+(h.y2-h.y1)*curve;
    if(y>=top&&y<=top+h.th)return h.id;
  }
  return null;
}
function recordCard(item,run){
  const card=node("article",null,"record-card"),top=node("div",null,"record-card-top");
  top.append(node("h3",item.request_id),node("span",kindLabels[item.kind],"record-kind "+item.kind));
  card.append(top,node("p",[val(item.after.service_request_type),val(item.after.department)].join(" · "),"record-type"));
  const pair=node("div",null,"record-status-pair"),a=node("div",null,"record-side"),b=node("div",null,"record-side");
  a.append(node("small","BEFORE"),node("span",item.before?statusName(item.before.status):"Not yet observed"));
  b.append(node("small","AFTER"),node("span",statusName(item.after.status)));
  pair.append(a,node("span","→","record-arrow"),b);card.append(pair);
  const changes=Object.keys(item.fields_changed).length;
  if(changes){
    const d=node("details");d.append(node("summary","Inspect "+changes+" changed field"+(changes===1?"":"s")));diffRows(d,item.fields_changed);card.append(d);
  }else card.append(node("p",item.before?"No endpoint field differences.":"First observed within this interval.","record-type"));
  const h=node("button","Open complete history →","history-link");h.type="button";
  h.addEventListener("click",()=>{pauseReplay();openHistory(item.request_id,run);});card.append(h);
  return card;
}
async function loadEvidence(append=false){
  const r=replayState,s=r.summary;if(!s)return;
  if(append&&!r.next)return;
  const g=state.generation,seq=++r.evidenceSeq,summarySeq=r.seq,after=append?r.next:null;
  $("replay-more").disabled=true;
  if(!append){
    r.loaded=0;r.next=null;clear("replay-records");$("replay-more").hidden=true;
    $("replay-evidence-summary").textContent="Loading matching source records…";$("replay-page-info").textContent="";
  }
  try{
    const data=await get(endpoint("/replay/requests"),{from_run:s.from_run,to_run:s.to_run,
      kind:r.kind,flow:r.flow,after,limit:12});
    if(!replayActive(g,summarySeq)||seq!==r.evidenceSeq)return;
    r.next=data.next_cursor;r.loaded+=data.items.length;
    $("replay-evidence-summary").textContent=number(data.matched)+" matching observed request"+(data.matched===1?"":"s")+" · Capture #"+s.from_run+" → #"+s.to_run;
    const grid=$("replay-records");
    for(const item of data.items)grid.append(recordCard(item,s.to_run));
    if(!data.matched)grid.append(node("div","No requests match this selection. Try another interval or clear the filters.","empty no-records"));
    $("replay-page-info").textContent="Showing "+number(r.loaded)+" of "+number(data.matched);
    $("replay-more").hidden=!r.next;
  }catch(e){
    if(replayActive(g,summarySeq)&&seq===r.evidenceSeq)$("replay-evidence-summary").textContent="Could not load records: "+e.message;
  }finally{
    if(replayActive(g,summarySeq)&&seq===r.evidenceSeq)$("replay-more").disabled=false;
  }
}
function bindReplayControls(){
  const r=replayState;
  $("replay-baseline").addEventListener("change",()=>{pauseReplay();r.start=Number($("replay-baseline").value);selectTarget(Math.max(r.start,r.end));});
  $("replay-slider").addEventListener("input",()=>{pauseReplay();r.end=Number($("replay-slider").value);renderScrubber();$("replay-progress").textContent="Release to load capture #"+r.runs[r.end].run_id;});
  $("replay-slider").addEventListener("change",()=>{pauseReplay();selectTarget(Number($("replay-slider").value));});
  $("replay-prev").addEventListener("click",()=>{pauseReplay();selectTarget(r.end-1);});
  $("replay-next").addEventListener("click",()=>{pauseReplay();selectTarget(r.end+1);});
  $("replay-play").addEventListener("click",()=>{
    if(r.playing){pauseReplay();return;}
    if(r.runs.length<=1||r.start>=r.runs.length-1)return;
    r.playing=true;setPlayButtons();
    if(r.end>=r.runs.length-1)selectTarget(r.start);else if(!r.busy)scheduleReplay();
  });
  $("replay-speed").addEventListener("change",()=>{if(r.playing&&!r.busy)scheduleReplay();});
  document.querySelectorAll("[data-replay-kind]").forEach(b=>b.addEventListener("click",()=>{
    if(!r.summary)return;pauseReplay();
    r.kind=r.kind===b.dataset.replayKind?"all":b.dataset.replayKind;
    updateReplayFilters();loadEvidence();
  }));
  $("replay-flow-select").addEventListener("change",()=>chooseFlow($("replay-flow-select").value));
  $("flow-canvas").addEventListener("click",ev=>{const id=ribbonAt(ev);if(id)chooseFlow(r.flow===id?null:id);});
  $("flow-canvas").addEventListener("mousemove",ev=>{const id=ribbonAt(ev);$("flow-canvas").style.cursor=id?"pointer":"default";});
  $("replay-reset-filters").addEventListener("click",()=>{pauseReplay();r.kind="all";r.flow=null;updateReplayFilters();drawFlow();loadEvidence();});
  $("replay-more").addEventListener("click",()=>{pauseReplay();loadEvidence(true);});
  window.addEventListener("resize",()=>{if(state.view==="changes")drawFlow();});
}
