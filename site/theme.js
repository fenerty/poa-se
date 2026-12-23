/* Load before the stylesheets so page changes retain the visitor's theme
 * without a flash. The preference contains no report or query information. */
(() => {
  "use strict";
  const key = "poa-se.theme";
  const media = matchMedia("(prefers-color-scheme: dark)");
  const root = document.documentElement;
  const preference = s => ["light","dark"].includes(s) ? s : null;
  let choice = null;
  // A file URL or a browser with storage disabled can still switch themes.
  try { choice = preference(localStorage.getItem(key)); } catch {}

  function apply() {
    const value = choice || (media.matches ? "dark" : "light");
    if (root.dataset.theme !== value) root.dataset.theme = value;
    for (const button of document.querySelectorAll(".theme-toggle")) {
      // Inline shapes avoid external requests and work with the private
      // workspace's same-origin image policy. Both paths are static.
      if (!button.firstElementChild) button.innerHTML =
        '<svg viewBox="0 0 24 24" aria-hidden="true">'+
        '<path class="moon" d="M20.8 14A9 9 0 0 1 10 3.2 9 9 0 1 0 20.8 14Z"/>'+
        '<g class="sun"><circle cx="12" cy="12" r="4.6"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.4 1.4m11.2 11.2L19 19M5 19l1.4-1.4M17.6 6.4 19 5"/></g></svg>';
      button.setAttribute("aria-pressed", String(value === "dark"));
      button.title = value === "dark" ? "Switch to light mode" : "Switch to dark mode";
    }
  }
  apply();
  document.addEventListener("DOMContentLoaded", apply);
  document.addEventListener("click", event => {
    if (!event.target.closest(".theme-toggle")) return;
    choice = root.dataset.theme === "dark" ? "light" : "dark";
    apply();
    try { localStorage.setItem(key, choice); } catch {}
  });
  // Synchronize other tabs and pages restored from the back/forward cache.
  window.addEventListener("storage", event => {
    if (event.key !== key && event.key !== null) return;
    choice = preference(event.newValue);
    apply();
  });
  window.addEventListener("pageshow", event => {
    if (!event.persisted) return;
    try { choice = preference(localStorage.getItem(key)); } catch {}
    apply();
  });
  media.addEventListener("change", () => { if (!choice) apply(); });
})();
