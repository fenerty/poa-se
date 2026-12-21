"use strict";
(()=>{
 const search=by("libQuery"), select=by("libChoice"), reset=by("libClear");
 const intro=by("shelfIntro").textContent;
 const filters=[...by("libFilters").querySelectorAll("[data-filter]")];
 const sections=[...document.querySelectorAll("#libResults section")];
 const labels=new Map(filters.map(link=>[link.dataset.filter,link.textContent]));
 const normalize=s=>s.normalize("NFKD").toLowerCase().replace(/['’]/g,"").replace(/[^a-z0-9]+/g," ").trim();
 for(const section of sections){
   const label=document.createElement("h3");
   label.className="libSubject";
   label.textContent=labels.get(section.dataset.topic);
   section.prepend(label);
 }
 const entries=sections.flatMap(section=>[...section.querySelectorAll(".libEntry")].map(link=>{
   const topic=section.dataset.topic;
   return {link,topic,text:normalize([labels.get(topic),link.textContent,link.dataset.keywords].join(" "))};
 }));
 const belongs=(entry,id)=>id==="all"||id===entry.topic||(id==="picks"&&entry.link.hasAttribute("data-pick"));
 for(const link of filters){
   const id=link.dataset.filter, n=entries.filter(x=>belongs(x,id)).length;
   const count=document.createElement("span");
   count.textContent=n;
   link.append(count);
   select.add(new Option(labels.get(id)+" ("+n+")",id));
 }
 const intros={
   picks:"",
   all:"Choose a subject to see summaries, or open an item directly.",
   ...Object.fromEntries(sections.map(s=>[s.dataset.topic,s.dataset.intro]))
 };
 let topic="picks";
 function render(){
   const query=search.value.trim(),terms=normalize(query).split(" ").filter(Boolean);
   const featured=!query&&topic==="picks";
   by("main").classList.toggle("featured",featured);
   by("main").classList.toggle("compactIndex",!query&&topic==="all");
   by("moreCases").hidden=!featured;
   by("shelfTitle").textContent=featured?"Case studies":"Full index";
   by("shelfIntro").textContent=featured?intro:
     "Browse the whole portfolio by subject. The research archive keeps earlier studies and open leads together.";
   document.title=by("shelfTitle").textContent+" · Present on Admission: Standard Error";
   select.value=query?"all":topic;
   for(const link of filters){
     if(!query&&link.dataset.filter===topic)link.setAttribute("aria-current","true");
     else link.removeAttribute("aria-current");
   }
   let n=0;
   for(const entry of entries){
     const hit=query?terms.length>0&&terms.every(word=>entry.text.includes(word)):belongs(entry,topic);
     entry.link.hidden=!hit;
     if(hit)n++;
   }
   for(const section of sections){
     section.hidden=!section.querySelector("a:not([hidden])");
     section.querySelector(".libSubject").hidden=!(query||topic==="all");
   }
   by("libTitle").textContent=query?"Search results":topic==="all"?"All work":labels.get(topic);
   by("libCount").textContent=n+(n===1?" result":" results")+(query?" across all topics":"");
   by("libSummary").textContent=query?"":intros[topic];
   by("libSummary").hidden=Boolean(query);
   by("libEmpty").hidden=n>0;
   reset.hidden=!query;
 }
 function restore(){
   const params=new URLSearchParams(location.search), id=params.get("topic");
   topic=labels.has(id)?id:"picks";
   search.value=params.get("q")||"";
   render();
 }
 function save(push=false){
   const next=new URL(location.href);
   next.search="";next.hash="";
   if(topic!=="picks")next.searchParams.set("topic",topic);
   if(search.value.trim())next.searchParams.set("q",search.value.trim());
   if(next.href!==location.href)history[push?"pushState":"replaceState"](null,"",next);
   render();
 }
 function choose(id){
   topic=id;search.value="";save(true);
   if(id==="picks"){by("libQuery").focus({preventScroll:true});window.scrollTo(0,0)}
 }
 filters.forEach(link=>link.addEventListener("click",e=>{
   if(e.ctrlKey||e.metaKey||e.shiftKey||e.altKey||e.button!==0)return;
   e.preventDefault();choose(link.dataset.filter);
 }));
 select.onchange=()=>choose(select.value);
 search.oninput=()=>save();
 reset.onclick=()=>{search.value="";save();search.focus()};
 by("libFind").onclick=()=>{by("hospitalFinder").click();by("finderQ").value=search.value;by("finderQ").dispatchEvent(new Event("input"))};
 addEventListener("popstate",restore);
 restore();
})();
