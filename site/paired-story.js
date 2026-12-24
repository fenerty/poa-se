/* The normal briefing remains a standalone application. Only a paired
 * frame delegates its controls to the player, including in the offline ZIP.
 * Send the public route selectors, never SQL, search text, or result rows. */
(() => {
  "use strict";
  const frame = new URL(location.href).searchParams;
  if (window === parent || frame.get("paired") !== "1") return;
  const local = location.protocol==="file:";
  const send = message => parent.postMessage(message,local ? "*" : location.origin);
  const steps = document.getElementById("steps");
  const story = document.getElementById("story");
  const family = location.pathname.endsWith("/claims.html") ? "claims" : "financial";
  document.body.classList.add("pairedStory");

  // Mark the specific figure that opened this calculation. A measure can
  // occur in a chart and a history table, so match the full selection once.
  function markMetric(link) {
    story.querySelector('.metric[aria-current]')?.removeAttribute("aria-current");
    link?.setAttribute("aria-current","true");
    if (link?.hasAttribute("data-expected")) {
      return {value:Number(link.dataset.expected),label:link.textContent};
    }
  }
  function show() {
    if (story.className==="start") return send({type:"poa:home"});
    const next = steps.querySelector(".next");
    if (!next) return;
    const route = pairedEvidence().toString();
    const expected = markMetric([...story.querySelectorAll(".metric[data-catalog]")].find(link=>
      new URL(link.href).searchParams.toString()===route));
    send({type:"poa:slide",family,step:story.className,expected,
      number:steps.querySelector(".caption").textContent,
      next:next.textContent,route});
  }
  // Renderers replace the navigation once all of a chapter's controls
  // and SQL links are ready, including an asynchronous Medicare year.
  new MutationObserver(show).observe(steps,{childList:true});
  // The Medicare search updates its roster and facts in place. Read only
  // the resulting provider ID, after the briefing has updated its links.
  if (family==="claims") {
    // The curve follows every pointer movement. Run the latest warehouse
    // comparison after a short pause or on release, without remounting the
    // input. A click on a specific figure takes priority over the timer.
    let delay;
    const cancel=()=>clearTimeout(delay);
    story.addEventListener("input",event=>{
      if (event.target.id==="find") show();
      if (event.target.id==="volumeLimit") {
        cancel();
        delay=setTimeout(()=>{ if (event.target.isConnected) show(); },180);
      }
    });
    story.addEventListener("change",event=>{
      if (event.target.id==="volumeLimit") { cancel(); show(); }
    });
    story.addEventListener("click",cancel,true);
  }
  show();
  window.addEventListener("pageshow",e=>{ if(e.persisted) show(); });
  window.addEventListener("message",({source,origin,data})=>{
    if (source!==parent || origin!==(local ? "null" : location.origin)) return;
    if (data?.type==="poa:theme" && ["dark","light"].includes(data.theme))
      document.documentElement.dataset.theme = data.theme;
    if (data?.type==="poa:chapter" && /^[a-z]+$/.test(data.step)) location.hash=data.step;
    if (data?.type!=="poa:navigate") return;
    if (data.direction==="next") steps.querySelector(".next")?.click();
    // Standalone and paired presentations follow the same explicit links.
    // A missing Back link must never act as a request to go forward.
    if (data.direction==="back") steps.querySelector("a:first-child:not(.next)")?.click();
  });
  document.addEventListener("click",event=>{
    const link = event.target.closest("a[href]");
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button!==0) return;
    const dest = new URL(link.href);
    if (link.hasAttribute("data-catalog")) {
      event.preventDefault();
      const expected = markMetric(link.matches(".metric") ? link : null);
      send({type:"poa:inspect",route:dest.searchParams.toString(),expected});
      return;
    }
    // Keep ordinary in-page links, including the comparison controls.
    // Other chapters remain in the left pane. Exit for archive material.
    if (dest.pathname===location.pathname && dest.search===location.search && dest.hash!=="#start") return;
    if (dest.pathname.endsWith("/financial.html") && (!dest.hash || dest.hash==="#start")) {
      event.preventDefault();
      send({type:"poa:home"});
    } else if (dest.origin===location.origin && /\/(claims|financial)\.html$/.test(dest.pathname)) {
      event.preventDefault();
      dest.searchParams.set("paired","1");
      // A chapter link can cross from finance to claims without passing
      // through the picker. Preserve the same versioned HTML on that path.
      if (frame.has("v")) dest.searchParams.set("v",frame.get("v"));
      location.assign(dest);
    } else if (!link.hasAttribute("target")) link.target="_top";
  },true);
})();
