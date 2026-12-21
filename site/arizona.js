"use strict";
(()=>{
 const data=window.POA_PUBLICATION;
 const {trends,years}=data.case;
 const [a,b]=years;
 const source=Object.fromEntries(data.sources.map(s=>[s.id,s.url]));
 for(const link of document.querySelectorAll("[data-source]"))link.href=source[link.dataset.source];
 const keys=["asFiled","once","returns"];
 const labels=["Medicare as filed","Medicare with one subtraction","Form 990 · Part VIII"];
 const descriptions=[
  "The profile compares net patient revenue across all payers in two Medicare cost reports.",
  "Remove $804,839,000 from 2023 only. Keep deductions, the 2024 figure and every other entry fixed.",
  "Both tax returns identify the same hospital and fiscal dates. Each reports net patient revenue separately."
 ];
 const money=x=>"$"+fmt(x);
 const pct=x=>(x<0?"−":"+")+Math.abs(x).toFixed(1)+"%";
 const buttons=document.querySelectorAll("button[data-view]");
 function show(key){
  const t=trends[key],i=keys.indexOf(key);
  for(const btn of buttons)btn.setAttribute("aria-pressed",String(btn.dataset.view===key));
  by("trend").innerHTML='<div class="iHero"><span>'+labels[i]+'</span><strong class="'+(t.pct<0?"iLoss":"")+
   '">'+pct(t.pct)+'</strong><p>'+descriptions[i]+'</p></div>'+
   [t.before,t.after].map((value,j)=>'<div class="iSlope"><div><b>'+years[j].year+'</b><strong>'+
    money(value)+'</strong></div><div class="iRail"><i style="width:'+value/1e7+'%"></i></div></div>').join("");
 }
 for(const btn of buttons)btn.onclick=()=>show(btn.dataset.view);
 show("asFiled");
 const list=rows=>rows.map(([k,v])=>'<div><dt>'+k+'</dt><dd>'+v+'</dd></div>').join("");
 const cell=n=>a.cells["G2/0"+n+"00/003"][0];
 by("components").innerHTML=list([
  ["18 · Ancillary services",money(cell(18))],["19 · Outpatient services",money(cell(19))],
  ["Those two lines",money(cell(18)+cell(19))],["Worksheet C · All charges",money(a.charges)],
  ['<b class="iLoss">17 · Routine care</b>','<span class="iLoss">+ '+money(cell(17))+'</span>'],
  ["28 · Filed gross revenue",money(a.gross)]
 ]);
 const sum=key=>data.annual.reduce((s,r)=>s+r[key],0);
 by("coverage").innerHTML=list([["Medicare reports",fmt(Object.values(data.scan.counts).reduce((x,y)=>x+y))],
  ["Eligible for this check",fmt(data.scan.tested)],["Matched the pattern",fmt(data.scan.hits.length)],
  ["Published hospital-years",fmt(sum("records"))],["Linked to a Medicare period",fmt(sum("linked"))]]);
 const table=(title,headers,rows)=>'<div class="iScroll" tabindex="0" role="region" aria-label="'+title+'"><table><thead><tr>'+
  headers.map(v=>'<th scope="col">'+v+'</th>').join("")+'</tr></thead><tbody>'+rows.map(r=>'<tr><th scope="row">'+r[0]+
   '</th>'+r.slice(1).map(v=>'<td>'+v+'</td>').join("")+'</tr>').join("")+'</tbody></table></div>';
 by("evidence").innerHTML=table("Net patient revenue",["Revenue",a.year,b.year,"Change"],keys.map((k,i)=>
  [labels[i],money(trends[k].before),money(trends[k].after),pct(trends[k].pct)]));
 by("annual").innerHTML=table("Annual workbook coverage",["FY end","Rows","Linked","Four amounts equal"],
   [...data.annual.map(r=>[r.fiscal_year,fmt(r.records),fmt(r.linked),fmt(r.four_exact)]),
    ["All",fmt(sum("records")),fmt(sum("linked")),fmt(sum("four_exact"))]]);
})();
