/* Pages-only entry point shared by the landing query and the editor.
   A single pinned manifest protects table metadata, previews, and file
   digests. Never substitute an older engine if the selected release fails. */
"use strict";
const warehouseClient = {
  async catalog() {
    const response = await fetch("warehouse/manifest.json", {
      mode:"same-origin", credentials:"omit", cache:"no-cache", redirect:"error"
    });
    if (!response.ok) throw Error("The warehouse is unavailable. Refresh to try again.");
    const bytes = await response.arrayBuffer();
    const hash = new Uint8Array(await crypto.subtle.digest("SHA-256",bytes));
    if (Array.from(hash,b=>b.toString(16).padStart(2,"0")).join("")!==
        "fb3460f5a06732e1470736b20c3c9f8fe5466a3b668f0545db2d2aa4388c1c42")
      throw Error("Warehouse verification failed. Refresh to load the current release.");
    const catalog = JSON.parse(new TextDecoder().decode(bytes));
    if (window.POA_FINANCE?.id !== catalog.financial) throw Error("Refresh to match the financial release.");
    return catalog;
  },
  worker() {
    // Resolve against the site's base even when the briefing is served at /.
    return new Worker(new URL("duckdb.js?v=withdraw1",document.baseURI));
  }
};
