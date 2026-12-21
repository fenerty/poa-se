"use strict";
(()=>{
 const proof=window.POA_PAYMENTS, first=window.POA_ANCILLARY;
 const d=proof.dsh, years=[d.all_three,...d.years.slice(1)];
 const urls=Object.fromEntries([...first.sources,...proof.sources].map(r=>[r.id,r.url]));
 for(const [k,p] of Object.entries({psfRule:12,fy25rule:852,rwmc:10,s10guide:128}))urls[k]+="#page="+p;
 for(const a of document.querySelectorAll("[data-ref]"))a.href=urls[a.dataset.ref];
 const by=id=>document.getElementById(id);
 const dollars=n=>"$"+fmt(n);
 const cents=n=>(n<0?"−":"")+"$"+(Math.abs(n)/100).toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:2});
 const hero=(label,amount)=>'<div class="iHero"><span>'+esc(label)+'</span><strong>'+esc(amount)+'</strong></div>';
 const dl=rows=>"<dl>"+rows.map(([k,v])=>"<div><dt>"+esc(k)+"</dt><dd>"+esc(v)+"</dd></div>").join("")+"</dl>";
 const sum=(rows,key)=>rows.reduce((n,row)=>n+row[key],0);
 const choose=(key,show)=>{
   const buttons=[...document.querySelectorAll("[data-"+key+"]")];
   function set(b){for(const a of buttons)a.setAttribute("aria-pressed",String(a===b));show(b.dataset[key])}
   for(const b of buttons)b.addEventListener("click",()=>set(b));
   set(buttons[0]);
 };
 const names={"050324":"Scripps","050775":"Temecula","050007":"Mills-Peninsula"};
 choose("test",key=>{
   const r=first.payment.records.find(v=>v.ccn==="050324"), v=r[key];
   by("walk").innerHTML=hero("Estimated uncompensated care in 2021",dollars(v.ucc))+
    dl([["Hospital costs",dollars(r.cells["C0/20200/003"][0])],["Hospital charges",dollars(v.charges)],
        ["Estimated cost per $100 charged","$"+(Number(v.ccr)*100).toFixed(2)],["Charity care",dollars(v.charity)],
        ["Qualifying bad debt",dollars(v.bad_debt)]]);
 });
 choose("year",key=>{
   const group=years.filter(y=>key==="all"||y.year===Number(key));
   const records=group.flatMap(y=>y.records), codes=[...new Set(records.map(r=>r.ccn))];
   by("pool").innerHTML=hero("Modeled increase · "+(key==="all"?"FY2025–27":"FY"+key),"+"+cents(sum(group,"delta_cents")))+
    dl(codes.map(c=>[names[c],"+"+cents(sum(records.filter(r=>r.ccn===c),"delta_cents"))]))+
    dl([["All other projections combined",cents(sum(group,"others_cents"))],["Projections checked",fmt(sum(group,"recipients"))],
        ["Other projections that fall",fmt(sum(group,"lower"))],["Other projections that rise",fmt(sum(group,"higher"))],
        ...(key==="all"?[]:[["Fixed pool",dollars(group[0].pool)]])]);
 });
 choose("rate",code=>{
   const file=proof.filings.find(r=>r.ccn===code);
   const rows=years.filter(y=>y.records.some(r=>r.ccn===code)).map(y=>{
     const r=y.records.find(v=>v.ccn===code), m=proof.psf.find(v=>v.ccn===code&&v.year===y.year);
     return '<tr><th scope="row">'+y.year+'</th><td>'+cents(r.claim_cents)+'</td><td><a href="'+esc(urls[m.source])+'">'+
       cents(m.claim_cents)+'</a></td><td>'+cents(r.joint_claim_cents)+'</td></tr>';
   });
   by("pricing").innerHTML='<div class="iScroll"><table><thead><tr><th>FY</th><th>CMS table</th><th>Rate file</th><th>Test</th></tr></thead><tbody>'+
     rows.join("")+'</tbody></table></div><p class="iSmall">Medicare provider '+code+' · Select a rate file amount to open the contractor data download.</p>'+
     dl([["FY2025 federal projection",cents(d.all_three.records.find(r=>r.ccn===code).published_cents)],
         ...file.parts.map(r=>["Report "+r.report+" · "+r.days+" days",dollars(r.prorated)]),
         ["FY2025 total on Worksheet E",dollars(file.amount)]])+
     '<p class="iSmall">'+(file.parts.length>1?"I added only the portions of the two calendar years that fall inside the federal year.":"Multiplying the published nine-decimal share by the pool explains the small difference after rounding.")+'</p>';
 });
})();
