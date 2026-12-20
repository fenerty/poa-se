"use strict";
// These reviewed data sets have separate release IDs. Never add monitor candidates to the event count.
window.renderEditionLedger = function(){
  const ledger = page === "tracker";
  const campus = window.MOC_CAMPUS, persistence = window.MOC_PERSISTENCE;
  const regional = window.MOC_GEISINGER, news = window.MOC_NEWS;
  const national = window.MOC_NATIONAL, proof = window.MOC_PROOF;
  const link = (url, text) => '<a href="' + esc(url) + '">' + esc(text) + '</a>';
  const digest = value => 'SHA-256 <code>' + esc(value) + '</code>';
  const hashes = d => Object.entries(d.inputs.files).map(([file,hash]) =>
    '<p>' + link("../"+file, file) + ' · ' + digest(hash) + '</p>').join("");
  function begin(key, record, valid){
    if(!record || !valid){
      by(key).innerHTML = "<h2>Release unavailable</h2><p>Check the files and parent releases for "+esc(key)+".</p>";
      return false;
    }
    if(ledger){
      by(key+"Release").textContent = (key === "news" ? "Local snapshot " : "Local release ") + record.id;
      if(by(key+"Manifest")){
        const base = "../data/"+key+"/"+record.id+"/";
        by(key+"Manifest").href = base+"manifest.json";
        by(key+"CSV").href = base+key+".csv";
      }
    }
    return true;
  }
  function tiles(key, records){
    by(key+"Metrics").innerHTML = records.map(([count,label]) =>
      '<div class="tile"><b>'+esc(fmt(count))+'</b><span>'+esc(label)+'</span></div>').join("");
  }
  if(begin("campus", campus, campus?.inputs.atlas === R.id && campus?.inputs.national === national?.id &&
      campus?.inputs.proof === proof?.id)){
    const {all, eligible, byType} = campus.exact;
    by("campusFinding").textContent = "Of "+fmt(all.n)+" CMS summary reports, "+fmt(all.tested)+
      " met the test criteria. "+fmt(all.reports)+" reports share four exact figures in "+fmt(all.groups)+
      " groups. Restricting the comparison to atlas-eligible hospitals leaves "+fmt(eligible.groups)+
      " groups. Requiring the same hospital type leaves "+fmt(byType.groups)+".";
    by("campusFinding").textContent+=" Historical Form 990 Schedule H listings support a common filer and period for "+campus.filings.aligned+" of "+eligible.groups+" eligible pairs. The four other links are unresolved.";
    if(ledger){
      tiles("campus",[[all.providers,"provider numbers in exact groups"],[eligible.tested,"eligible reports tested"],
        [byType.reports,"reports in same-type groups"],[campus.near.byType.groups,"same-type groups within $10"]]);
      by("campusHashes").innerHTML = '<p>Atlas '+esc(campus.inputs.atlas)+' · National '+esc(campus.inputs.national)+
        ' · Report reviews '+esc(campus.inputs.proof)+'</p>'+hashes(campus);
    }
  }
  if(begin("persistence", persistence, persistence?.inputs.national === national?.id && national?.inputs.atlas === R.id)){
    const p = persistence.periods[0];
    const partial = persistence.periods.find(x=>x.label==="FY2022");
    by("persistenceFinding").textContent = "Across "+fmt(p.pairs)+" matched periods in "+p.label+
      ", "+fmt(p.old_flagged)+" older reports triggered at least one of "+p.rules.length+" comparable checks. "+
      fmt(p.any_persistent)+" kept a signal in common and "+fmt(p.same_flags)+" kept exactly the same set.";
    if(ledger){
      tiles("persistence",[[p.changed_id,"matched periods with a different report number"],
        [p.changed_financial,"matched periods with changed figures"],[p.focus.both,"focused matches in both editions"],
        [partial.pairs,partial.label+" pairs, reported separately"]]);
      by("persistenceHashes").innerHTML = '<p>National '+esc(persistence.inputs.national)+' · DuckDB '+esc(persistence.inputs.duckdb)+
        ' · '+fmt(persistence.rows)+' comparison rows</p><p>Of '+fmt(p.clusters.old)+' older reports sharing four totals with another provider, '+
        fmt(p.clusters.same_amounts)+' retained the same peers and amounts.</p><p>Archive extract after decompression · '+
        digest(persistence.inputs.archive_screen)+'</p>'+hashes(persistence);
    }
  }
  if(begin("geisinger", regional, regional?.inputs.atlas === R.id && regional?.inputs.watch === window.MOC_WATCH?.id)){
    const events = regional.events;
    const original = window.MOC_WATCH.events.length;
    const n = key => events.filter(x => x.scope === key).length;
    by("geisingerFinding").textContent = "The original register of "+original+" notices omitted Geisinger. A separate review links "+
      events.length+" public records to "+new Set(events.map(e=>e.ccn)).size+" Medicare provider numbers. "+
      n("system")+" concern the health system, "+n("regional")+" document regional oversight and "+
      n("hospital")+" concern individual hospitals. The timeline now covers "+(original+events.length)+" records. The study population stays unchanged.";
    if(ledger){
      const observed = events.filter(x=>x.event_type==="role_observation").length;
      tiles("geisinger",[[events.filter(x=>x.date_basis==="scheduled").length,"scheduled appointment dates"],
        [events.filter(x=>x.date_basis==="affiliation").length,"dated transaction"],
        [events.filter(x=>!x.effective).length-observed,"appointments without a start day"],[observed,"regional roles observed"]]);
      by("geisingerHashes").innerHTML = '<p>Atlas '+esc(regional.inputs.atlas)+' · Original register '+esc(regional.inputs.watch)+
        ' · Pages checked '+esc(regional.checked)+'</p>'+hashes(regional);
      by("geisingerSources").innerHTML = events.map(e=>{
        const timing = e.date_basis==="scheduled" ? "Scheduled "+e.effective :
          e.date_basis==="affiliation" ? "Closed "+e.effective :
          e.event_type==="role_observation" ? "Role observed" : "Start day unknown";
        const anchors = e.cms_records.map(r=>link("history.html?ccn="+r.ccn+"#report-"+r.year+"-"+r.record,
          r.name+" · "+r.ccn+" · FY "+r.year+" · row "+r.record)).join("<br>");
        return block("source-"+e.id,esc(e.publication_date+" · "+e.role),
          '<p>'+esc(e.publisher)+' · '+link(e.url,e.title+" ↗")+'</p><p>'+esc(e.locator)+'</p><p>'+esc(timing)+
          ' · Checked '+esc(e.checked)+'</p><p>'+anchors+'</p>'+
          (e.reporting?'<p>'+link(e.reporting.url,e.reporting.publisher+" · "+e.reporting.published+" ↗")+" · "+esc(e.reporting.locator)+"</p>":"")+
          link("events.html?event="+e.id,"Read the decision"));
      }).join("");
    }
  }
  if(begin("news", news, true)){
    by("newsFinding").textContent = "A local scan of "+news.sources.length+" publisher directories found "+fmt(news.urls)+
      " dated paths. "+news.leads.length+" leads reached review. None enter the leadership timeline automatically.";
    if(ledger){
      tiles("news",[[news.parsed,"articles parsed automatically"],[news.manual,"articles read manually"],
        [news.leads.filter(l=>l.scope==="Hospital").length,"hospital leads"],[news.bytes,"response bytes"]]);
      const receipt = s => s.sha256 ? '<p>Captured '+esc(s.captured_at)+' · '+fmt(s.bytes)+' response bytes<br>'+
        digest(s.sha256)+'</p>' : '<p>Manual check '+esc(s.checked||"date unavailable")+' · No article checksum.</p>';
      by("newsEntries").innerHTML = news.sources.map((s,i)=>block("news-directory-"+i,
        esc(s.publisher)+" · "+fmt(s.links)+" dated paths",link(s.url,"Publisher sitemap ↗")+receipt(s))).join("")+
        news.leads.map(s=>block("news-lead-"+s.id,esc(s.organization+" · "+s.role+" · "+s.method),
        '<p>'+link(s.url,s.publisher+" ↗")+' · '+esc(s.locator||"URL only")+'</p><p>Published '+
        esc(s.published||"date unknown")+' · Effective '+esc(s.effective||"date unknown")+' · First seen '+esc(s.first_seen)+
        '</p>'+receipt(s)+link("news.html?lead="+s.id,"Review the lead"))).join("");
      const overlap = news.leads.filter(s=>regional?.events.some(e=>s.url===e.url)).length;
      by("newsNotes").innerHTML = '<p>Checked '+esc(news.checked_at)+' · '+esc(news.seconds)+' seconds · Manual readings '+
        digest(news.notes_sha256)+'</p><p>'+fmt(overlap)+' leads share a source URL with the separate Geisinger register. Count each decision once.</p>';
    }
  }
};
