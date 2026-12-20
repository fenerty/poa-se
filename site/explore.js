"use strict";
const latest=window.MOC_PANEL;
const cohort=latest.events.filter(e=>e.values.margin).sort((a,b)=>a.values.margin.change-b.values.margin.change);
const fixed=n=>(n>0?"+":n<0?"−":"")+Math.abs(n).toFixed(2);
function drawSummary(){
 const exclude=by("hideExtreme").checked;
 const rows=cohort.filter(e=>!exclude||e.oid!==latest.results.margin.influence.oid);
 const values=rows.map(e=>e.values.margin.change);
 const avg=sum(values)/values.length;
 const bars=rows.map(e=>{
   const r=e.values.margin.change;
   return '<span style="height:'+Math.max(.35,Math.abs(r)/130*100)+'%;'+(r<0?'top:73%;background:#da4b20':'bottom:27%')+'" title="'+esc(e.hospital+" · "+fixed(r))+'"></span>';
 }).join("");
 by("mini").innerHTML='<div class="minigraph" role="img" aria-label="'+esc(rows.length+' hospitals. Changes from '+fixed(values[0])+' to '+fixed(values.at(-1))+' percentage points.')+'"><div class="miniaxis"><b>+90</b><b>0</b><b>−30</b></div><div class="minibars">'+bars+'</div></div>';
 by("miniMean").innerHTML='<strong>'+fixed(avg)+' pp</strong> mean · '+rows.length+' hospitals';
}
by("hideExtreme").onchange=drawSummary;
drawSummary();
