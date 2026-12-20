"use strict";
(function(){
  const d=window.MOC_NEWS,source=by("nSource"),scope=by("nScope"),search=by("nFind"),detail=by("nDetail"),list=by("nList");
  const day=s=>!s?"Unrecorded":new Date(s.slice(0,10)+"T12:00:00Z").toLocaleDateString("en-US",{timeZone:"UTC",month:"short",day:"numeric",year:"numeric"});
  const org=r=>r.organization||r.publisher;
  const order=[...d.leads].sort((a,b)=>(b.published||"").localeCompare(a.published||"")||a.url.localeCompare(b.url));
  const n=d.leads.length, hospital=d.leads.filter(r=>r.scope==="Hospital").length;
  by("newsSummary").innerHTML=`<div><strong>${fmt(d.urls)}</strong><span>Dated URLs checked</span></div>
    <div><strong>${fmt(n)}</strong><span>Notices for review</span></div>
    <div><strong>${fmt(hospital)}</strong><span>Hospital roles to check</span></div>
    <div><b>${day(d.checked_at)} · Local pilot</b><span class="bar"><i style="width:${n?100*d.parsed/n:0}%"></i></span>
    <span>${fmt(d.parsed)} parsed · ${fmt(d.manual)} manually read${n>d.parsed+d.manual?" · "+(n-d.parsed-d.manual)+" URL only":""}</span></div>`;
  for(const s of d.sources)source.add(new Option(s.publisher,s.publisher));
  for(const s of new Set(order.map(r=>r.scope||"Unresolved")))scope.add(new Option(s,s));
  by("nEvidence").textContent=`Checked ${d.checked_at.slice(0,10)} at ${d.checked_at.slice(11,19)} UTC. The run took ${d.seconds} seconds and read ${fmt(d.bytes)} response bytes. Snapshot ${d.id}.`;
  by("nSources").innerHTML=d.sources.map(s=>`<details><summary>${esc(s.publisher)}
    <small>${fmt(s.links)} dated URLs · ${fmt(order.filter(r=>r.publisher===s.publisher).length)} leads</small></summary>
    <p class="small"><a href="${esc(s.url)}">Publisher sitemap ↗</a><br>${esc(s.captured_at)} · ${fmt(s.bytes)} bytes<br>SHA-256 <code>${esc(s.sha256)}</code></p></details>`).join("");
  function show(r,move){
    for(const b of list.children)b.setAttribute("aria-pressed",String(b.dataset.id===r.id));
    const conflict=r.published&&r.path_month!==r.published.slice(0,7);
    const proof=r.method==="Manual reading"?`Checked ${esc(r.checked)} using the publisher’s article. No article file was retained.`
      :r.method==="Article parser"?`${r.cached?"Carried forward from":"Read"} ${esc(r.captured_at)} · ${fmt(r.bytes)} bytes<br>SHA-256 <code>${esc(r.sha256)}</code>`
      :"The URL alone suggests a role. The article needs a separate check.";
    const other=order.filter(x=>x.id!==r.id&&r.person&&r.person===x.person&&x.publisher===r.publisher);
    detail.innerHTML=`<div class="line"><span class="eyebrow">Awaiting review</span><small>${esc(r.method)}</small></div>
      <h2>${esc(r.person||"Name unresolved")}</h2>
      <h3>${esc(r.role||"Role unresolved")} · ${esc(org(r))}</h3>
      <p>${esc(r.signal)} · ${esc(r.scope||"Scope unresolved")} · ${esc(r.publisher)}</p>
      <div class="noticeDates"><div><small>Release date</small><strong>${day(r.published)}</strong></div>
      <div><small>Explicit start or end date</small><strong>${r.effective?day(r.effective):"Needs review"}</strong></div></div>
      <p class="dateNote">${conflict?`The URL contains ${esc(r.path_month)}, but the publisher dates this notice ${day(r.published)}. `:""}${r.effective?"Check the stated date and role against the original before using either.":"A publication date alone cannot tell us when a role changed."}</p>
      <div class="source-line"><a class="action" href="${esc(r.url)}">Read the announcement ↗</a><a href="news.html?lead=${r.id}">Link to notice</a></div>
      ${other.map(x=>`<p class="small">Same name and publisher · <a href="news.html?lead=${x.id}">${esc(x.signal)} on ${day(x.published)}</a>. Check both notices before combining records.</p>`).join("")}
      <details><summary>Inspect source evidence</summary>
       <p class="small">${esc(r.locator||"Dated URL")} · ${esc(r.publisher)}<br>${proof}</p>
       <p class="small">URL month ${esc(r.path_month)} · First seen ${esc(r.first_seen)}<br>Publisher modification field ${esc(r.modified||"absent")}<br>URL identifier <code>${esc(r.id)}</code></p></details>
      <p class="small">No Medicare provider is assigned. <a href="events.html${r.publisher==="Geisinger"?"?q=Geisinger#register":""}">See reviewed leadership history →</a></p>`;
    if(move&&matchMedia("(max-width:800px)").matches){detail.focus({preventScroll:true});detail.scrollIntoView({block:"start"})}
  }
  function draw(id){
    const words=search.value.toLowerCase().trim().split(/\s+/);
    const rows=order.filter(r=>(!source.value||r.publisher===source.value)&&(!scope.value||(r.scope||"Unresolved")===scope.value)
      &&words.every(w=>[r.publisher,r.person,r.role,r.organization,r.signal,r.scope,r.published].join(" ").toLowerCase().includes(w)));
    by("nCount").textContent=`${rows.length} of ${n} notices · Newest published first`;
    list.replaceChildren();
    if(!rows.length){detail.innerHTML="<h3>No matching notices</h3><p>Clear a filter to see more leads.</p>";return}
    for(const r of rows){
      const b=document.createElement("button");b.type="button";b.dataset.id=r.id;
      b.innerHTML=`<span class="line"><b>${esc(r.person||"Name unresolved")}</b><time>${day(r.published)}</time></span>
      <span>${esc(r.role||r.signal)}</span><small>${esc(org(r))} · ${esc(r.scope||"Unresolved")}</small>`;
      b.onclick=()=>show(r,true);list.append(b);
    }
    const pick=rows.find(r=>r.id===id)||rows[0];
    show(pick,false);
    list.scrollTop=rows.indexOf(pick)?list.children[rows.indexOf(pick)].offsetTop-list.firstElementChild.offsetTop:0;
  }
  source.onchange=scope.onchange=search.oninput=()=>draw();
  by("nReset").onclick=()=>{source.value=scope.value=search.value="";draw()};
  source.value=url.get("publisher")||"";
  if(source.selectedIndex<0)source.selectedIndex=0;
  draw(url.get("lead"));
})();
