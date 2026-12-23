"use strict";
// Keep the same fragments on both reference pages. All receipt IDs live in their original panels.
(()=>{
 const tracker=page==="tracker", other=tracker?"guide":"tracker";
 // Orient new readers with a concrete result before the detailed records.
 const examples=[
  ["research-trace","Maine · Hospital ranking","Which hospital earned more patient revenue?","trace.html#pair",
   ["I matched revenue, discharges and beds for all ten ranked hospitals to Medicare records.",
    "I subtracted Maine Medical Center’s revenue from Eastern Maine’s in each source. Eastern Maine went from $338 million ahead to $662 million behind.",
    "The repeated subtotal explains nearly all of Eastern Maine’s difference. The other hospital’s $179.5 million gap remains open."],
   ["Definitive Healthcare’s June 2024 ranking, figure 1. The matching Medicare summary rows are 2,944 and 1,972, counting the header.",
    "Maine’s Report B, pages 87 and 47. Compare the two FY2022 amounts with Report A, page 39.",
    "Both state reports show the same values. I found the same $1.18 billion twice in Eastern Maine’s worksheet. The publisher’s exact data feed is unknown."]],
  ["origins","Geisinger · Patient origins","Do the two hospitals serve similar areas?","origins.html#oReach",
   ["I compared county poverty rates for Danville and Wyoming Valley.",
    "I weighted county rates by visible mapped Medicare stays. The 3.60-point gap shrinks to 0.01, but the county shares overlap by only 5.1%.",
    "These are area rates and repeated stays count separately. I tested a hypothetical one to ten stays for each mapped hidden count."],
   ["CMS 2024 Hospital Service Area file. Look up providers 390006 and 390270.",
    "Use each mapped ZIP’s county shares and the visible discharge counts. The geography records below identify the county estimates.",
    "Check visible stays, hidden rows and mapping coverage for each provider. Test the range before deciding which hospital ranks higher."]],
  ["labor","Geisinger · Contract labor","What did the reported contract labor figure measure?","labor.html#trace",
   ["I traced a published amount to two lines on the same Medicare form.",
    "I held six full-year providers fixed. Benefits rose 24.7% while direct patient care contract costs fell 76% from 2022 to 2024.",
    "The direct care total cannot isolate travel nurses or represent every contract."],
   ["Geisinger Medical Center’s 2024 Medicare report 825435 and Hospital Prism’s provider profile.",
    "Compare S-3 Part IV line 24 with Part V line 1, column 1. They report $147,892,134 and $25,044,134.",
    "The profile value matches benefits exactly. The original form and instructions identify the direct care field."]],
  ["retirement","Arizona · Medicare payments","Who would have gained from the wage errors?","retirement.html#azMethod",
   ["I used the two wage indexes in the audit and held hospital volumes fixed.",
    "I modeled the difference for 54 hospitals. The other 53 would have received 95.3% of the increase.",
    "The contractor corrected the errors in time. The $11.52 million reconstruction is an estimate of avoided payments."],
   ["The federal audit estimated $11.6 million in avoided payments across all four findings.",
    "For St. Joseph’s, check the corrected Impact file at row 107 and Table 2 at row 111.",
    "Rebuild the $542,116 hospital estimate. The auditors substituted earlier volumes for 11 hospitals, which limits an exact national file replay."]],
  ["reconciliation","UW Medical Center · Medicare wages","Why do the wage totals differ by $34.5 million?","observatory.html",
   ["I matched provider 500008 and both fiscal dates across two hospital archives and six Medicare wage releases.",
    "The earlier report agrees with Medicare. The later report drops $34,505,484 and 221,660 hours of physician administration.",
    "The arithmetic identifies the line. It does not establish why it changed or whether payments were wrong."],
   ["FY2023 hospital cost reports, April 2025 and October 2026 editions. Compare reports 793137 and 825928.",
    "Read numeric row 14,305,247 in the April archive and row 2,809 in the FY2027 correction file.",
    "Compare the signed components with the total gap, then check wage-related costs separately. Both unexplained amounts are zero."]]
 ];
 const example=by("referenceChoice");
 for(const [key,name] of examples)example.add(new Option(name,key));
 function present(){
   const [key,,question,link,method,sources]=examples[example.selectedIndex];
   const titles=tracker?["Start with","Where to look","What to verify"]:["How I checked","What changed","What remains uncertain"];
   by("referenceExample").innerHTML='<h2>'+esc(question)+'</h2><div class="referenceSteps">'+(tracker?sources:method)
     .map((v,i)=>'<div><b>'+titles[i]+'</b><p>'+esc(v)+'</p></div>').join("")+'</div><div class="referenceLinks">'+
     '<a href="#'+key+'">'+(tracker?"Inspect source files and versions":"See the full method")+' →</a>'+
     '<a href="'+link+'">Try the comparison →</a><a href="'+other+'.html#'+key+'">'+(tracker?"How I calculated it":"Check the sources")+' →</a></div>';
 }
 example.onchange=present;
 present();
 const categories=[
   ["Hospital finances","Rankings, published findings and margin reversals",[
     ["research-trace","Maine rankings and research citations","Eastern Maine Medical Center hospital revenue"],
     ["investigations","Holy Family, Health Affairs and California","Wisconsin NASHP publication AI summary profitability"],
     ["publication","Arizona patient revenue","$805 million tax returns decline"],
     ["retained","Hendrick and published income","retained NASHP"],
     ["ancillary","Aspirus and the national charge audit","Minnesota losses"],
     ["campus","Shared financial statements","Wisconsin campuses"],
     ["proof","Report reviews and margin reversals","Braxton Pennsylvania Endless Mountains"],
     ["national","National dashboard and financial checks","flagged reports anomalies profiles loss rates"],
     ["integrity","Hawaii, Oklahoma and Texas cases","Kauai Muscogee AD Hospital East"]
   ]],
   ["Patients & staffing","Community, reporting periods and labor costs",[
     ["origins","Geisinger patient origins","ZIP suppression discharge poverty home county"],
     ["labor","Geisinger contract labor","benefits staffing Hospital Prism"],
     ["phc4","Pennsylvania reporting periods","PHC4 fiscal year revenue"],
     ["sites340b","340B participating sites","HRSA registrations outpatient"]
   ]],
   ["Medicare payments","Inpatient case mix, wage floors and program rules",[
     ["claims","Inpatient claims and case mix","Maine Bangor Portland Medicare 2024 provider service MS-DRG suppression discharge payment 110209 Arizona reimbursement"],
     ["wage","Wage index corrections","Wilkes Ohio Nantucket reimbursement"],
     ["retirement","Arizona payments and retirement costs","pension near miss statewide wage floor"],
     ["connecticut","Connecticut wage data and research","John Dempsey revisions"],
     ["dempsey","Dempsey reports and revisions","Connecticut UConn retirement"],
     ["payments","Uncompensated care and Medicare rates","pricing IPPS DSH S-10"]
   ]],
   ["Data engineering","Warehouse versions, identifiers and reconciliation",[
     ["medicare","Versioned Medicare warehouse","engineering observatory DuckDB replay Geisinger"],
     ["relationships","Provider identity","Sanford CCN NPI matching joins"],
     ["reconciliation","UW wage reconciliation","University of Washington Harborview line 15"],
     ["persistence","Changes across report editions","archive versions"]
   ]],
   ["Hospital records","Financial atlas, tax returns and provider links",[
     [tracker?"release":"denominator","Financial atlas","annual source editions file validation eligible losses CMS geometry"],
     [tracker?"nonprofit":"links","Form 990 and hospital relationships","NPPES nonprofit CMS CHOW ownership IRS tax returns community benefit"]
   ]],
   ["Research archive","Exploratory work on leadership, outcomes and staffing",[
     ["staffing","Private equity and staffing","buyouts medical workers"],
     [tracker?"study":"provider-change","Ownership and patient outcomes","leadership heart failure research study"],
     ["longitudinal","Shared CEO pay over time","annual history before after transitions"],
     ["geisinger","Geisinger leadership records","CEO timeline"],
     ["watch","Leadership and county measures","economic community health signals margin"],
     ["news","News review and automation","monitor triage agent"]
   ]],
   ["Project notes","Build history and proposals outside the current results",[
     ["milestones","Delivery plan","roadmap phases status build milestones"],
     ["proposals","Proposed sources","opportunities proposed data"],
     ...tracker?[]:[["future-links","Possible connections","future study"]]
   ]]
 ];
 const index=by("referenceIndex"), input=by("referenceQuery"), expand=by("referenceExpand");
 const topics=by("topics"), reader=by("referenceReader"), content=by("referenceContent");
 const counterpart={denominator:"release",release:"denominator",nonprofit:"links",links:"nonprofit",
   "provider-change":"study",study:"provider-change","future-links":"proposals"};
 const normalize=s=>s.toLowerCase().replace(/[^a-z0-9]+/g," ").trim();
 const rows=[], groups=[];
 const shared=by(tracker?"originLedger":"boundaryGuide");
 const owners=new Map();
 for(const [label,hint,entries] of categories){
   const group=document.createElement("details");
   group.innerHTML='<summary><b>'+esc(label)+'</b><span>'+esc(hint)+'</span></summary>';
   const list=document.createElement("div");
   for(const [key,title,aliases] of entries){
     const node=by(key), panel=["denominator","release"].includes(key)?by("atlasEvidence"):node;
     const link=document.createElement("a");
     link.href="#"+key;link.textContent=title;
     list.append(link);
     // Include the actual source IDs so a pasted identifier can recover its enclosing topic.
     const terms=normalize([label,key,title,aliases,...Array.from(panel.querySelectorAll("[id]"),x=>x.id)].join(" "));
     const topic={key,title,panel,link,terms,group};
     rows.push(topic);
     owners.set(panel,topic);
   }
   group.append(list);
   index.append(group);
   groups.push(group);
 }
 const opened=new Set();
 let searching=false;
 function filterTopics(){
   const words=normalize(input.value).split(" ").filter(Boolean);
   if(words.length&&!searching){
     opened.clear();
     groups.filter(g=>g.open).forEach(g=>opened.add(g));
   }
   for(const item of rows)item.link.hidden=!words.every(w=>item.terms.includes(w));
   const matches=rows.filter(t=>!t.link.hidden).length;
   for(const g of groups){
     g.hidden=!g.querySelector("a:not([hidden])");
     if(words.length)g.open=!g.hidden;
     else if(searching)g.open=opened.has(g);
   }
   searching=words.length>0;
   expand.hidden=searching;
   by("referenceClear").hidden=!input.value;
   by("referenceStatus").textContent=searching?
     (matches?matches+(matches===1?" matching topic":" matching topics"):"No topics match. Try a hospital, state or measure."):
     "Browse "+rows.length+" topics by subject";
   setExpandLabel();
 }
 const allOpen=()=>groups.every(g=>g.open);
 function setExpandLabel(){
   expand.textContent=allOpen()?"Collapse all subjects":"Show all topics";
 }
 expand.onclick=()=>{
   const open=!allOpen();
   for(const g of groups)g.open=open;
   setExpandLabel();
 };
 for(const g of groups)g.addEventListener("toggle",setExpandLabel);
 input.oninput=filterTopics;
 input.onkeydown=event=>{
   if(event.key==="Enter"&&searching){
     const hit=index.querySelector("a:not([hidden])");
     if(hit)hit.click();
   }
 };
 by("referenceClear").onclick=()=>{input.value="";filterTopics();input.focus()};
 filterTopics();
 by("referenceBrowse").hidden=false;

 // evidence.js continues to populate receipts and expand their native details. Only hide
 // whole, unrelated panels here so we never change an existing filter or receipt state.
 function targetFor(id){
   if(typeof probes!=="undefined"&&probes.get(id)?.watch)return by("watch");
   if(!by(id)&&id.startsWith("annual-")&&by("vintage")){
     by("vintage").value=by("family").value="";
     by("vintage").dispatchEvent(new Event("input"));
   }
   return by(id);
 }
 let active=null;
 function route(){
   const id=location.hash==="#claim"?"milestones":location.hash.slice(1);
   if(active&&id==="main")return;
   const target=targetFor(id);
   let owner=target;
   while(owner&&!owners.has(owner))owner=owner.parentElement;
   const subject=owners.get(owner)||(shared.contains(target)?owners.get(by("origins")):null);
   const before=active;
   const current=examples.find(([key])=>key===subject?.key);
   const lead=by("referenceLead");
   lead.hidden=!current;
   if(current){
     example.value=current[0];present();
     lead.innerHTML='<a href="'+current[3]+'">← '+esc(current[2])+'</a>';
   }
   active=subject;
   topics.hidden=!!subject;
   reader.hidden=content.hidden=!subject;
   if(!subject){
     if(before){
       const back=before.group.open&&!before.link.hidden?before.link:input;
       back.focus({preventScroll:true});
       if(id!=="main")back.scrollIntoView({block:"nearest"});
     }
     return;
   }
   const combined=id==="boundaries"||id==="originLedger";
   for(const t of rows)t.panel.classList.toggle("refOff",t!==subject&&!(combined&&shared.contains(t.panel)));
   shared.classList.toggle("refOff",!shared.contains(subject.panel));
   shared.classList.toggle("refSingle",!combined);
   if(tracker&&shared.contains(subject.panel))shared.open=true;
   const title=by("referenceTitle");
   title.textContent=(tracker?"Sources & checks":"Methods")+" / "+(combined?"Reporting boundaries":subject.title);
   by("referencePair").href=other+".html#"+(counterpart[subject.key]||subject.key);
   const root=subject.key===id||combined||target===subject.panel;
   const focus=root?title:target.tagName==="DETAILS"?target.querySelector("summary"):target;
   if(!focus.hasAttribute("tabindex")&&!focus.matches("a,input,button,select,summary"))focus.tabIndex=-1;
   focus.focus({preventScroll:true});
   if(root)requestAnimationFrame(()=>window.scrollTo(0,0));
   else{
     for(let el=target;el;el=el.parentElement)if(el.tagName==="DETAILS")el.open=true;
     requestAnimationFrame(()=>target.scrollIntoView({block:"start"}));
   }
 }
 window.addEventListener("hashchange",route);
 route();
})();
