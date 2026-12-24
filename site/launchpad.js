/* Preserve the two preset links and single-use draft tokens from older editions. */
const rankingPreview = (() => {
  const table = (document.querySelector('meta[name="poa-warehouse"]') ? "warehouse" : "gold") + ".financial_ranking";
  function preset(state) {
    const field = state ? "state_revenue" : "published_revenue";
    return `SELECT label, ${field}
FROM ${table}
WHERE state_revenue IS NOT NULL
ORDER BY ${field} DESC;`;
  }

  const key = "poa-se.ranking-draft";
  function receive(params) {
    const source = params.get("preview");
    if (!["published","state"].includes(source)) return null;
    const state = source==="state";
    const draft = params.has("draft");
    if (!draft) return {state,sql:preset(state),draft};
    // Keep a spent token out of later visits, including chapter navigation.
    const clean = new URL(location.href);
    clean.searchParams.delete("draft");
    try { history.replaceState(history.state,"",clean.href); } catch {}
    try {
      const item = JSON.parse(sessionStorage.getItem(key));
      if (item && item.token===params.get("draft")) {
        sessionStorage.removeItem(key);
        if (typeof item.sql==="string" && item.sql.length <= 16000)
          return {state,sql:item.sql,draft};
      }
    } catch {}
    return {state,sql:"",draft,missing:true};
  }
  return {table,preset,receive};
})();
