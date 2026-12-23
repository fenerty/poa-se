/* One controller, two independent documents. Reuse the same catalog worker
 * across slides. A layout change only changes visibility, so scroll state,
 * selections, edits, and results survive expanding and restoring a pane. */
(() => {
  "use strict";
  const get = id => document.getElementById(id);
  const left = get("storyFrame"), right = get("catalogFrame");
  const narrow = matchMedia("(max-width:1099px)");
  const offline = location.protocol==="file:";
  const send = (frame,message)=>frame.contentWindow.postMessage(message,offline ? "*" : location.origin);
  let mode = "both", phase = "story", slide, route, sent, loaded = false;
  let previousEvidence = false;
  const modes = document.querySelectorAll("[data-mode]");
  function syncTheme() {
    const message = {type:"poa:theme",theme:document.documentElement.dataset.theme};
    send(left,message);
    if (loaded) send(right,message);
  }
  new MutationObserver(syncTheme).observe(document.documentElement,{attributes:true,attributeFilter:["data-theme"]});
  const alternate = () => mode==="both" && narrow.matches;
  function refresh() {
    const visible = alternate() ? phase : mode;
    document.body.dataset.mode = mode;
    get("reading").hidden = visible==="sql";
    right.hidden = visible==="story";
    for (const tab of modes) tab.setAttribute("aria-pressed",String(tab.dataset.mode===mode));
    get("bothLabel").textContent = narrow.matches ? "Both" : "Side by side";
    const label = mode==="story" ? "Restore both views" : "Expand briefing";
    get("expandStory").title = label;
    get("expandStory").setAttribute("aria-label",label);
    if (loaded) send(right,{type:"poa:expanded",expanded:mode==="sql"});
    if (!slide) return;
    // On small screens load the selected data only when the reader asks
    // for the SQL step. A change to the presentation view alone is free.
    if (loaded && !right.hidden && route && route!==sent) {
      sent = route;
      send(right,{type:"poa:evidence",route});
    }
    const params = new URLSearchParams(route);
    const files = ["files","dbt"].includes(params.get("panel"));
    const evidence = files ? "Source" : "SQL";
    const part = slide.family==="claims" ? "Medicare" : "Finance";
    get("part").textContent = slide.family==="claims" ? "Medicare claims" : "Hospital finance";
    get("status").textContent = alternate() ? (phase==="story" ? "Briefing" : evidence)+" · "+slide.number :
      mode==="sql" ? part+" · "+slide.number : slide.number;
    get("next").textContent = (alternate() && phase==="story" ? (files ? "View source" : "View SQL") : slide.next)+" →";
    get("back").textContent = alternate() && phase==="sql" ? "← Briefing" : "← Back";
    get("back").disabled = get("next").disabled = false;
  }
  function choose(value) {
    if (value==="both" && mode!=="both") phase=mode;
    mode=value;
    refresh();
  }
  for (const tab of modes) tab.onclick = ()=>choose(tab.dataset.mode);
  get("expandStory").onclick = ()=>choose(mode==="story" ? "both" : "story");
  narrow.addEventListener("change",refresh);
  function move(direction) {
    if (alternate()) {
      if (direction==="next" && phase==="story") {
        // View SQL explicitly asks for this slide again. The reader may
        // have browsed to a different query or file on the last visit.
        sent=null;
        phase="sql";
        return refresh();
      }
      if (direction==="back" && phase==="sql") { phase="story"; return refresh(); }
      previousEvidence = direction==="back";
    }
    send(left,{type:"poa:navigate",direction});
  }
  get("next").onclick = ()=>move("next");
  get("back").onclick = ()=>move("back");

  // Limit messages to these two specific windows, including the ZIP's
  // opaque file origins. No frame may supply a navigation destination.
  window.addEventListener("message",({source,origin,data})=>{
    if (origin!==(offline ? "null" : location.origin) || !data) return;
    if (source===right.contentWindow) {
      if (data.type==="poa:catalog-ready") {
        loaded=true;
        sent=null;
        syncTheme();
        refresh();
      }
      if (data.type==="poa:expand") choose(mode==="sql" ? "both" : "sql");
      return;
    }
    if (source!==left.contentWindow) return;
    if (data.type==="poa:home") return location.assign("financial.html#start");
    if (typeof data.route!=="string" || data.route.length>2048) return;
    if (data.type==="poa:slide") {
      const changed = !slide || slide.family!==data.family || slide.step!==data.step;
      if (changed || previousEvidence || slide.route!==data.route) {
        phase=previousEvidence ? "sql" : "story";
        previousEvidence=false;
        route=data.route;
      }
      slide=data;
      syncTheme();
    } else if (data.type==="poa:inspect") {
      // Selecting a metric explicitly requests its editor, even if the
      // same SQL was previously selected and the file browser is open.
      sent=null;
      route=data.route;
      phase="sql";
      if (mode==="story") mode="both";
    } else return;
    refresh();
  });
  refresh();
  // Install the listeners first, so cached pages cannot miss their handshake.
  left.src="financial.html?paired=1#dashboard";
  right.src="catalog.html?paired=1&panel=columns";
})();
