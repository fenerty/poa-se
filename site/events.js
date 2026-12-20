"use strict";
(() => {
  const watch = window.MOC_WATCH;
  const message = by("eventMessage");
  function notice(text) {
    message.textContent = text;
    message.hidden = !text;
  }
  if (!watch?.events?.length || watch.inputs.atlas !== R.id) {
    notice("The leadership register and the financial release could not be matched. Open the evidence and chronology below.");
    return;
  }

  const geisinger = window.MOC_GEISINGER;
  const available = geisinger?.inputs?.atlas === R.id && geisinger.inputs.watch === watch.id;
  const extra = available ? geisinger.events : [];
  const events = [...watch.events, ...extra];
  by("geisingerLinks").hidden = !available;
  if (available) by("geisingerRegister").textContent = "All " + extra.length + " Geisinger records →";
  const kind = {
    ceo_transition: "CEO appointment", interim: "Interim appointment",
    confirmation: "Interim to permanent", announcement: "Appointment notice",
    affiliation: "Affiliation", role_expansion: "Expanded duties",
    president_transition: "New president", regional_transition: "Market leadership",
    role_observation: "Role observed"
  };
  const scope = {
    hospital: "One hospital", multi_hospital: "Multiple hospitals",
    regional: "Market or region", system: "Health system"
  };
  const basis = {
    appointment: "Effective", immediate: "Effective immediately",
    agreement: "Agreement effective", affiliation: "Affiliation effective",
    undated: "Published", scheduled: "Scheduled"
  };
  const hospitals = new Map();
  const timeline = by("eventTimeline");
  const choice = by("eventHospital");
  const search = by("registerSearch");
  const scopeChoice = by("registerScope");
  const day = iso => Date.parse(iso + "T00:00:00Z") / 86400000;
  const formatDate = new Intl.DateTimeFormat("en-US", {
    year: "numeric", month: "short", day: "numeric", timeZone: "UTC"
  });
  const date = iso => formatDate.format(day(iso) * 86400000);
  const when = e => e.effective || e.publication_date;
  const path = e => "?ccn=" + encodeURIComponent(e.ccn) + "&event=" + encodeURIComponent(e.id);
  const label = e => e.event_type === "role_observation" ? "Role observed" : basis[e.date_basis];
  const reportPath = (ccn, year, record) =>
    "history.html?ccn=" + encodeURIComponent(ccn) + "#report-" + year + "-" + record;
  const source = (href, label) => '<a href="' + esc(href) +
    '" target="_blank" rel="noopener noreferrer">' + esc(label) + ' ↗</a>';

  const sorted = [...events].sort((a,b) => when(a).localeCompare(when(b)));
  for (const e of sorted) {
    if (!hospitals.has(e.ccn)) hospitals.set(e.ccn, []);
    hospitals.get(e.ccn).push(e);
  }
  for (const [ccn, rows] of [...hospitals].sort((a,b) => a[1][0].hospital.localeCompare(b[1][0].hospital))) {
    choice.add(new Option(rows[0].hospital + " · " + ccn, ccn));
  }

  // Only CMS reporting intervals determine the blue lengths. The marker is the stated day.
  function intervals(e) {
    if (e.periods.length !== 2) return "";
    const start = day(e.periods[0].first);
    const span = day(e.periods[1].last) + 1 - start;
    const pct = days => (100 * days / span).toFixed(3) + "%";
    const bars = e.periods.map(p => '<i style="left:' + pct(day(p.first) - start) +
      ';width:' + pct(day(p.last) + 1 - day(p.first)) + '"></i>').join("");
    return '<p>Blue spans show report periods. The red mark shows the ' +
      (e.date_basis === "scheduled" ? "scheduled" : "effective") + ' date.</p>' +
      '<div class="report-span" aria-hidden="true">' + bars + '<b style="left:' +
      pct(day(e.effective) - start) + '"></b></div>';
  }
  function financials(e) {
    if (e.event_type === "role_observation") return '<div class="nearby"><h4>Role observed on publication</h4>' +
      '<p>Without a dated change there is no boundary for comparing hospital reports.</p></div>';
    if (!e.effective) return '<div class="nearby"><h4>No exact effective date</h4>' +
      '<p>The publication date places this notice on the timeline. We leave the financial comparison empty.</p></div>';
    const values = ["before", "after"].map(side => {
      const p = e.periods.find(row => row.side === side);
      const label = side === "before" ? "Before" : "After";
      const value = p ? '<strong>' + p.margin.toFixed(2).replace("-", "−") + '%</strong>' +
        '<small>' + date(p.first) + ' – ' + date(p.last) + '</small>' +
        '<a href="' + reportPath(e.ccn, p.file_year, p.record) + '">Report ' + esc(p.report) + '</a>' :
        '<p class="missing">No eligible report within 366 days.</p>';
      return '<div data-side="' + side + '"><small>' + label + '</small>' + value + '</div>';
    }).join("");
    const explanation = e.id === "llu-interim-2014" ?
      'The handoff fell inside the 2014 report. We skip that year, including its <a href="signals.html">unusual margin</a>.' :
      'We skip any report containing the stated day. These figures describe the hospital, and cannot isolate the effect of a decision.';
    return '<div class="nearby"><h4>Patient-service margin · CCN ' + e.ccn + '</h4>' +
      intervals(e) + '<div class="event-periods">' + values + '</div><p>' + explanation + '</p></div>';
  }
  function references(e) {
    const dates = [];
    if (e.announcement_date && e.announcement_date !== e.publication_date)
      dates.push("Announced " + date(e.announcement_date));
    if (e.effective && e.publication_date) dates.push("Published " + date(e.publication_date));
    dates.push("Checked " + date(e.checked));
    const links = e.cms_records.map(r => '<a href="' + reportPath(r.ccn, r.year, r.record) +
      '">' + esc(r.name) + '</a> · ' + r.ccn + ' · ' + r.year + ' record ' + r.record);
    const extra = e.support_url ? ' · ' + source(e.support_url,
      e.id === "llu-interim-2014" ? "Earlier announcement" : "System membership") : "";
    const locator = e.locator ? '<small>' + esc(e.publisher) + ' · ' + esc(e.locator) + '</small>' : '';
    const paired = {
      "geisinger-interim-2018": ["geisinger-ceo-2019","Read the later account of interim service"],
      "geisinger-ceo-2019": ["geisinger-interim-2018","Check the original interim announcement"],
      "geisinger-president-2024": ["geisinger-risant-2024","Compare the transaction date"],
      "geisinger-risant-2024": ["geisinger-president-2024","Compare the planned succession"],
      "geisinger-central-2024": ["geisinger-operations-2025","Follow the later system COO announcement"],
      "geisinger-operations-2025": ["geisinger-central-2024","See earlier regional responsibilities"]
    }[e.id];
    const other = paired ? '<p><a href="?event='+paired[0]+'#explorer">'+paired[1]+' →</a></p>' : '';
    const reporting=e.reporting?'<p>'+source(e.reporting.url,e.reporting.publisher+' · '+date(e.reporting.published))+
      '<br>'+esc(e.reporting.locator)+'</p>':'';
    return '<div class="citation">' + source(e.url,e.title) + extra + locator + '<small>' +
      dates.join(" · ") + '</small>' + reporting + other + '</div>' +
      '<details class="checked"><summary>Hospital identifiers and source records</summary>' +
      '<p class="small">Only the first hospital can supply financial comparisons. Other listed hospitals provide context.</p>' +
      links.map(link => '<p class="small">' + link + '</p>').join("") + '</details>';
  }
  function showRecord(e, updateURL) {
    const context = by("eventScope");
    context.hidden = e.scope === "hospital";
    context.textContent = "This record covers more than one hospital. The provider number identifies the local financial records.";
    for (const b of timeline.querySelectorAll("[data-event]")) {
      b.setAttribute("aria-pressed", String(b.dataset.event === e.id));
    }
    by("eventRecord").innerHTML = '<p class="eyebrow">' + scope[e.scope] + ' &nbsp; / &nbsp; ' +
      kind[e.event_type] + '</p><h3>' + esc(e.role) + '</h3><p class="event-date">' +
      label(e) + ' ' + date(when(e)) + '</p><p>' + esc(e.detail) +
      '</p>' + financials(e) + references(e);
    if (updateURL) {
      try { history.replaceState(null, "", path(e)); } catch { /* Some local file viewers disable URL updates. */ }
    }
  }
  function selectHospital(ccn, id, updateURL = true) {
    notice("");
    const related = events.find(e => e.related_ccns.includes(ccn));
    if (!hospitals.has(ccn)) {
      if (related) {
        notice("CCN " + ccn + " appears in a notice for " + related.hospital +
          ". The financial reports belong to " + related.hospital + ".");
        ccn = related.ccn;
        id = related.id;
      } else {
        notice("No notice was found for that provider number. Showing Loma Linda University Medical Center.");
        ccn = "050327";
      }
    }
    const rows = hospitals.get(ccn);
    const selected = rows.find(e => e.id === id) || rows.find(e => e.effective) || rows[0];
    choice.value = ccn;
    const primary = selected.cms_records[0];
    by("eventLocation").textContent = primary.city + ", " + primary.state + " · CCN " + ccn;
    by("eventName").textContent = selected.hospital;
    by("eventHistory").href = "history.html?ccn=" + encodeURIComponent(ccn);
    const filing = by("filingSignal");
    filing.hidden = !selected.reporting_year;
    filing.innerHTML = selected.reporting_year ?
      '<b>' + selected.reporting_year + '</b> · First shared pay record in the <a href="transitions.html#cases">filing review</a>' : "";
    timeline.innerHTML = rows.map(e => '<button type="button" data-event="' + esc(e.id) +
      '" aria-controls="eventRecord" class="' + (e.effective ? "" : "notice-only") + '"><small>' +
      date(when(e)) + (e.effective ? "" : " · Notice") + '</small><span>' + esc(e.role) + '</span></button>').join("");
    by("eventLegend").textContent = rows.some(e => !e.effective) ?
      "Open circles mark publication dates when no exact start is given." :
      rows.length === 1 ? "One dated record for this hospital." : "Choose a date to inspect the source.";
    showRecord(selected, updateURL);
  }
  timeline.addEventListener("click", event => {
    const b = event.target.closest("[data-event]");
    if (!b) return;
    showRecord(events.find(e => e.id === b.dataset.event), true);
  });
  choice.onchange = () => selectHospital(choice.value);

  const normalize = s => s.toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
  const searchIndex = sorted.map(e => [e, normalize([
    e.hospital, e.role, kind[e.event_type], scope[e.scope], e.detail, when(e), e.title, e.publisher, e.publication_date,
    ...e.cms_records.flatMap(r => [r.name, r.city, r.state, r.ccn])
  ].join(" "))]);
  function register() {
    const terms = normalize(search.value).split(" ").filter(Boolean);
    const hits = searchIndex.filter(([e, text]) => (!scopeChoice.value || e.scope === scopeChoice.value)
      && terms.every(term => text.includes(term)));
    by("registerCount").textContent = hits.length + " of " + events.length + " notices";
    by("registerReset").hidden = !(search.value || scopeChoice.value);
    by("registerList").innerHTML = hits.map(([e]) =>
      '<a data-open="' + esc(e.id) + '" href="' + esc(path(e)) + '#explorer"><span>' +
      date(when(e)) + '<small>' + label(e) +
      '</small></span><span><strong>' + esc(e.hospital) + '</strong><small>' + e.cms_records[0].state +
      ' · ' + e.ccn + '</small></span><span>' + esc(e.role) + '<small>' + scope[e.scope] +
      '</small></span><i aria-hidden="true">↑</i></a>').join("") ||
      '<p>No matching notices. Try a shorter search or clear the filters.</p>';
  }
  search.oninput = scopeChoice.onchange = register;
  by("registerReset").onclick = () => {
    search.value = scopeChoice.value = "";
    register();
    search.focus();
  };
  by("registerList").onclick = event => {
    const a = event.target.closest("[data-open]");
    if (!a || event.ctrlKey || event.shiftKey || event.altKey || event.metaKey || event.button !== 0) return;
    event.preventDefault();
    const e = events.find(row => row.id === a.dataset.open);
    selectHospital(e.ccn, e.id);
    choice.focus({preventScroll:true});
    by("explorer").scrollIntoView({block:"start"});
  };
  const positions = events.filter(e => ["appointment", "immediate", "scheduled"].includes(e.date_basis)).length;
  const agreements = events.filter(e => ["agreement", "affiliation"].includes(e.date_basis)).length;
  const observations = events.filter(e => e.event_type === "role_observation").length;
  by("eventCoverage").textContent = "Across " + hospitals.size + " selected hospitals, " + positions +
    " notices give a stated start date for a role and " + agreements + " date an agreement or affiliation. " +
    (events.length - positions - agreements - observations) + " appointments lack an exact start date. " +
    observations + " additional notices describe roles already in place.";
  const initial = url.get("event");
  search.value = url.get("q") || "";
  const requested = initial || (!url.has("ccn") && normalize(search.value) === "geisinger" ? "geisinger-risant-2024" : "");
  const ccn = url.get("ccn") || events.find(e => e.id === requested)?.ccn || "050327";
  selectHospital(ccn, requested, false);
  if (!available) notice("Geisinger records are unavailable for this release. Showing the original leadership register.");
  register();
  by("explorer").hidden = by("register").hidden = false;
})();
