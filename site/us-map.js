// Projected 2017 boundaries and their license are in states.js.
(() => {
  "use strict";
  const palette = ["#e5ebff", "#bbcaff", "#829efc", "#4063cf", "#284388"];
  const ink = "#101b3a";
  const fmt = new Intl.NumberFormat("en-US");
  const percent = new Intl.NumberFormat("en-US", { style: "percent", minimumFractionDigits: 1 });

  // Label positions are in the atlas's projected coordinates. Inset labels also
  // specify an anchor inside the jurisdiction, providing a second click target.
  const labels = {
    AL:[674,430], AK:[77,536], AZ:[201,383], AR:[564,390], CA:[78,277], CO:[330,290],
    CT:[976,216,886,191], DE:[976,294,853,262], DC:[976,372,828,267], FL:[785,525],
    GA:[737,427], HI:[270,586,318,583], ID:[201,157], IL:[614,270], IN:[666,265], IA:[541,229],
    KS:[452,307], KY:[684,326], LA:[565,468], ME:[923,99], MD:[976,333,823,257],
    MA:[976,138,898,169], MI:[681,188], MN:[524,139], MS:[617,437], MO:[556,304],
    MT:[285,100], NE:[432,237], NV:[134,250], NH:[873,53,895,144], NJ:[976,255,862,229],
    NM:[310,391], NY:[831,175], NC:[799,350], ND:[432,102], OH:[722,248], OK:[464,377],
    OR:[103,132], PA:[804,227], RI:[976,177,904,185], SC:[777,390], SD:[431,175],
    TN:[668,365], TX:[425,477], UT:[226,266], VT:[815,53,872,132], VA:[798,305],
    WA:[126,61], WV:[760,282], WI:[597,166], WY:[305,193]
  };

  function svg(tag, attrs) {
    const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [name, value] of Object.entries(attrs)) el.setAttribute(name, value);
    return el;
  }

  function geometryPath(geometry) {
    return geometry.coordinates.flat().map(ring => "M" + ring.join("L") + "Z").join("");
  }

  window.renderMap = function renderMap(container, { values, selected, onSelect }) {
    const frame = document.createElement("div");
    frame.className = "moc-geography";
    frame.style.cssText = "position:relative;width:100%;container-type:inline-size";
    const map = svg("svg", {
      viewBox: "-65 4 1076 612", role: "group", "aria-label": "Hospital share by state and District of Columbia",
      style: "width:100%;height:auto;display:block;user-select:none"
    });
    const style = document.createElement("style");
    style.textContent = `
      .moc-geography .region { cursor:pointer; outline:none }
      .moc-geography .shape { stroke:white; stroke-width:1.1; stroke-linejoin:round }
      .moc-geography .region:is(:hover,:focus-visible,[aria-pressed="true"]) .shape {
        stroke:${ink}; stroke-width:2.6
      }
      .moc-geography .region:focus-visible .shape { stroke:#ab3516 }
      .moc-geography .abbr { font:650 18px system-ui,sans-serif; pointer-events:none }
      @container (max-width:540px) {
        .moc-geography .abbr { font-size:24px }
        .moc-geography .tight { display:none }
      }`;
    const tooltip = document.createElement("div");
    tooltip.hidden = true;
    tooltip.setAttribute("aria-hidden", "true");
    tooltip.style.cssText = `
      position:absolute;z-index:2;pointer-events:none;background:${ink};color:white;
      padding:9px 12px;border-radius:6px;font:500 13px/1.45 system-ui,sans-serif;
      box-shadow:0 3px 12px #101b3a26;max-width:100%;width:max-content;box-sizing:border-box`;

    const regions = [];
    function show(label, x, y) {
      if (tooltip.textContent !== label) tooltip.textContent = label;
      tooltip.hidden = false;
      const bounds = frame.getBoundingClientRect();
      const width = tooltip.offsetWidth;
      const height = tooltip.offsetHeight;
      const left = x - bounds.left - width / 2;
      const top = y - bounds.top;
      tooltip.style.left = Math.max(0, Math.min(left, bounds.width - width)) + "px";
      tooltip.style.top = (top < height + 16 ? top + 16 : top - height - 16) + "px";
    }

    for (const feature of window.MOC_STATES) {
      const { postal, name } = feature.properties;
      const [x, y, ax, ay] = labels[postal];
      const value = values[postal];
      const available = value?.n > 0 && Number.isFinite(value.rate) && value.rate >= 0 && value.rate <= 1;
      const bin = available ? Math.min(4, Math.floor(5 * value.rate)) : -1;
      const fill = palette[bin] ?? "#dcdee7";
      const info = available
        ? `${name} · ${percent.format(value.rate)} (${fmt.format(value.count)} of ${fmt.format(value.n)})`
        : name + " · No data";
      const active = postal === selected;
      const region = svg("g", {
        class: "region", role: "button", "aria-label": info, "aria-pressed": active,
        tabindex: active || (!selected && !regions.length) ? 0 : -1
      });
      region.append(svg("path", {
        "data-state": postal, class: "shape", d: geometryPath(feature.geometry),
        "vector-effect": "non-scaling-stroke", "fill-rule": "evenodd", fill
      }));
      if (ax != null) {
        region.append(svg("line", {
          x1: ax, y1: ay, x2: x, y2: y, stroke: "#485778", "stroke-width": 1.4, "pointer-events": "none"
        }));
        region.append(svg("rect", {
          "data-inset": postal, class: "shape", x:x-27, y:y-17, width:54, height:34, rx:5,
          "vector-effect": "non-scaling-stroke", fill
        }));
      }
      const tight = ["WV", "FL", "TN", "IN", "KY", "SC", "ME", "MS"].includes(postal);
      const text = svg("text", {
        x, y, dy: ".35em", "text-anchor": "middle", class: tight ? "abbr tight" : "abbr",
        fill: bin >= 3 ? "white" : ink
      });
      text.textContent = postal;
      region.append(text);
      region.addEventListener("click", () => onSelect(postal));
      const hover = event => {
        if (event.pointerType !== "touch") show(info, event.clientX, event.clientY);
      };
      // A new SVG rendered beneath a stationary pointer can trigger pointerenter
      // and overwrite a keyboard user's tooltip for a different state.
      region.addEventListener("pointermove", hover);
      region.addEventListener("pointerleave", () => { tooltip.hidden = true; });
      region.addEventListener("blur", () => { tooltip.hidden = true; });
      region.addEventListener("focus", () => {
        if (!region.matches(":focus-visible")) return;
        const r = text.getBoundingClientRect();
        const point = new DOMPoint(x,y).matrixTransform(map.getScreenCTM());
        show(info, point.x, r.height ? r.top : point.y);
      });
      const index = regions.length;
      region.addEventListener("keydown", event => {
        if (event.key === "Escape") {
          tooltip.hidden = true;
          return;
        }
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          onSelect(postal);
          return;
        }
        const step = { ArrowLeft:-1, ArrowUp:-1, ArrowRight:1, ArrowDown:1 }[event.key];
        if (!step) return;
        event.preventDefault();
        const next = regions[(index + step + regions.length) % regions.length];
        region.setAttribute("tabindex", -1);
        next.setAttribute("tabindex", 0);
        next.focus();
      });
      regions.push(region);
      map.append(region);
    }
    // Draw the selected outline last so adjacent states cannot cover it.
    const chosen = map.querySelector('[aria-pressed="true"]');
    if (chosen) map.append(chosen);
    const restore = container.contains(document.activeElement) && document.activeElement.matches(".region");
    frame.append(style, map, tooltip);
    container.replaceChildren(frame);
    if (restore) map.querySelector('[tabindex="0"]').focus({ preventScroll:true });
  };
})();
