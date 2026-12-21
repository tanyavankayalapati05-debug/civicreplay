"use strict";

const $ = id => document.getElementById(id);
const API = "/api/v1";
const CITIES = {
  dallas: { label: "Dallas", region: "TEXAS", photo: "images/dallas-hero.jpg", alt: "Dallas skyline at dusk from Reunion Tower", credit: "Carol M. Highsmith / Library of Congress", creditUrl: "https://commons.wikimedia.org/wiki/File:Downtown_Dallas_at_dusk.jpg", source: "https://www.dallasopendata.com/Services/311-Service-Requests-October-1-2000-to-Present/4n3h-rfqm" },
  chicago: { label: "Chicago", region: "ILLINOIS", photo: "images/chicago-hero.jpg", alt: "Chicago skyline at dusk from the Adler Planetarium Skyline Walk", credit: "Akshat S. Chaturvedi / CC BY-SA 4.0", creditUrl: "https://commons.wikimedia.org/wiki/File:Chicago_skyline_from_Adler_2.jpg", source: "https://data.cityofchicago.org/Service-Requests/311-Service-Requests/v6vf-nfxy" }
};
const VIEWS = {
  overview: ["Overview", "Service intelligence", "Explore how public service requests evolve across recorded observations."],
  requests: ["Request explorer", "Request explorer", "Inspect individual service requests and their observed history."],
  changes: ["Change intelligence", "Change intelligence", "Reveal differences between captured states, including recorded update events."],
  runs: ["Collection history", "Collection history", "Review the data collection runs that power the observatory."]
};
const labels = {
  service_request_number: "Request ID", service_request_type: "Service type",
  department: "Department", status: "Status", created_date: "Created (source)",
  update_date: "Updated (source)", closed_date: "Closed (source)",
  overall_service_request_due: "Due date (source)"
};
const state = {
  city: "dallas", view: "overview", report: null, runs: [], runsNext: null,
  generation: 0, requestEpoch: 0, compareEpoch: 0, historyEpoch: 0,
  loading: false, ready: false, request: null, history: null
};
const number = n => n == null ? "—" : Number(n).toLocaleString("en-US");
const val = v => v == null || v === "" ? "Not reported" : String(v);
function utc(s) {
  if (!s) return "—";
  const d = new Date(s);
  return Number.isNaN(d.valueOf()) ? s : d.toLocaleString("en-US", {
    timeZone: "UTC", month: "short", day: "numeric", year: "numeric",
    hour: "2-digit", minute: "2-digit", hour12: false
  });
}
function sourceTime(s) { return s ? s.replace("T", " ") : "Not reported"; }
function node(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined && text !== null) e.textContent = String(text);
  if (cls) e.className = cls;
  return e;
}
function clear(id) { const e = $(id); e.replaceChildren(); return e; }
function empty(container, message) { container.replaceChildren(node("div", message, "empty")); }
function notify(message) { $("notification").textContent = message || ""; $("notification").hidden = !message; }
function setConnection(ok) {
  $("connection-dot").className = "dot " + (ok ? "online" : "offline");
  $("connection-label").textContent = ok ? "API connected" : "API unavailable";
}
function endpoint(suffix) { return API + "/cities/" + state.city + suffix; }
async function get(path, params = {}) {
  const q = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => { if (v !== null && v !== undefined && v !== "") q.set(k, v); });
  const res = await fetch(path + (q.size ? "?" + q : ""), {cache:"no-store"});
  if (!res.ok) {
    let detail = null;
    try { detail = (await res.json()).detail; } catch (_) {}
    const error = new Error(typeof detail === "string" ? detail : "Request failed (" + res.status + ").");
    error.status = res.status;
    throw error;
  }
  return res.json();
}
const stale = g => g !== state.generation;
function title() {
  const c = CITIES[state.city];
  $("city-label").textContent = c.label.toUpperCase() + " · " + c.region;
  $("source-link").href = c.source;
  $("breadcrumb-view").textContent = VIEWS[state.view][0];
  $("page-title").textContent = state.view === "overview" ? c.label + " in focus." : VIEWS[state.view][1];
  $("page-subtitle").textContent = state.view === "overview" ? "Explore the recorded history of " + c.label + " 311 service requests." : VIEWS[state.view][2];
  $("hero-photo").src = c.photo;
  $("hero-photo").alt = c.alt;
  $("hero-credit").href = c.creditUrl;
  $("hero-credit").textContent = "Photo: " + c.credit;
  document.querySelectorAll("[data-city]").forEach(b => b.setAttribute("aria-pressed", b.dataset.city === state.city));
  document.querySelectorAll("[data-view]").forEach(b => {
    const active = b.dataset.view === state.view;
    b.classList.toggle("active", active);
    if (active) b.setAttribute("aria-current", "page"); else b.removeAttribute("aria-current");
  });
}
function showView() {
  title();
  document.querySelectorAll(".view").forEach(el => { el.hidden = el.id !== state.view + "-view" || state.loading; });
  if (state.loading || !state.ready) return;
  if (state.view === "overview") renderOverview();
  if (state.view === "requests") {
    if (!state.request) resetRequests();
    else if (!state.request.loaded) loadPage(0);
  }
  if (state.view === "changes") prepareComparison();
  if (state.view === "runs") renderRuns();
}
async function reload() {
  const g = ++state.generation;
  state.loading = true; state.ready = false; state.request = null;
  state.runs = []; state.runsNext = null; state.report = null; state.latest = null;
  closeHistory(); notify(null); title();
  $("last-collected").textContent = "—";
  $("page-loading").hidden = false; $("page-loading").textContent = "Loading " + CITIES[state.city].label + " observations…";
  $("refresh-button").disabled = true;
  document.querySelectorAll(".view").forEach(el => el.hidden = true);
  try {
    await get(API + "/health");
    if (stale(g)) return;
    setConnection(true);
    const data = await get(API + "/cities");
    if (stale(g)) return;
    state.report = data.cities.find(c => c.source === state.city) || {state:"not_collected"};
    for (const city of data.cities) {
      const count = $("city-count-" + city.source);
      if (count) count.textContent = city.state === "collected" ? number(city.distinct_requests) + " observed requests" : city.state === "error" ? "Data unavailable" : "No captures yet";
    }
    $("last-collected").textContent = utc(state.report.last_observed_at_utc);
    if (state.report.state === "collected") {
      const runs = await get(endpoint("/runs"), {limit:100});
      if (stale(g)) return;
      state.runs = runs.items; state.runsNext = runs.next_cursor;
      if (state.runs.length >= 2) {
        try {
          const result = await get(endpoint("/changes"), {from_run:state.runs[1].run_id,to_run:state.runs[0].run_id});
          if (stale(g)) return;
          state.latest = result;
        } catch (e) { if (stale(g)) return; notify("Latest comparison unavailable: " + e.message); }
      }
    } else {
      notify(state.report.state === "error" ?
        "This city's saved database is unavailable. Check your local collection." :
        "No observations for this city yet. Collect data with incremental.py, then refresh.");
    }
    if (stale(g)) return;
    setFilters();
    state.ready = true;
  } catch (e) {
    if (stale(g)) return;
    setConnection(false); notify("Could not load CivicReplay: " + e.message + " Make sure the local server is running.");
    $("page-loading").textContent = "Data unavailable. Click Refresh to retry.";
  } finally {
    if (!stale(g)) {
      state.loading = false; $("refresh-button").disabled = false;
      $("page-loading").hidden = state.ready;
      if (state.ready) showView();
    }
  }
}
function bars(container, counts, showPercent = true) {
  container.replaceChildren();
  const entries = Object.entries(counts || {}).sort((a,b)=>b[1]-a[1] || a[0].localeCompare(b[0]));
  if (!entries.length) { empty(container,"No observed values to display."); return; }
  const max = Math.max(...entries.map(x=>x[1]),1), sum = entries.reduce((a,x)=>a+x[1],0);
  for (const [label,count] of entries) {
    const row = node("div",null,"bar-row"), track = node("div",null,"bar-track");
    const fill = node("div",null,"bar-fill"); fill.style.width = 100 * count / max + "%";
    track.append(fill); track.setAttribute("aria-hidden","true");
    const value = node("div",number(count),"bar-value");
    if (showPercent && sum) value.append(node("small",(100*count/sum).toFixed(1)+"%"));
    row.append(node("span",label,"bar-label"),track,value); container.append(row);
  }
}
function renderStatusMix(container, counts) {
  container.replaceChildren();
  const all = Object.entries(counts || {}).filter(([,n]) => n > 0).sort((a,b) => b[1]-a[1] || a[0].localeCompare(b[0]));
  if (!all.length) { empty(container, "No observed statuses yet."); return; }
  const total = all.reduce((sum,[,n]) => sum+n,0);
  const entries = all.slice(0,8);
  if (all.length > 8) entries.push(["Other ("+(all.length-8)+" statuses)", all.slice(8).reduce((sum,[,n])=>sum+n,0)]);
  const colors = ["#2855dc","#1ba3a0","#f7ac43","#8799eb","#db6c91","#7a51b4","#5bbf83","#b2bac8","#a5a9b0"];
  let start = 0;
  const segments = [];
  const legend = node("div",null,"donut-legend");
  for (const [index,[label,n]] of entries.entries()) {
    const end = start + 100*n/total;
    segments.push(colors[index]+" "+start+"% "+end+"%");
    start = end;
    const row = node("div",null,"legend-row"), swatch = node("span",null,"legend-swatch");
    swatch.style.backgroundColor = colors[index];
    const name = node("span",label,"legend-name"), count = node("strong",number(n)), share = node("span",(100*n/total).toFixed(1)+"%","legend-share");
    row.append(swatch,name,count,share); legend.append(row);
  }
  const donut = node("div",null,"donut");
  donut.style.backgroundImage = "conic-gradient("+segments.join(",")+")";
  donut.setAttribute("role","img");
  donut.setAttribute("aria-label","Status distribution of "+number(total)+" observed requests. Breakdown in adjacent legend.");
  const center=node("div",null,"donut-center");center.append(node("strong",number(total)),node("small","observed"));donut.append(center);
  container.append(donut,legend);
}
function renderRunChart() {
  const chart = clear("run-chart"), list = state.runs.slice(0,7).reverse();
  if (!list.length) { empty(chart,"No recorded captures yet."); return; }
  const max = Math.max(...list.map(r=>r.accepted),1);
  for (const r of list) {
    const col = node("div",null,"run-column"), plot=node("div",null,"plot"), bar=node("span");
    bar.style.height = (r.accepted/max*80) + "%";
    bar.append(node("b",number(r.accepted),"value")); plot.append(bar);
    col.append(plot,node("span","#"+r.run_id,"run-label"));
    col.title = "Capture "+r.run_id+": "+number(r.accepted)+" accepted records";
    chart.append(col);
  }
}
function metrics(container, items) {
  const grid = node("div",null,"change-metrics");
  items.forEach(([label,value]) => {
    const m = node("div",null,"change-metric"); m.append(node("strong",number(value)),node("small",label)); grid.append(m);
  });
  container.append(grid);
}
function details(container, pairs) {
  container.replaceChildren();
  pairs.forEach(([key,value]) => {
    const row=node("div"); row.append(node("dt",key),node("dd",value)); container.append(row);
  });
}
function renderOverview() {
  const r=state.report || {}, c=state.latest;
  $("m-requests").textContent=number(r.distinct_requests);
  $("m-versions").textContent=number(r.stored_versions);
  $("m-runs").textContent=number(r.runs);
  $("m-changes").textContent=c ? number(c.observed_update_events) : "—";
  $("m-change-note").textContent=c ? "Capture #"+c.from_run+" → #"+c.to_run : "Comparison needs two captures";
  renderStatusMix($("status-chart"),r.source_status_counts);
  renderRunChart();
  const cmp=clear("latest-comparison");
  if (c) {
    cmp.append(node("p","Capture #"+c.from_run+" → #"+c.to_run,"compare-caption"));
    metrics(cmp,[["Changed states",c.changed_at_endpoints],["First observed",c.first_observed_between_runs],["Unchanged states",c.unchanged_at_endpoints]]);
    cmp.append(node("p","Update events count all stored updates between these runs, including reverted changes.","chart-note"));
  } else empty(cmp,"At least two recorded captures are needed to compare changes.");
  details($("source-details"),[
    ["Source",CITIES[state.city].label+" 311"],
    ["Source watermark (as published)",sourceTime(r.source_watermark)],
    ["Last collected (UTC)",utc(r.last_observed_at_utc)],
    ["Due-date field",r.due_date_field_available == null ? "—" : r.due_date_field_available ? "Available (may be missing)" : "Not provided"],
    ["Data coverage","Observed requests only"]
  ]);
}
function setFilters() {
  $("request-search").value=""; $("status-filter").value="";
  const statuses=clear("native-statuses");
  for (const s of Object.keys(state.report.source_status_counts || {})) {
    if(s === "Unknown") continue;
    const opt=node("option"); opt.value=s; statuses.append(opt);
  }
  const snap=clear("snapshot-select");
  const latest=node("option","Latest observed"); latest.value=""; snap.append(latest);
  for (const r of state.runs) {
    const opt=node("option","#"+r.run_id+" · "+utc(r.observed_at)); opt.value=r.run_id; snap.append(opt);
  }
}
function resetRequests() {
  state.request={cursors:[null],page:0,next:null,anchor:null,loaded:false,
    q:$("request-search").value.trim(), status:$("status-filter").value.trim(), snapshot:$("snapshot-select").value};
  loadPage(0);
}
function statusPill(status) {
  const s=val(status), pill=node("span",s,"status-pill"), lower=s.toLowerCase();
  if (/^(closed|completed)/.test(lower)) pill.classList.add("closed");
  else if (/^(new|open|in progress|pending)/.test(lower)) pill.classList.add("pending");
  return pill;
}
function renderRows(items, anchor) {
  const body=clear("request-rows");
  for(const item of items) {
    const r=item.record,tr=node("tr");
    [r.service_request_number,r.service_request_type,r.department].forEach(v=>tr.append(node("td",val(v))));
    const status=node("td"); status.append(statusPill(r.status)); tr.append(status,node("td",utc(item.observed_at)));
    const cell=node("td"), btn=node("button","History →","history-link"); btn.type="button";
    btn.setAttribute("aria-label","History for request "+r.service_request_number);
    btn.addEventListener("click",()=>openHistory(r.service_request_number,anchor)); cell.append(btn);tr.append(cell);body.append(tr);
  }
  if (!items.length) {const tr=node("tr"), td=node("td","No requests match these filters.","empty");td.colSpan=6;tr.append(td);body.append(tr);}
}
async function loadPage(index) {
  const g=state.generation, epoch=++state.requestEpoch, r=state.request;
  if (!r || index<0 || index>=r.cursors.length) return;
  $("previous-page").disabled=true;$("next-page").disabled=true;
  $("request-summary").textContent="Loading requests…"; clear("request-rows");
  if (state.report?.state!=="collected") {
    $("request-summary").textContent="No saved observations for this city.";
    $("page-number").textContent="Page 1";return;
  }
  try {
    const result=await get(endpoint("/requests"),{limit:20,after:r.cursors[index],
      as_of_run:r.anchor || r.snapshot,status:r.status,q:r.q});
    if(stale(g)||epoch!==state.requestEpoch)return;
    r.anchor=result.as_of_run;r.loaded=true;r.page=index;r.next=result.next_cursor;
    renderRows(result.items,result.as_of_run);
    $("request-summary").textContent=number(result.items.length)+" requests on this page · Snapshot #"+val(result.as_of_run);
    $("page-number").textContent="Page "+(index+1);$("previous-page").disabled=index===0;$("next-page").disabled=!r.next;
  } catch(e) {
    if(stale(g)||epoch!==state.requestEpoch)return;
    $("request-summary").textContent=e.message;
  }
}
function prepareComparison() {
  ++state.compareEpoch;
  const from=clear("from-run"),to=clear("to-run");
  for(const r of state.runs){for(const select of [from,to]){const opt=node("option","#"+r.run_id+" · "+utc(r.observed_at));opt.value=r.run_id;select.append(opt);}}
  $("compare-button").disabled=state.runs.length<2;
  from.disabled=to.disabled=state.runs.length<2;
  if(state.runs.length<2){empty($("comparison-result"),"At least two captures from this city are required.");return;}
  from.selectedIndex=1;to.selectedIndex=0;
  if(state.latest)renderComparison(state.latest);else compare();
}
function diffRows(container, fields) {
  const list=node("div",null,"diff-list");
  for(const [key,diff] of Object.entries(fields)){
    const row=node("div",null,"diff-row");
    row.append(node("span",labels[key]||key,"diff-field"),node("span",val(diff.before),"diff-before"),node("span","→","diff-arrow"),node("span",val(diff.after),"diff-after"));
    list.append(row);
  }
  container.append(list);
}
function renderComparison(c) {
  const result=clear("comparison-result");
  result.append(node("p","Capture #"+c.from_run+" ("+utc(c.from_observed_at)+") → #"+c.to_run+" ("+utc(c.to_observed_at)+") UTC","compare-caption"));
  metrics(result,[["Changed states",c.changed_at_endpoints],["First observed",c.first_observed_between_runs],["Update events",c.observed_update_events]]);
  result.append(node("p",number(c.unchanged_at_endpoints)+" previously observed requests had identical endpoint states. Intermediate updates may occur between captures.","compare-caption"));
  result.append(node("h3","Fields changed at endpoints","section-heading"));
  const chart=node("div",null,"bar-chart");chart.style.minHeight="0";bars(chart,c.fields_changed,false);result.append(chart);
  result.append(node("h3","Changed request examples","section-heading"));
  if(!c.examples?.length)result.append(node("p","No changed endpoint states were observed in this comparison.","empty"));
  for(const e of c.examples||[]){
    const card=node("article",null,"example-card"),head=node("div",null,"example-top"),btn=node("button","View history →","history-link");
    btn.addEventListener("click",()=>openHistory(e.request_id,c.to_run));head.append(node("h3",e.request_id),btn);card.append(head);diffRows(card,e.fields_changed);result.append(card);
  }
}
async function compare() {
  const g=state.generation,epoch=++state.compareEpoch,from=+$("from-run").value,to=+$("to-run").value;
  if(!from||!to||from>=to){empty($("comparison-result"),"Choose a starting capture that precedes the ending capture.");return;}
  $("compare-button").disabled=true;empty($("comparison-result"),"Comparing observations…");
  try {
    const result=await get(endpoint("/changes"),{from_run:from,to_run:to,examples:20});
    if(!stale(g)&&epoch===state.compareEpoch)renderComparison(result);
  } catch(e){if(!stale(g)&&epoch===state.compareEpoch)empty($("comparison-result"),e.message);}
  finally{if(!stale(g)&&epoch===state.compareEpoch)$("compare-button").disabled=false;}
}
function renderRuns(){
  const body=clear("run-rows");
  for(const r of state.runs){const tr=node("tr");["#"+r.run_id,utc(r.observed_at),number(r.fetched),number(r.accepted),number(r.rejected)].forEach(v=>tr.append(node("td",v)));body.append(tr);}
  if(!state.runs.length){const tr=node("tr"),td=node("td","No capture runs have been recorded.","empty");td.colSpan=5;tr.append(td);body.append(tr);}
  $("run-count").textContent=number(state.runs.length)+" capture runs loaded";$("load-runs").hidden=!state.runsNext;
}
async function loadRuns(){
  const g=state.generation; $("load-runs").disabled=true;
  try{const result=await get(endpoint("/runs"),{limit:100,before:state.runsNext});if(stale(g))return;state.runs.push(...result.items);state.runsNext=result.next_cursor;renderRuns();}
  catch(e){if(!stale(g))notify(e.message);}
  finally{if(!stale(g))$("load-runs").disabled=false;}
}
function closeHistory(){
  ++state.historyEpoch;state.history=null;
  if($("history-dialog").open)$("history-dialog").close();
}
async function openHistory(id,anchor){
  state.history={id,anchor,next:0,previous:null,timeline:node("div",null,"timeline")};
  $("history-title").textContent=id;$("history-subtitle").textContent=CITIES[state.city].label+" · Observed versions";
  $("more-history").hidden=true;empty($("history-content"),"Loading history…");
  if(!$("history-dialog").open)$("history-dialog").showModal();
  await loadHistory();
}
async function loadHistory(){
  const h=state.history;
  if(!h)return;
  const g=state.generation,epoch=++state.historyEpoch;
  $("more-history").disabled=true;
  try{
    const data=await get(endpoint("/requests/"+encodeURIComponent(h.id)+"/history"),{as_of_run:h.anchor,after_version:h.next,limit:50});
    if(stale(g)||epoch!==state.historyEpoch)return;
    h.anchor=data.as_of_run; h.next=data.next_cursor;
    $("history-subtitle").textContent=CITIES[state.city].label+" · Through capture #"+h.anchor;
    if(!$("history-content").contains(h.timeline))$("history-content").replaceChildren(h.timeline);
    for(const item of data.items){
      const r=item.record,entry=node("article",null,"timeline-entry"),title=node("div",null,"timeline-title");
      title.append(node("span",item.change_type==="first_seen"?"First observed":"Observed update"),statusPill(r.status));
      entry.append(title,node("div","Capture #"+item.run_id+" · "+utc(item.observed_at)+" UTC","timeline-date"));
      if(h.previous){
        const changes={};for(const key of Object.keys(labels)){if(h.previous[key]!==r[key])changes[key]={before:h.previous[key],after:r[key]};}
        diffRows(entry,changes);
      }else{
        const dl=node("dl",null,"detail-list");details(dl,[["Service type",val(r.service_request_type)],["Department",val(r.department)],["Created (source)",sourceTime(r.created_date)],["Updated (source)",sourceTime(r.update_date)],["Closed (source)",sourceTime(r.closed_date)],["Due (source)",sourceTime(r.overall_service_request_due)]]);entry.append(dl);
      }
      h.previous=r;h.timeline.append(entry);
    }
    $("more-history").hidden=!h.next;
  }catch(e){if(!stale(g)&&epoch===state.historyEpoch)empty($("history-content"),e.message);}
  finally{if(!stale(g)&&epoch===state.historyEpoch)$("more-history").disabled=false;}
}
function route(){
  const key=location.hash.slice(1);
  state.view=Object.hasOwn(VIEWS,key)?key:"overview";showView();
}
document.querySelectorAll("[data-city]").forEach(b=>b.addEventListener("click",()=>{if(b.dataset.city!==state.city){state.city=b.dataset.city;reload();}}));
$("refresh-button").addEventListener("click",reload);
$("request-filters").addEventListener("submit",e=>{e.preventDefault();resetRequests();});
$("clear-filters").addEventListener("click",()=>{$("request-search").value="";$("status-filter").value="";$("snapshot-select").value="";resetRequests();});
$("previous-page").addEventListener("click",()=>loadPage(state.request.page-1));
$("next-page").addEventListener("click",()=>{const r=state.request;if(r?.next){r.cursors[r.page+1]=r.next;loadPage(r.page+1);}});
$("comparison-form").addEventListener("submit",e=>{e.preventDefault();compare();});
$("load-runs").addEventListener("click",loadRuns);
$("close-history").addEventListener("click",closeHistory);
$("close-history-footer").addEventListener("click",closeHistory);
$("history-dialog").addEventListener("cancel",e=>{e.preventDefault();closeHistory();});
$("more-history").addEventListener("click",loadHistory);
window.addEventListener("hashchange",route);
route();reload();
