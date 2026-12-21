"use strict";
window.MOC_ROWS={};
const regions=Object.fromEntries(MOC_STATES.map(s=>[s.properties.postal,s.properties.name]));
regions.US="United States";
const options=[...MOC_STATES].sort((a,b)=>a.properties.name.localeCompare(b.properties.name));
for(const {properties:p} of options)by("area").add(new Option(p.name,p.postal));
const yearInput=by("year"), labels=["","patient services","overall net income"];
let year=R.years.includes(+url.get("year"))?+url.get("year"):last;
let area=Object.hasOwn(regions,url.get("state"))?url.get("state"):"US";
let kind=url.get("type")==="CAH"?"CAH":"STH", measure=url.get("loss")==="net"?2:1;
let cursor=0,playing=null,waiting=null;
by("type").value=kind;
by("area").value=area;
by("search").value=url.get("q")||"";
if(url.get("show")==="out")by("show").value="out";
by("period").textContent="CMS FY "+first+"–"+last;
yearInput.min=first;
yearInput.max=last;
const palette=["#e5ebff","#bbcaff","#829efc","#4063cf","#284388","#dcdee7"];
by("legend").innerHTML=["<20%","20–<40%","40–<60%","60–<80%","80–100%","No data"].map((b,i)=>
  '<span><i style="background:'+palette[i]+'"></i>'+b+'</span>').join("");
