/* One controller, two independent documents. Reuse the same catalog worker
 * across slides. A layout change only changes visibility, so scroll state,
 * selections, edits, and results survive expanding and restoring a pane. */
(() => {
  "use strict";
  const get = id => document.getElementById(id);
  const left = get("storyFrame"), right = get("catalogFrame");
  // Each document has its own HTTP cache entry. Carry the controller's
  // revision through every pane and return link, even on a direct visit
  // to paired.html. Keep the warehouse manifest and Parquet URLs stable.
  const uiRevision = new URL(document.currentScript.src).searchParams.get("v");
  function presentationURL(path) {
    const url = new URL(path,document.baseURI);
    url.searchParams.set("v",uiRevision);
    return url.href;
  }
  for (const link of document.querySelectorAll("header a[href^='financial.html']")) {
    link.href = presentationURL(link.href);
  }
  const narrow = matchMedia("(max-width:1099px)");
  const offline = location.protocol==="file:";
  const embedded = window!==parent && new URLSearchParams(location.search).get("embed")==="1";
  const send = (frame,message)=>frame.contentWindow.postMessage(message,offline ? "*" : location.origin);
  const notify = data=>{ if (embedded) parent.postMessage(data,offline ? "*" : location.origin); };
  let expected, studyResume, intro=true;
  // Keep the desktop layout and last mobile tab independent of chapter navigation.
  let desktopMode = "both", mobileTab = "story", slide, route, sent, loaded = false;
  const modes = document.querySelectorAll("[data-mode]");
  const picker = get("chapters");
  const topics = document.querySelectorAll("[data-topic]");
  const studies = document.querySelector('[data-topic="claims.research"]');
  const claimsStudies = ["research","bayonne","income","checks"];
  const first = ()=>embedded && slide?.family==="financial" && slide.step==="dashboard";
  // Only the first automatic dashboard selection opens Jobs. Explicit
  // metric clicks always go straight to their own SQL, even on a cold phone.
  let firstEvidence = true, explicit = false;
  const showIntro = visible=>notify({type:"poa:intro",visible});
  if (embedded) {
    document.body.classList.add("embedded");
    document.querySelector(".home").target="_top";
  }
  function syncTheme() {
    const message = {type:"poa:theme",theme:document.documentElement.dataset.theme};
    send(left,message);
    if (loaded) send(right,message);
  }
  new MutationObserver(syncTheme).observe(document.documentElement,{attributes:true,attributeFilter:["data-theme"]});
  function refresh() {
    const mode = narrow.matches ? mobileTab : desktopMode;
    document.body.dataset.mode = mode;
    notify({type:"poa:mode",mode,pane:mode});
    get("reading").hidden = mode==="sql";
    right.hidden = mode==="story";
    for (const tab of modes) tab.setAttribute("aria-pressed",String(tab.dataset.mode===mode));
    const label = mode==="story" ? "Restore both views" : "Expand analytics";
    get("expandStory").title = label;
    get("expandStory").setAttribute("aria-label",label);
    // The editor's iframe can be phone-sized even on a wide desktop.
    if (loaded) send(right,{type:"poa:expanded",expanded:mode==="sql",canExpand:!narrow.matches});
    if (!slide) return;
    // Defer the first query until Engineering is visible. Returning to an
    // unchanged selection must not overwrite a draft or reset the editor.
    if (loaded && !right.hidden && route && route!==sent) {
      sent = route;
      const pick = new URLSearchParams(route);
      if (firstEvidence && !explicit && first() && pick.get("metric")==="pooled_margin" &&
          pick.get("region")==="ME" && pick.get("year")==="2022" && pick.get("kind")==="STH")
        pick.set("panel","job");
      firstEvidence = false;
      send(right,{type:"poa:evidence",route:pick.toString(),expected});
    }
    picker.value = slide.family+"."+slide.step;
    picker.disabled = false;
    // A financial source can belong to the same investigation sequence as
    // the Medicare replay. Use the chapter group, not the document name.
    const group = picker.selectedOptions[0].parentElement;
    const topic = group.firstElementChild.value;
    studies.textContent = topic===studies.dataset.topic && picker.value!==topic ? group.label : "Study replay";
    for (const tab of topics) {
      if (tab.dataset.topic===topic) tab.setAttribute("aria-current","true");
      else tab.removeAttribute("aria-current");
    }
    const prefix = narrow.matches || mode==="sql" ? group.dataset.section : "";
    const status = get("status");
    if (prefix) {
      const context=document.createElement("span");
      context.textContent=prefix;
      status.replaceChildren(context,slide.number);
    } else status.textContent=slide.number;
    get("next").textContent = slide.next+" →";
    get("back").textContent = first() && !intro ? "← Intro" : "← Back";
    get("back").disabled = first() && intro;
    get("next").disabled = false;
  }
  function choose(value) {
    if (narrow.matches) {
      if (value==="both" || value===mobileTab) return;
      mobileTab=value;
      if (value==="sql") showIntro(false);
    } else {
      desktopMode=value;
      if (value!=="both") showIntro(false);
    }
    refresh();
  }
  for (const tab of modes) tab.onclick = ()=>choose(tab.dataset.mode);
  get("expandStory").onclick = ()=>choose(desktopMode==="story" ? "both" : "story");
  narrow.addEventListener("change",()=>{
    if (narrow.matches && desktopMode!=="both") mobileTab=desktopMode;
    refresh();
  });
  function move(direction) {
    if (first() && direction==="back") return showIntro(true);
    showIntro(false);
    send(left,{type:"poa:navigate",direction});
  }
  get("next").onclick = ()=>move("next");
  get("back").onclick = ()=>move("back");
  // Use the existing hash renderer within each story to preserve its filters.
  // Cross-briefing jumps replace only the story, never the SQL session.
  function jump() {
    if (!slide || !picker.selectedOptions.length) return;
    const [family,step] = picker.value.split(".");
    showIntro(false);
    if (family===slide.family) return send(left,{type:"poa:chapter",step});
    // A jump from the picker bypasses the study's Next link. Supply the
    // same selection token whichever investigation the visitor picks.
    const claims=family==="claims";
    const target=new URL(claims ? "claims.html" : "financial.html",document.baseURI);
    target.searchParams.set("paired","1");
    if (claims) target.searchParams.set("from","further");
    if (studyResume) {
      target.searchParams.set(claims ? "resume" : "studyResume",studyResume);
    }
    target.hash=step;
    left.src=presentationURL(target);
  }
  picker.onchange=jump;
  for (const tab of topics) tab.onclick=()=>{
    picker.value=tab.dataset.topic;
    jump();
  };

  // Reading help preserves the layout. Only reveal the editor when the
  // visitor explicitly requests a table's lineage or the Maine test.
  const stack = embedded ? null : createStackGuide(openStackPanel);
  function revealEvidence() {
    if (narrow.matches) {
      mobileTab="sql";
      showIntro(false);
    } else if (desktopMode==="story") desktopMode="both";
    refresh();
  }
  function openStackPanel(action) {
    if (!loaded || !["lineage","dbt"].includes(action)) return;
    revealEvidence();
    send(right,{type:"poa:stack-action",action});
  }

  // Limit messages to these two specific windows, including the ZIP's
  // opaque file origins. No frame may supply a navigation destination.
  window.addEventListener("message",({source,origin,data})=>{
    if (origin!==(offline ? "null" : location.origin) || !data) return;
    if (embedded && source===parent) {
      if (data.type==="poa:home-state" && ["dark","light"].includes(data.theme)) {
        intro=data.intro===true;
        document.documentElement.dataset.theme=data.theme;
        refresh();
      }
      if (data.type==="poa:layout" && ["story","both","sql"].includes(data.mode)) choose(data.mode);
      if (data.type==="poa:stack-action") openStackPanel(data.action);
      return;
    }
    if (source===right.contentWindow) {
      if (data.type==="poa:stack-open") {
        if (embedded) notify({type:"poa:stack-open"});
        else stack.open();
      }
      if (data.type==="poa:catalog-ready") {
        loaded=true;
        sent=null;
        syncTheme();
        refresh();
        if (embedded) notify({type:"poa:stack-ready"});
        else stack.ready();
      }
      if (data.type==="poa:expand" && !narrow.matches) choose(desktopMode==="sql" ? "both" : "sql");
      return;
    }
    if (source!==left.contentWindow) return;
    if (data.type==="poa:home") {
      if (!embedded) return location.assign(presentationURL("financial.html#start"));
      mobileTab="story";
      studyResume=null;
      showIntro(true);
      desktopMode="both";
      refresh();
      left.src=presentationURL("financial.html?paired=1#dashboard");
      return;
    }
    if (typeof data.route!=="string" || data.route.length>2048) return;
    if (data.type==="poa:slide") {
      const changed = !slide || slide.family!==data.family || slide.step!==data.step;
      if (slide && changed && data.step!=="dashboard") showIntro(false);
      // Resetting the study can restore the same assumptions after the
      // visitor inspected a group mean. Follow the highlighted total again.
      const replay = data.family==="claims" && claimsStudies.includes(data.step);
      if (replay) studyResume=new URLSearchParams(data.route).get("resume");
      if (changed || slide.route!==data.route || (replay && route!==data.route)) {
        explicit=false;
        route=data.route;
        expected=data.expected;
      }
      slide=data;
      syncTheme();
    } else if (data.type==="poa:inspect") {
      // Selecting a metric explicitly requests its editor, even if the
      // same SQL was previously selected and the file browser is open.
      sent=null;
      explicit=true;
      route=data.route;
      expected=data.expected;
      return revealEvidence();
    } else return;
    refresh();
  });
  refresh();
  // Install the listeners first, so cached pages cannot miss their handshake.
  const demo=new URLSearchParams(location.search).get("demo");
  left.src=presentationURL(["quality","withdrawals","order","joins","roster","widths","enrollment","spending"].includes(demo) ? "claims.html?paired=1&study="+demo+"#checks" :
    demo==="bayonne" ? "claims.html?paired=1#bayonne" :
    demo==="markup" ? "claims.html?paired=1&study=markup#bayonne" :
    demo==="income" ? "claims.html?paired=1#income" :
    demo==="outpatient" ? "claims.html?paired=1&study=outpatient#research" :
    demo==="years" ? "claims.html?paired=1&study=years#research" :
    demo==="medicare" ? "claims.html?paired=1#research" :
    demo==="profit" ? "financial.html?paired=1#research" :
    demo==="california" ? "financial.html?paired=1#california" :
    "financial.html?paired=1#"+(demo==="maine" ? "decision" : "dashboard"));
  right.src=presentationURL("catalog.html?paired=1&panel=columns");
  notify({type:"poa:player-ready"});
})();