by("ticks").innerHTML=R.years.map(y=>'<button aria-label="Select '+y+'" data-year="'+y+'">'+y+'</button>').join("");
const stats=(y,s)=>R.series[kind][y][s];
const share=(y,s)=>stats(y,s)[measure]/stats(y,s)[0];
const money=v=>v==null?"—":(v<0?"−$":"$")+fmt(Math.abs(v));
const types={STH:"Short-term",CAH:"Critical access"};
function syncURL(){
  const p=new URLSearchParams({year,state:area,type:kind,loss:measure===1?"service":"net"});
  if(by("search").value)p.set("q",by("search").value);
  // file: on some browsers does not allow changing the query via history.
  try{history.replaceState(null,"","?"+p+location.hash)}catch{}
}
function changeYear(y){
  year=y;
  paint();
}
function stop(){
  clearInterval(playing);playing=null;
  by("play").textContent="▶";
  by("play").setAttribute("aria-label","Play annual changes");
}
function selectRegion(s){
  stop(); area=s; by("area").value=s; paint();
}
by("play").onclick=()=>{
  if(playing){stop();return}
  by("play").textContent="Ⅱ";by("play").setAttribute("aria-label","Pause annual changes");
  if(year===last) changeYear(first);
  playing=setInterval(()=>{changeYear(year+1);if(year===last)stop()},1300);
};
yearInput.oninput=()=>{stop();changeYear(+yearInput.value)};
by("ticks").onclick=e=>{if(e.target.dataset.year){stop();changeYear(+e.target.dataset.year)}};
by("area").onchange=e=>selectRegion(e.target.value);
by("type").onchange=e=>{stop();kind=e.target.value;paint()};
by("service").onclick=()=>{stop();measure=1;paint()};
by("net").onclick=()=>{stop();measure=2;paint()};
by("reset").onclick=()=>{
  kind=by("type").value="STH";measure=1;year=last;
  by("search").value="";by("show").value="all";by("sort").value="name";selectRegion("US");
};
function plot(){
  const x=y=>35+(y-first)*286/(last-first),yAxis=r=>121-r*109;
  let chart='<svg viewBox="0 0 340 150" role="img" aria-label="Loss share over time. Select a year below the map to inspect its rate.">';
  for(const t of [0,0.5,1]){
    chart+='<path stroke="#d3daf0" d="M35 '+yAxis(t)+'H323"/><text x="0" y="'+(yAxis(t)+4)+'">'+100*t+'%</text>';
  }
  for(const place of area==="US"?["US"]:["US",area]){
    let line="",dots="",pen=false;
    for(const y of R.years){
      const r=share(y,place);
      if(!Number.isFinite(r)){pen=false;continue}
      const a=x(y),b=yAxis(r);
      line+=(pen?" L":"M")+a+" "+b;pen=true;
      if(place===area) dots+='<circle data-year="'+y+'" cx="'+a+'" cy="'+b+'" r="'+(y===year?5:2.6)+'" fill="'+(y===year?"#da4b20":"#214cce")+'"><title>'+y+' · '+percent(r)+'</title></circle>';
    }
    chart+='<path fill="none" d="'+line+'" '+(place===area?'stroke="#214cce" stroke-width="2.5"':'stroke="#7684a4" stroke-dasharray="4,3" stroke-width="1.8"')+'/>'+dots;
  }
  for(const y of [first,first+4,last-4,last])chart+='<text text-anchor="middle" x="'+x(y)+'" y="141">'+y+'</text>';
  by("history").innerHTML=chart+'</svg>';
  by("compare").textContent=area==="US"?"":"╌ US "+percent(share(year,"US"));
}
by("history").onclick=e=>{if(e.target.dataset.year){stop();changeYear(+e.target.dataset.year)}};
function paint(){
  yearInput.value=year;
  by("current").textContent=year;
  for(const el of by("ticks").children)el.setAttribute("aria-current",String(+el.dataset.year===year));
  for(const id of ["service","net"])by(id).setAttribute("aria-pressed",String((measure===1)===(id==="service")));
  by("mapTitle").textContent=measure===1?"Share with a loss on patient services":"Share with an overall net loss";
  by("scope").textContent=regions[area]+"  /  FY "+year;
  const v=stats(year,area),r=share(year,area),diff=(r-share(first,area))*100;
  by("rate").textContent=percent(r);
  by("delta").textContent=year===first||!Number.isFinite(diff)?"":(diff>0?"+":"")+diff.toFixed(1)+" pts vs. "+first;
  by("numerator").textContent=v[0]?fmt(v[measure])+" of "+fmt(v[0])+(v[0]===1?" hospital":" hospitals")+(measure===1?" reported a loss on patient services.":" reported a net loss."):"No eligible reports in this group.";
  by("insight").innerHTML=v[1]?'<strong>'+fmt(v[3])+' of '+fmt(v[1])+'</strong> hospitals with losses on patient services still reported positive net income.':v[0]?"No patient-service losses reported.":"Choose a different year, state or group.";
  const values=Object.fromEntries(Object.keys(regions).map(s=>[s,{rate:share(year,s),n:stats(year,s)[0],count:stats(year,s)[measure]}]));
  renderMap(by("map"),{values,selected:area==="US"?null:area,onSelect:s=>selectRegion(s===area?"US":s)});
  plot();syncURL();
  by("listingScope").textContent=regions[area]+"  /  "+types[kind]+"  /  FY "+year;
  by("edition").href="tracker.html#fy"+year;
  cursor=0;loadYear();
}
const key=y=>R.id+"-"+y;
function loadYear(){
  const y=year;
  clearTimeout(waiting);
  if(MOC_ROWS[key(y)]){list();return}
  by("found").textContent="Loading FY "+y+"…";
  by("reports").replaceChildren();by("range").textContent="";
  by("prev").disabled=by("next").disabled=true;
  waiting=setTimeout(()=>{
    const file=document.createElement("script");
    file.src="data/"+R.id+"/"+y+".js";
    file.onerror=()=>{if(year===y)by("found").textContent="Report file unavailable. Verify the release in Sources & checks."};
    file.onload=()=>{if(year===y)list()};
    document.head.append(file);
  },110);
}
function list(){
  const rows=MOC_ROWS[key(year)];
  if(!rows)return;
  const query=by("search").value.trim().toLowerCase(), filter=by("show").value,order=by("sort").value,per=8;
  const amount=measure===1?9:10;
  const filtered=rows.filter(t=>{
    if(t[4]!==kind||area!=="US"&&t[3]!==area||!Object.hasOwn(regions,t[3]))return false;
    if(filter==="out"?t[13]==="Included":t[13]!=="Included")return false;
    if(filter==="loss"&&!(t[amount]<0)||filter==="flip"&&!(t[9]<0&&t[10]>0))return false;
    return !query||t.slice(0,4).join(" ").toLowerCase().includes(query);
  });
  if(order==="name")filtered.sort((a,b)=>String(a[1]).localeCompare(String(b[1])));
  else filtered.sort((a,b)=>a[amount]==null?(b[amount]==null?0:1):b[amount]==null?-1:(order==="most"?1:-1)*(a[amount]-b[amount]));
  const total=filtered.length;
  by("found").textContent=fmt(total)+" matching "+(total===1?"report":"reports");
  by("range").textContent=total?(cursor+1)+"–"+Math.min(total,cursor+per)+" of "+fmt(total):"";
  by("prev").disabled=!cursor;by("next").disabled=cursor+per>=total;
  by("prev").onclick=()=>{cursor-=per;list()};by("next").onclick=()=>{cursor+=per;list()};
  const source=R.editions.find(e=>e.year===year);
  const body=filtered.slice(cursor,cursor+per).map(t=>{
    const [ccn,name,city,st,,a,b,rev,exp,service,net,id,record,reason]=t;
    const investigation=({"742827":"signals.html","627251":"integrity.html?ccn=121300","664093":"integrity.html?ccn=370057","820416":"integrity.html?ccn=670102","828782":"integrity.html?ccn=670102"})[id];
    return '<details><summary class="account"><span><b>'+esc(name||ccn)+'</b>'+(investigation?'<small class="loss">Financial integrity review ↘</small>':'')+'<small>'+esc(city)+', '+esc(st)+' · CCN '+esc(ccn)+'</small></span>'+
      '<span class="'+(service<0?"loss":"")+'"><small>Patient services</small>'+money(service)+'</span><span class="'+(net<0?"loss":"")+'"><small>Net income</small>'+money(net)+'</span></summary>'+
      '<div class="receipt"><b>'+esc(reason)+'</b> · '+esc(a)+' to '+esc(b)+'<p>Net patient revenue '+money(rev)+' &nbsp; − &nbsp; operating expense '+money(exp)+' &nbsp; = &nbsp; patient service income '+money(service)+'</p>'+
      '<a href="'+esc(source.url)+'">CMS FY '+year+' CSV ↗</a> · Data record '+fmt(record)+' after header · Report '+esc(id)+' · <a href="tracker.html#fy'+year+'">Source hash</a>'+
      '<p><a href="history.html?ccn='+encodeURIComponent(ccn)+'#report-'+year+'-'+record+'">Trace ownership and names ↗</a> · <a href="profile.html?ccn='+encodeURIComponent(ccn)+'&report='+encodeURIComponent(id)+'">Check the financial profile ↗</a></p>'+
      (investigation?'<p><a href="'+investigation+'"><b>Investigate the line 27 entry →</b></a> · Original amounts shown</p>':'')+
      (year===2024?'<p><a href="mission.html?ccn='+esc(ccn)+'">Check for matching Form 990 filings ↗</a></p>':'')+'</div></details>';
  }).join("");
  by("reports").innerHTML=body||'<p class="receipt">No reports match this selection. Try a different location, year or search.</p>';
}
by("search").oninput=()=>{cursor=0;syncURL();list()};
for(const id of ["show","sort"])by(id).onchange=()=>{cursor=0;list()};
paint();
