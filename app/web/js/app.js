// RifAccess — application cartographique (MapLibre GL JS, sans build). Données : API FastAPI (/api).
const $ = (s, el = document) => el.querySelector(s);
const NF = new Intl.NumberFormat("fr-FR");
const fmt = (v, d = 0) => (v === null || v === undefined || Number.isNaN(v)) ? "—" : new Intl.NumberFormat("fr-FR", { minimumFractionDigits: d, maximumFractionDigits: d }).format(v);
const km = (v) => (v === null || v === undefined) ? '<span class="na">Non disponible</span>' : `${fmt(v, 2)} km`;
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const icons = () => window.lucide && window.lucide.createIcons();

async function api(path, opts) {
  const r = await fetch(`/api${path}`, opts);
  if (!r.ok) { let m = r.statusText; try { m = (await r.json()).detail || m; } catch (_) {} throw new Error(m); }
  return r.json();
}
function toast(msg, err = false) {
  const t = $("#toast"); t.textContent = msg; t.className = "toast" + (err ? " err" : ""); t.hidden = false;
  clearTimeout(toast._t); toast._t = setTimeout(() => (t.hidden = true), 3500);
}

// ------------------------------------------------------------------ état
const LABELS = {
  school: { primaire: "Écoles primaires", college: "Collèges", lycee: "Lycées", non_precise: "Non précisé (OSM)" },
  health: { hopital: "Hôpitaux", centre: "Centres de santé", dispensaire: "Dispensaires", autre: "Autres", non_precise: "Non précisé (OSM)" },
};
const ROADS = [["trunk", "Voies express", "#ef4444", 2.4], ["primary", "Routes nationales / primaires", "#f97316", 2], ["secondary", "Routes régionales / secondaires", "#facc15", 1.6],
  ["tertiary", "Routes provinciales / tertiaires", "#e2e8f0", 1.3], ["unclassified", "Routes locales", "#94a3b8", 1], ["residential", "Voies résidentielles", "#64748b", .8],
  ["service", "Voies de service", "#64748b", .7], ["track", "Pistes", "#a3a3a3", .8], ["other", "Autres voies (non éligibles)", "#7c6f5b", .6]];
const INDICATORS = {
  s: { label: "Distance réseau — école", unit: "km", stops: [2, 5, 10, 20] }, h: { label: "Distance réseau — santé", unit: "km", stops: [2, 5, 10, 20] },
  sd: { label: "Distance directe — école", unit: "km", stops: [2, 5, 10, 20] }, hd: { label: "Distance directe — santé", unit: "km", stops: [2, 5, 10, 20] },
  r: { label: "Distance directe à une route éligible", unit: "km", stops: [0.5, 1, 2, 5] },
};
const RAMP = ["#1a9850", "#91cf60", "#fee08b", "#fc8d59", "#d73027"];
const COMMUNE_IND = {
  school_med_km: { label: "Distance réseau médiane — école", stops: [2, 4, 6, 10], unit: "km" },
  health_med_km: { label: "Distance réseau médiane — santé", stops: [5, 10, 20, 35], unit: "km" },
  school_far_pct: { label: "Population au-delà du seuil — école", stops: [20, 40, 60, 80], unit: "%" },
  health_far_pct: { label: "Population au-delà du seuil — santé", stops: [20, 40, 60, 80], unit: "%" },
  road_med_km: { label: "Distance médiane à une route éligible", stops: [0.1, 0.25, 0.5, 1], unit: "km" },
};
const state = {
  page: "carte", province: null, commune: null, selected: null, compare: null,
  indicator: "s", communeInd: "school_med_km", popMin: 0, maxKm: null, basemap: "standard",
  layers: { douars: true, provinces: true, communes: true, roads: Object.fromEntries(ROADS.map(([k]) => [k, !["residential", "service", "other"].includes(k)])),
            school: Object.fromEntries(Object.keys(LABELS.school).map((k) => [k, true])), health: Object.fromEntries(Object.keys(LABELS.health).map((k) => [k, true])) },
  access: { service: "school", method: "net", threshold: 5, sort: "dist" },
  res: { segment: null, service: "health", result: null, busy: false },
};
const DATA = { meta: null, douars: null, facilities: null, communes: null, provinces: null, roads: null };

// ------------------------------------------------------------------ carte
const BASES = {
  // fonds sans clé d'API (les tuiles CARTO en exigent désormais une)
  standard: { dark: "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}",
              light: "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
              attr: "Fond © Esri, HERE, Garmin, © OpenStreetMap contributors" },
  satellite: { url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", attr: "Imagerie © Esri, Maxar, Earthstar Geographics" },
  relief: { url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Shaded_Relief/MapServer/tile/{z}/{y}/{x}", attr: "Relief © Esri", maxzoom: 13 },
};
const map = new maplibregl.Map({
  container: "map", center: [-5.2, 35.2], zoom: 7.3, minZoom: 6, maxZoom: 17, attributionControl: false,
  style: { version: 8, glyphs: "https://demotiles.maplibre.org/font/{fontstack}/{range}.pbf", sources: {
    "b-dark": { type: "raster", tiles: [BASES.standard.dark], tileSize: 256, attribution: BASES.standard.attr, maxzoom: 16 },
    "b-light": { type: "raster", tiles: [BASES.standard.light], tileSize: 256, attribution: BASES.standard.attr, maxzoom: 16 },
    "b-sat": { type: "raster", tiles: [BASES.satellite.url], tileSize: 256, attribution: BASES.satellite.attr, maxzoom: 18 },
    "b-relief": { type: "raster", tiles: [BASES.relief.url], tileSize: 256, attribution: BASES.relief.attr, maxzoom: 13 } },
    layers: [{ id: "b-dark", type: "raster", source: "b-dark" }, { id: "b-light", type: "raster", source: "b-light", layout: { visibility: "none" } },
             { id: "b-sat", type: "raster", source: "b-sat", layout: { visibility: "none" } }, { id: "b-relief", type: "raster", source: "b-relief", layout: { visibility: "none" } }] },
});
map.addControl(new maplibregl.NavigationControl({ visualizePitch: false }), "top-right");
map.addControl(new maplibregl.FullscreenControl({ container: $("#mapwrap") }), "top-right");
map.addControl(new maplibregl.ScaleControl({ unit: "metric" }), "bottom-left");
map.addControl(new maplibregl.AttributionControl({ compact: true, customAttribution: "RifAccess · HCP RGPH 2024 · listes officielles data.gov.ma (ODbL)" }), "bottom-right");
new ResizeObserver(() => map.resize()).observe($("#mapwrap"));   // panneaux repliés, fenêtre redimensionnée
const popup = new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 8, maxWidth: "280px" });

function setBase(b) {
  state.basemap = b;
  const dark = document.documentElement.dataset.theme !== "light";
  const vis = { "b-dark": b === "standard" && dark, "b-light": b === "standard" && !dark, "b-sat": b === "satellite", "b-relief": b === "relief" };
  for (const [id, on] of Object.entries(vis)) map.setLayoutProperty(id, "visibility", on ? "visible" : "none");
  document.querySelectorAll(".basemaps button").forEach((x) => x.classList.toggle("on", x.dataset.base === b));
}
const stepColor = (prop, stops) => ["case", ["==", ["get", prop], null], "#7f8a9e",
  ["step", ["get", prop], RAMP[0], stops[0], RAMP[1], stops[1], RAMP[2], stops[2], RAMP[3], stops[3], RAMP[4]]];

function addLayers() {
  const src = (id, data, extra = {}) => map.addSource(id, { type: "geojson", data, ...extra });
  src("communes", DATA.communes, { promoteId: "code" });
  src("provinces", DATA.provinces);
  src("roads", DATA.roads, { promoteId: "i" });
  src("douars", DATA.douars, { promoteId: "k" });
  src("facilities", facilitiesData(), { cluster: true, clusterMaxZoom: 9, clusterRadius: 40 });
  src("sel", { type: "FeatureCollection", features: [] });
  src("res-closed", { type: "FeatureCollection", features: [] });
  src("res-route", { type: "FeatureCollection", features: [] });
  src("res-aff", { type: "FeatureCollection", features: [] });
  src("path", { type: "FeatureCollection", features: [] });

  map.addLayer({ id: "communes-fill", type: "fill", source: "communes", layout: { visibility: "none" }, paint: { "fill-opacity": 0.72 } });
  map.addLayer({ id: "communes-line", type: "line", source: "communes", paint: { "line-color": "#cbd5e1", "line-opacity": 0.35, "line-width": 0.6 } });
  map.addLayer({ id: "communes-sel", type: "line", source: "communes", filter: ["==", ["get", "code"], ""], paint: { "line-color": "#2DD4BF", "line-width": 2.6 } });
  map.addLayer({ id: "provinces-line", type: "line", source: "provinces", paint: { "line-color": "#2DD4BF", "line-width": 1.6, "line-opacity": 0.85 } });
  map.addLayer({ id: "roads", type: "line", source: "roads", layout: { "line-join": "round", "line-cap": "round" }, paint: {
    "line-color": ["case", ["!", ["get", "el"]], "#7c6f5b", ["match", ["get", "hw"], ...ROADS.slice(0, 8).flatMap(([k, , c]) => [k, c]), "#94a3b8"]],
    "line-width": ["interpolate", ["linear"], ["zoom"], 7, ["match", ["get", "hw"], "trunk", 1.6, "primary", 1.4, "secondary", 1.1, "tertiary", .8, .4], 13,
      ["match", ["get", "hw"], "trunk", 5, "primary", 4.2, "secondary", 3.4, "tertiary", 2.6, 1.6]],
    "line-opacity": ["match", ["get", "hw"], ["trunk", "primary", "secondary"], 0.9, 0.6] } });
  map.addLayer({ id: "roads-hit", type: "line", source: "roads", paint: { "line-color": "#000", "line-opacity": 0, "line-width": 10 } });
  map.addLayer({ id: "province-labels", type: "symbol", source: "provinces", layout: { "text-field": ["get", "province"], "text-font": ["Open Sans Semibold"], "text-size": 13 },
    paint: { "text-color": "#F1F5F9", "text-halo-color": "#080F1C", "text-halo-width": 1.6 } });
  map.addLayer({ id: "res-route-before", type: "line", source: "res-route", filter: ["==", ["get", "kind"], "before"], paint: { "line-color": "#F1F5F9", "line-width": 3, "line-opacity": .7 } });
  map.addLayer({ id: "res-route-after", type: "line", source: "res-route", filter: ["==", ["get", "kind"], "after"], paint: { "line-color": "#2DD4BF", "line-width": 3.5, "line-dasharray": [2, 1.2] } });
  map.addLayer({ id: "res-closed", type: "line", source: "res-closed", paint: { "line-color": "#ef4444", "line-width": 6 } });
  map.addLayer({ id: "path", type: "line", source: "path", paint: { "line-color": ["get", "color"], "line-width": 3.5, "line-dasharray": [1.5, 1] } });
  map.addLayer({ id: "douars", type: "circle", source: "douars", paint: {
    "circle-radius": ["interpolate", ["linear"], ["zoom"], 7, ["interpolate", ["linear"], ["get", "pop"], 0, 1.6, 3000, 4.5], 12, ["interpolate", ["linear"], ["get", "pop"], 0, 4, 3000, 11]],
    "circle-stroke-color": "#080F1C", "circle-stroke-width": 0.6 } });
  map.addLayer({ id: "res-aff", type: "circle", source: "res-aff", paint: { "circle-radius": 6, "circle-color": ["case", ["get", "lost"], "#ef4444", "#f97316"], "circle-stroke-color": "#fff", "circle-stroke-width": 1 } });
  map.addLayer({ id: "fac-cluster", type: "circle", source: "facilities", filter: ["has", "point_count"], paint: {
    "circle-color": "rgba(20,184,166,.25)", "circle-stroke-color": "#2DD4BF", "circle-stroke-width": 1.2, "circle-radius": ["step", ["get", "point_count"], 12, 20, 16, 80, 21] } });
  map.addLayer({ id: "fac-count", type: "symbol", source: "facilities", filter: ["has", "point_count"], layout: { "text-field": ["get", "point_count_abbreviated"], "text-font": ["Open Sans Semibold"], "text-size": 11 }, paint: { "text-color": "#F1F5F9" } });
  map.addLayer({ id: "fac", type: "circle", source: "facilities", filter: ["!", ["has", "point_count"]], paint: {
    "circle-radius": ["interpolate", ["linear"], ["zoom"], 8, 4, 14, 8], "circle-color": ["match", ["get", "t"], "school", "#3B82F6", "#EF4444"],
    "circle-stroke-color": "#fff", "circle-stroke-width": 1.4 } });
  map.addLayer({ id: "fac-cross", type: "symbol", source: "facilities", minzoom: 10, filter: ["all", ["!", ["has", "point_count"]], ["==", ["get", "t"], "health"]],
    layout: { "text-field": "+", "text-font": ["Open Sans Semibold"], "text-size": 13, "text-allow-overlap": true }, paint: { "text-color": "#fff" } });
  map.addLayer({ id: "sel", type: "circle", source: "sel", paint: { "circle-radius": 13, "circle-color": "rgba(0,0,0,0)", "circle-stroke-color": "#2DD4BF", "circle-stroke-width": 3 } });
  map.addLayer({ id: "sel-road", type: "line", source: "roads", filter: ["==", ["get", "i"], -1], paint: { "line-color": "#A78BFA", "line-width": 6, "line-opacity": .9 } });

  bindMapEvents();
  applyFilters();
}

function facilitiesData() {
  const L = state.layers;
  return { type: "FeatureCollection", features: DATA.facilities.features.filter((f) => L[f.properties.t][f.properties.g] !== false) };
}

function douarFilter(withMaxKm = true) {
  const f = ["all", [">=", ["get", "pop"], state.popMin]];
  if (state.province) f.push(["==", ["get", "p"], state.province]);
  if (state.commune) f.push(["==", ["get", "cc"], state.commune]);
  if (withMaxKm && state.maxKm !== null) f.push(["any", ["==", ["get", state.indicator], null], [">", ["get", state.indicator], state.maxKm]]);
  return f;
}

function applyFilters() {
  if (!map.getLayer("douars")) return;
  const L = state.layers, page = state.page;
  const vis = (id, on) => map.setLayoutProperty(id, "visibility", on ? "visible" : "none");
  const ind = page === "accessibilite" ? accessInd() : state.indicator;
  const conf = INDICATORS[ind];
  map.setPaintProperty("douars", "circle-color", stepColor(ind, conf.stops));
  if (page === "accessibilite") {
    map.setFilter("douars", douarFilter(false));   // le seuil se lit par l'opacité, pas par un filtre
    map.setPaintProperty("douars", "circle-opacity", ["case", ["any", ["==", ["get", ind], null], [">", ["get", ind], state.access.threshold]], 1, 0.18]);
  } else {
    map.setFilter("douars", douarFilter());
    map.setPaintProperty("douars", "circle-opacity", 1);
  }
  vis("douars", L.douars && page !== "regionale");
  vis("provinces-line", L.provinces); vis("province-labels", L.provinces);
  vis("communes-line", L.communes || page === "regionale");
  vis("communes-fill", page === "regionale");
  const on = ROADS.filter(([k]) => L.roads[k]).map(([k]) => k);
  const roadF = ["any", ["all", ["get", "el"], ["in", ["get", "hw"], ["literal", on.filter((k) => k !== "other")]]], ["all", ["!", ["get", "el"]], ["literal", L.roads.other]]];
  map.setFilter("roads", roadF); map.setFilter("roads-hit", page === "resilience" ? ["get", "el"] : roadF);
  const showFac = page !== "regionale" && page !== "resilience";
  ["fac", "fac-cluster", "fac-count", "fac-cross"].forEach((id) => vis(id, showFac));
  ["res-closed", "res-route-before", "res-route-after", "res-aff"].forEach((id) => vis(id, page === "resilience"));
  if (page === "regionale") {
    const c = COMMUNE_IND[state.communeInd];
    map.setPaintProperty("communes-fill", "fill-color", stepColor(state.communeInd, c.stops));
  }
  map.setFilter("communes-sel", ["==", ["get", "code"], state.commune || ""]);
  renderLegend();
}

function bindMapEvents() {
  const hover = (layer, html) => {
    map.on("mousemove", layer, (e) => { map.getCanvas().style.cursor = "pointer"; popup.setLngLat(e.lngLat).setHTML(html(e.features[0].properties)).addTo(map); });
    map.on("mouseleave", layer, () => { map.getCanvas().style.cursor = ""; popup.remove(); });
  };
  hover("douars", (p) => `<b class="ar">${esc(p.n)}</b>${esc(p.c)} · ${esc(p.p)}<br>Population ${fmt(p.pop)} · école ${p.s ?? "—"} km · santé ${p.h ?? "—"} km`);
  hover("fac", (p) => `<b>${esc(p.n || "(sans nom)")}</b>${p.t === "school" ? "École" : "Santé"} · ${esc(LABELS[p.t][p.g] || p.g)}<br>source ${esc(p.src)} · ${esc(p.st)}`);
  hover("communes-fill", (p) => { const c = COMMUNE_IND[state.communeInd]; return `<b>${esc(p.name || p.name_ar)}</b>${esc(p.province)}<br>${c.label} : ${p[state.communeInd] ?? "—"} ${c.unit}<br>${fmt(p.n_located)}/${fmt(p.n_douars)} douars localisés`; });
  hover("res-aff", (p) => `<b class="ar">${esc(p.n)}</b>${p.lost ? "Perd l'accès" : `${p.before_km} → ${p.after_km} km`}`);
  map.on("mousemove", "roads-hit", (e) => {
    if (state.page !== "resilience" && map.getZoom() < 11) return;
    if (map.queryRenderedFeatures(e.point, { layers: ["douars", "fac"] }).length) return;
    map.getCanvas().style.cursor = "pointer";
  });
  map.on("click", (e) => {
    const hit = map.queryRenderedFeatures(e.point, { layers: ["res-aff", "douars", "fac", "fac-cluster", "communes-fill", "roads-hit"].filter((l) => map.getLayoutProperty(l, "visibility") !== "none") });
    if (!hit.length) return;
    const f = hit[0], id = f.layer.id, p = f.properties;
    if (id === "fac-cluster") return map.getSource("facilities").getClusterExpansionZoom(p.cluster_id).then((z) => map.easeTo({ center: f.geometry.coordinates, zoom: z }));
    if (id === "douars" || id === "res-aff") return selectDouar(p.k, false);
    if (id === "fac") return selectFacility(p, f.geometry.coordinates);
    if (id === "communes-fill") return setTerritory(p.province, p.code);
    if (id === "roads-hit" && (state.page === "resilience" || map.getZoom() >= 11)) return selectRoad(p.i);
  });
}

// ------------------------------------------------------------------ territoire
function bboxOf(features) {
  let b = [180, 90, -180, -90];
  const walk = (c) => typeof c[0] === "number" ? (b = [Math.min(b[0], c[0]), Math.min(b[1], c[1]), Math.max(b[2], c[0]), Math.max(b[3], c[1])]) : c.forEach(walk);
  features.forEach((f) => walk(f.geometry.coordinates));
  return [[b[0], b[1]], [b[2], b[3]]];
}
function setTerritory(province, commune = null, fly = true) {
  state.province = province || null; state.commune = commune || null;
  if (state.selected?.type !== "douar") state.selected = null;
  if (fly) {
    let feats = DATA.provinces.features;
    if (commune) feats = DATA.communes.features.filter((f) => f.properties.code === commune);
    else if (province) feats = DATA.provinces.features.filter((f) => f.properties.province === province);
    map.fitBounds(bboxOf(feats), { padding: 40, duration: 700 });
  }
  applyFilters(); renderCrumbs(); renderLeft(); renderRight();
}
function renderCrumbs() {
  const parts = [["Région TTA", () => setTerritory(null)]];
  if (state.province) parts.push([state.province, () => setTerritory(state.province)]);
  if (state.commune) { const c = DATA.communes.features.find((f) => f.properties.code === state.commune); parts.push([c?.properties.name || c?.properties.name_ar, () => setTerritory(state.province, state.commune)]); }
  if (state.selected?.type === "douar") parts.push([state.selected.data.name, null]);
  const el = $("#crumbs"); el.innerHTML = "";
  parts.forEach(([t, fn], i) => {
    if (i) el.insertAdjacentHTML("beforeend", '<span class="sep">›</span>');
    const b = document.createElement("button"); b.textContent = t; if (fn && i < parts.length - 1) b.onclick = fn; el.appendChild(b);
  });
}

// ------------------------------------------------------------------ sélection
async function selectDouar(key, fly = true) {
  try {
    const d = await api(`/douars/${encodeURIComponent(key)}`);
    state.selected = { type: "douar", id: key, data: d };
    map.getSource("sel").setData(d.located ? { type: "FeatureCollection", features: [{ type: "Feature", geometry: { type: "Point", coordinates: [d.lon, d.lat] } }] } : { type: "FeatureCollection", features: [] });
    map.getSource("path").setData({ type: "FeatureCollection", features: [] });
    map.setFilter("sel-road", ["==", ["get", "i"], -1]);
    if (fly && d.located) map.flyTo({ center: [d.lon, d.lat], zoom: Math.max(map.getZoom(), 11.5), duration: 800 });
    if (!d.located) toast("Ce douar n'a pas de coordonnées : il n'est pas placé sur la carte.");
    renderRight(); renderCrumbs();
  } catch (e) { toast(e.message, true); }
}
function selectFacility(p, coords) {
  const served = DATA.douars.features.filter((f) => f.properties[p.t === "school" ? "sf" : "hf"] === p.id);
  state.selected = { type: "facility", id: p.id, data: { ...p, coords, served: served.length, servedPop: served.reduce((a, f) => a + f.properties.pop, 0) } };
  map.getSource("sel").setData({ type: "FeatureCollection", features: [{ type: "Feature", geometry: { type: "Point", coordinates: coords } }] });
  renderRight();
}
async function selectRoad(i) {
  try {
    const r = await api(`/roads/${i}`);
    state.selected = { type: "road", id: i, data: r };
    map.setFilter("sel-road", ["==", ["get", "i"], i]);
    map.getSource("sel").setData({ type: "FeatureCollection", features: [] });
    if (state.page === "resilience") { state.res.segment = r; state.res.result = null; clearResilience(); renderLeft(); }
    renderRight();
  } catch (e) { toast(e.message, true); }
}
function clearSelection() {
  state.selected = null;
  map.getSource("sel").setData({ type: "FeatureCollection", features: [] });
  map.getSource("path").setData({ type: "FeatureCollection", features: [] });
  map.setFilter("sel-road", ["==", ["get", "i"], -1]);
  renderRight(); renderCrumbs();
}

// ------------------------------------------------------------------ panneau gauche
function toggleRow(label, checked, onchange, swatch = "") {
  const id = "t" + Math.random().toString(36).slice(2, 8);
  return { html: `<label class="row-toggle" for="${id}">${swatch}<span>${label}</span><input id="${id}" class="sw" type="checkbox" ${checked ? "checked" : ""}></label>`, id, onchange };
}
function mount(el, rows) {
  rows.forEach((r) => { const i = el.querySelector("#" + r.id); if (i) i.addEventListener("change", (e) => r.onchange(e.target.checked)); });
}
function territoryBlock() {
  const provs = DATA.meta.provinces.map((p) => `<option ${p === state.province ? "selected" : ""}>${esc(p)}</option>`).join("");
  const coms = DATA.communes.features.filter((f) => !state.province || f.properties.province === state.province)
    .sort((a, b) => (a.properties.name || "").localeCompare(b.properties.name || ""))
    .map((f) => `<option value="${f.properties.code}" ${f.properties.code === state.commune ? "selected" : ""}>${esc(f.properties.name || f.properties.name_ar)}</option>`).join("");
  return `<details class="sec" open><summary><i data-lucide="map-pinned"></i>Territoire</summary><div class="sec-body">
    <label class="field">Province / préfecture</label><select id="selProv"><option value="">Toutes (région TTA)</option>${provs}</select>
    <label class="field">Commune</label><select id="selCom"><option value="">Toutes</option>${coms}</select>
    <label class="field">Douar</label><input type="text" id="leftSearch" placeholder="Nom arabe ou latin, code HCP…" autocomplete="off">
    <div id="leftResults" class="search-results" style="position:static;margin-top:4px" hidden></div></div></details>`;
}
function bindTerritory(el) {
  el.querySelector("#selProv").onchange = (e) => setTerritory(e.target.value || null);
  el.querySelector("#selCom").onchange = (e) => { const c = DATA.communes.features.find((f) => f.properties.code === e.target.value); setTerritory(c ? c.properties.province : state.province, e.target.value || null); };
  wireSearch(el.querySelector("#leftSearch"), el.querySelector("#leftResults"));
}
function legendRamp(conf) {
  const t = conf.stops.map((s) => fmt(s, s < 1 ? 1 : 0));
  return `<div class="ramp" style="background:linear-gradient(90deg,${RAMP.join(",")})"></div><div class="ticks"><span>0</span>${t.map((x) => `<span>${x}</span>`).join("")}<span>${conf.unit}</span></div>`;
}

function renderLeft() {
  const el = $("#leftContent"), p = state.page, L = state.layers;
  let rows = [], html = "";
  if (p === "carte") {
    html += `<div class="ptitle"><i data-lucide="layers"></i>Filtres & couches</div>` + territoryBlock();
    const sch = Object.entries(LABELS.school).map(([k, v]) => toggleRow(v, L.school[k], (c) => { L.school[k] = c; refreshFacilities(); }));
    const hea = Object.entries(LABELS.health).map(([k, v]) => toggleRow(v, L.health[k], (c) => { L.health[k] = c; refreshFacilities(); }));
    const allS = toggleRow("Tous les établissements scolaires", Object.values(L.school).some(Boolean), (c) => { Object.keys(L.school).forEach((k) => (L.school[k] = c)); refreshFacilities(); renderLeft(); }, '<span class="dot" style="background:var(--edu)"></span>');
    const allH = toggleRow("Tous les établissements de santé", Object.values(L.health).some(Boolean), (c) => { Object.keys(L.health).forEach((k) => (L.health[k] = c)); refreshFacilities(); renderLeft(); }, '<span class="dot" style="background:var(--health)"></span>');
    const dou = toggleRow("Douars (taille ∝ population)", L.douars, (c) => { L.douars = c; applyFilters(); }, '<span class="dot" style="background:var(--douar)"></span>');
    const rd = ROADS.map(([k, lab, col]) => toggleRow(lab, L.roads[k], (c) => { L.roads[k] = c; applyFilters(); }, `<span class="line-sample" style="border-color:${col}"></span>`));
    const pv = toggleRow("Limites de province", L.provinces, (c) => { L.provinces = c; applyFilters(); });
    const cm = toggleRow("Limites de commune", L.communes, (c) => { L.communes = c; applyFilters(); });
    rows = [...sch, ...hea, allS, allH, dou, ...rd, pv, cm];
    html += `<details class="sec" open><summary><i data-lucide="graduation-cap"></i>Établissements scolaires</summary><div class="sec-body">${allS.html}<div class="subtoggles">${sch.map((r) => r.html).join("")}</div></div></details>
      <details class="sec"><summary><i data-lucide="hospital"></i>Établissements de santé</summary><div class="sec-body">${allH.html}<div class="subtoggles">${hea.map((r) => r.html).join("")}</div></div></details>
      <details class="sec" open><summary><i data-lucide="users"></i>Population</summary><div class="sec-body">${dou.html}
        <label class="field">Population minimale : <b id="popV">${fmt(state.popMin)}</b> hab.</label><input id="popMin" type="range" min="0" max="3000" step="50" value="${state.popMin}">
        <label class="field">Indicateur des douars</label><select id="indSel">${Object.entries(INDICATORS).map(([k, v]) => `<option value="${k}" ${k === state.indicator ? "selected" : ""}>${v.label}</option>`).join("")}</select>
        <label class="field">N'afficher que les douars au-delà de : <b id="maxV">${state.maxKm === null ? "—" : fmt(state.maxKm, 1) + " km"}</b></label>
        <input id="maxKm" type="range" min="0" max="30" step="0.5" value="${state.maxKm ?? 0}"></div></details>
      <details class="sec"><summary><i data-lucide="route"></i>Réseau routier</summary><div class="sec-body">${rd.map((r) => r.html).join("")}
        <div class="meta">Les catégories viennent du tag OSM <code>highway</code> ; l'équivalence avec le classement national est approximative.</div></div></details>
      <details class="sec"><summary><i data-lucide="mountain"></i>Terrain & limites</summary><div class="sec-body">${pv.html}${cm.html}
        <div class="meta" style="margin-top:6px">Relief : fond « Relief » (ombrage Esri). Altitude et pente par douar : <span class="na">non disponibles</span> (MNT non intégré au pipeline).</div></div></details>
      <button class="btn" id="resetBtn"><i data-lucide="rotate-ccw"></i>Réinitialiser les filtres</button>`;
  } else if (p === "regionale") {
    html += `<div class="ptitle"><i data-lucide="layout-dashboard"></i>Vue régionale</div><div class="sub">Indicateurs agrégés par commune rurale</div>` + territoryBlock() +
      `<details class="sec" open><summary><i data-lucide="palette"></i>Indicateur cartographié</summary><div class="sec-body">
       <select id="comInd">${Object.entries(COMMUNE_IND).map(([k, v]) => `<option value="${k}" ${k === state.communeInd ? "selected" : ""}>${v.label}</option>`).join("")}</select>
       <div class="meta" style="margin-top:6px">Seuils : ${fmt(DATA.meta.thresholds_m.school / 1000)} km (école), ${fmt(DATA.meta.thresholds_m.health / 1000)} km (santé) — paramètres d'analyse, pas des normes. Calculé sur les douars localisés.</div></div></details>`;
  } else if (p === "accessibilite") {
    const a = state.access;
    html += `<div class="ptitle"><i data-lucide="route"></i>Accessibilité</div><div class="sub">Douars au-delà d'un seuil de distance</div>` + territoryBlock() +
      `<details class="sec" open><summary><i data-lucide="sliders-horizontal"></i>Analyse</summary><div class="sec-body">
       <label class="field">Service</label><div class="seg" id="svcSeg">${[["school", "Éducation"], ["health", "Santé"], ["road", "Route"]].map(([k, v]) => `<button data-v="${k}" class="${a.service === k ? "on" : ""}">${v}</button>`).join("")}</div>
       <label class="field">Méthode</label><div class="seg" id="methSeg"><button data-v="dir" class="${a.method === "dir" || a.service === "road" ? "on" : ""}">Vol d'oiseau</button><button data-v="net" class="${a.method === "net" && a.service !== "road" ? "on" : ""}" ${a.service === "road" ? "disabled" : ""}>Réseau routier</button></div>
       <label class="field">Seuil : <b id="thrV">${fmt(a.threshold, 1)} km</b></label><input id="thr" type="range" min="0.5" max="30" step="0.5" value="${a.threshold}">
       <div class="meta">${a.service === "road" ? "Distance directe du point du douar à la route éligible la plus proche." : "Réseau : raccordement + plus court chemin sur les routes éligibles (mode route, sentiers exclus)."}</div></div></details>`;
  } else if (p === "resilience") {
    const r = state.res;
    html += `<div class="ptitle"><i data-lucide="shield-alert"></i>Résilience du réseau</div><div class="sub">Fermeture simulée d'un tronçon et recalcul des distances</div>
      <div class="card"><h4><i data-lucide="mouse-pointer-click"></i>1. Choisir un tronçon</h4>
        ${r.segment ? `<div class="kv"><span>Catégorie</span><span>${esc(r.segment.highway)}</span></div><div class="kv"><span>Nom / réf.</span><span>${esc(r.segment.name || r.segment.ref || "—")}</span></div>
          <div class="kv"><span>Longueur</span><span>${fmt(r.segment.length_m)} m</span></div><div class="kv"><span>Identifiant OSM</span><span>${esc(r.segment.osm)}</span></div>`
          : `<div class="meta">Cliquez sur une route de la carte (zoomez pour viser plus précisément).</div>`}</div>
      <div class="card"><h4><i data-lucide="sliders-horizontal"></i>2. Paramètres</h4><label class="field">Service suivi pour l'itinéraire et la liste</label>
        <div class="seg" id="resSvc"><button data-v="health" class="${r.service === "health" ? "on" : ""}">Santé</button><button data-v="school" class="${r.service === "school" ? "on" : ""}">Éducation</button></div></div>
      <button class="btn primary" id="runRes" ${!r.segment || r.busy || DATA.meta.engine !== "prêt" ? "disabled" : ""}><i data-lucide="${r.busy ? "loader" : "play"}"></i>${r.busy ? "Calcul en cours…" : "Simuler la fermeture"}</button>
      <button class="btn" id="resetRes"><i data-lucide="rotate-ccw"></i>Effacer la simulation</button>
      ${DATA.meta.engine !== "prêt" ? `<div class="callout">Moteur réseau : ${esc(DATA.meta.engine)}. Il se construit au démarrage du serveur (~20 s).</div>` : ""}
      <div class="callout">Simulation de vulnérabilité du réseau (OSM, routes éligibles), pas une prédiction d'événement. Temps de trajet non estimés (pas de vitesses défendables).</div>
      <div class="legend" style="position:static;box-shadow:none;margin-top:8px"><h5>Légende</h5>
        <div class="li"><span class="line-sample" style="border-color:#ef4444"></span>Tronçon fermé (simulation)</div><div class="li"><span class="line-sample" style="border-color:#F1F5F9"></span>Itinéraire actuel</div>
        <div class="li"><span class="line-sample" style="border-color:#2DD4BF;border-top-style:dashed"></span>Itinéraire alternatif</div><div class="li"><span class="dot" style="background:#f97316"></span>Douar dont la distance augmente</div>
        <div class="li"><span class="dot" style="background:#ef4444"></span>Douar qui perd l'accès</div></div>`;
  } else if (p === "simulation" || p === "optimisation") {
    html += `<div class="ptitle"><i data-lucide="${p === "simulation" ? "git-branch-plus" : "target"}"></i>${p === "simulation" ? "Simulation d'infrastructures" : "Optimisation des investissements"}</div>
      <div class="callout sim">Module non disponible : aucun calcul n'est encore branché. Les contrôles apparaîtront ici quand le moteur existera.</div>
      <div class="card"><h4><i data-lucide="list-checks"></i>Prévu</h4><div class="meta">${p === "simulation"
        ? "Tracer une liaison routière hypothétique entre deux points, améliorer un segment existant, tester un nouvel établissement, puis comparer avant / après (population bénéficiaire, distances, douars concernés)."
        : "Définir des objectifs (santé, éducation, isolement, réduction des distances) et des contraintes (longueur, relief), proposer des interventions et expliquer pourquoi elles sont retenues — sans budget en dirhams faute de coûts fiables."}</div></div>
      <div class="card"><h4><i data-lucide="circle-alert"></i>Prérequis</h4><div class="meta">Mode de déplacement, seuils et routes du RAI Proxy à décider en équipe ; terrain (MNT) ; validation des distances. Le moteur réseau (déjà utilisé par la page Résilience) servira de base.</div></div>`;
  } else if (p === "donnees") {
    html += `<div class="ptitle"><i data-lucide="database"></i>Qualité des données</div><div class="sub">Filtrer les anomalies</div>
      <label class="field">Source des coordonnées</label><select id="srcFilter"><option value="">Toutes</option><option value="osm">OpenStreetMap</option><option value="geonames">GeoNames</option><option value="aucune">Aucune</option></select>
      <label class="field">Type d'anomalie</label><select id="flagFilter"><option value="">Toutes</option><option value="shared_point">Point partagé</option><option value="far_from_fraction">Loin de sa fraction</option><option value="outside_rough_bbox">Hors emprise</option><option value="hors_commune_declaree">Hors commune déclarée</option></select>`;
  }
  el.innerHTML = html; icons(); mount(el, rows);
  if (el.querySelector("#selProv")) bindTerritory(el);
  const on = (sel, ev, fn) => { const x = el.querySelector(sel); if (x) x.addEventListener(ev, fn); };
  on("#popMin", "input", (e) => { state.popMin = +e.target.value; $("#popV").textContent = fmt(state.popMin); applyFilters(); });
  on("#indSel", "change", (e) => { state.indicator = e.target.value; applyFilters(); });
  on("#maxKm", "input", (e) => { const v = +e.target.value; state.maxKm = v > 0 ? v : null; $("#maxV").textContent = v > 0 ? fmt(v, 1) + " km" : "—"; applyFilters(); });
  on("#resetBtn", "click", resetFilters);
  on("#comInd", "change", (e) => { state.communeInd = e.target.value; applyFilters(); renderRight(); });
  el.querySelectorAll("#svcSeg button").forEach((b) => b.onclick = () => { state.access.service = b.dataset.v; if (b.dataset.v === "road") state.access.method = "dir"; renderLeft(); applyFilters(); renderRight(); });
  el.querySelectorAll("#methSeg button").forEach((b) => b.onclick = () => { if (b.disabled) return; state.access.method = b.dataset.v; renderLeft(); applyFilters(); renderRight(); });
  on("#thr", "input", (e) => { state.access.threshold = +e.target.value; $("#thrV").textContent = fmt(state.access.threshold, 1) + " km"; applyFilters(); renderRight(); });
  el.querySelectorAll("#resSvc button").forEach((b) => b.onclick = () => { state.res.service = b.dataset.v; renderLeft(); });
  on("#runRes", "click", runResilience);
  on("#resetRes", "click", () => { state.res = { ...state.res, segment: null, result: null }; clearResilience(); clearSelection(); renderLeft(); });
  on("#srcFilter", "change", renderDataPage); on("#flagFilter", "change", renderDataPage);
}
function refreshFacilities() { map.getSource("facilities").setData(facilitiesData()); renderLegend(); }
function resetFilters() {
  state.popMin = 0; state.maxKm = null; state.indicator = "s";
  Object.keys(state.layers.school).forEach((k) => (state.layers.school[k] = true)); Object.keys(state.layers.health).forEach((k) => (state.layers.health[k] = true));
  ROADS.forEach(([k]) => (state.layers.roads[k] = !["residential", "service", "other"].includes(k)));
  Object.assign(state.layers, { douars: true, provinces: true, communes: true });
  refreshFacilities(); setTerritory(null); toast("Filtres réinitialisés");
}
const accessInd = () => state.access.service === "road" ? "r" : (state.access.service === "school" ? "s" : "h") + (state.access.method === "dir" ? "d" : "");

// ------------------------------------------------------------------ légende
function renderLegend() {
  const el = $("#legend"), p = state.page;
  if (p === "donnees") { el.hidden = true; return; } el.hidden = false;
  if (p === "regionale") { const c = COMMUNE_IND[state.communeInd]; el.innerHTML = `<h5>${c.label}</h5>${legendRamp(c)}<div class="li"><span class="dot" style="background:#7f8a9e"></span>pas de douar localisé</div>`; return; }
  if (p === "resilience") { el.innerHTML = `<h5>Réseau routier</h5>${ROADS.slice(0, 5).map(([, l, c]) => `<div class="li"><span class="line-sample" style="border-color:${c}"></span>${l}</div>`).join("")}`; return; }
  const ind = p === "accessibilite" ? accessInd() : state.indicator, c = INDICATORS[ind];
  el.innerHTML = `<h5>${c.label}</h5>${legendRamp(c)}<div class="li"><span class="dot" style="background:#7f8a9e"></span>sans distance calculée</div>
    ${p === "accessibilite" ? `<div class="li">Douars sous le seuil : estompés</div>` : ""}
    <div class="li"><span class="dot" style="background:var(--edu);border:1px solid #fff"></span>École</div><div class="li"><span class="dot" style="background:var(--health);border:1px solid #fff"></span>Établissement de santé</div>
    <div class="li"><span class="dot" style="background:rgba(20,184,166,.3);border:1px solid #2DD4BF"></span>Groupe d'établissements</div>
    <div class="li"><span class="line-sample" style="border-color:#2DD4BF"></span>Limite de province</div>`;
}

// ------------------------------------------------------------------ panneau droit
function kv(k, v) { return `<div class="kv"><span>${k}</span><span>${v}</span></div>`; }
async function renderRight() {
  const el = $("#rightContent"), p = state.page, s = state.selected;
  if (p === "donnees") { el.innerHTML = ""; return; }
  if (p === "simulation" || p === "optimisation") {
    el.innerHTML = `<div class="empty"><i data-lucide="flask-conical"></i><h3>Non disponible</h3><p>Aucun scénario n'est calculé pour l'instant : rien n'est affiché plutôt que des chiffres de démonstration.</p></div>`;
    return icons();
  }
  if (p === "resilience" && !s) return renderResilienceRight(el);
  if (s?.type === "douar") return renderDouar(el, s.data);
  if (s?.type === "facility") return renderFacility(el, s.data);
  if (s?.type === "road") return renderRoad(el, s.data);
  if (p === "accessibilite") return renderAccessRight(el);
  const q = new URLSearchParams(); if (state.province) q.set("province", state.province); if (state.commune) q.set("commune", state.commune);
  el.innerHTML = '<div class="meta">Chargement…</div>';
  const sm = await api(`/summary?${q}`);
  const title = state.commune ? (DATA.communes.features.find((f) => f.properties.code === state.commune)?.properties.name || "Commune") : (state.province || "Région Tanger-Tétouan-Al Hoceïma");
  const rai = DATA.meta.rai_proxy_pct;
  let extra = "";
  if (p === "regionale") {
    const ind = state.communeInd, c = COMMUNE_IND[ind];
    const rows = DATA.communes.features.map((f) => f.properties).filter((x) => (!state.province || x.province === state.province) && x[ind] !== null && x[ind] !== undefined)
      .sort((a, b) => b[ind] - a[ind]).slice(0, 10);
    extra = `<div class="card"><h4><i data-lucide="list-ordered"></i>Communes les moins bien placées</h4><div class="meta" style="margin-bottom:6px">${c.label}</div>
      <div class="list"><table><tr><th>Commune</th><th>Province</th><th>${c.unit}</th></tr>${rows.map((x) => `<tr class="click" data-code="${x.code}" data-prov="${esc(x.province)}"><td>${esc(x.name || x.name_ar)}</td><td>${esc(x.province)}</td><td class="num">${fmt(x[ind], 1)}</td></tr>`).join("")}</table></div></div>`;
  } else {
    const ind = state.indicator, conf = INDICATORS[ind];
    const vals = DATA.douars.features.map((f) => f.properties).filter((x) => (!state.province || x.p === state.province) && (!state.commune || x.cc === state.commune));
    const cls = [0, 0, 0, 0, 0, 0];
    vals.forEach((x) => { const v = x[ind]; if (v === null) cls[5]++; else cls[conf.stops.findIndex((t) => v < t) === -1 ? 4 : conf.stops.findIndex((t) => v < t)]++; });
    const lab = ["< " + conf.stops[0], `${conf.stops[0]}–${conf.stops[1]}`, `${conf.stops[1]}–${conf.stops[2]}`, `${conf.stops[2]}–${conf.stops[3]}`, "≥ " + conf.stops[3], "sans distance"];
    extra = `<div class="card bars"><h4><i data-lucide="chart-no-axes-column"></i>Douars par classe</h4><div class="meta" style="margin-bottom:4px">${conf.label} (${conf.unit})</div>
      ${cls.map((n, i) => `<div class="bar"><span>${lab[i]}</span><div class="track"><div class="fill" style="width:${vals.length ? (100 * n / vals.length) : 0}%;background:${RAMP[i] || "#7f8a9e"}"></div></div><span>${fmt(n)}</span></div>`).join("")}</div>`;
  }
  el.innerHTML = `<div class="ptitle"><i data-lucide="map-pin"></i>${esc(title)}</div><div class="sub">${state.commune ? esc(state.province) : "Synthèse du territoire"} · RGPH 2024</div>
    <div class="grid2"><div class="stat"><small>Population des douars</small><b>${fmt(sm.population)}</b><div class="note">rurale, hors centres urbains</div></div>
      <div class="stat"><small>Douars</small><b>${fmt(sm.n_douars)}</b><div class="note">${fmt(sm.n_located)} localisés</div></div>
      <div class="stat"><small>Couverture géographique</small><b>${fmt(100 * sm.pop_located / Math.max(sm.population, 1), 0)} %</b><div class="note">de la population localisée</div></div>
      <div class="stat"><small>RAI Proxy à 2 km</small><b>${!state.province && !state.commune && rai[2000] !== undefined ? fmt(Math.floor(rai[2000] * 10) / 10, 1) + " %" : '<span class="na">Non disponible</span>'}</b><div class="note">non officiel · région</div></div></div>
    <div class="card"><h4><i data-lucide="activity"></i>Accessibilité (douars localisés)</h4>
      ${kv("Distance réseau médiane — école", km(sm.school.median_net_km))}${kv("Distance réseau médiane — santé", km(sm.health.median_net_km))}
      ${kv(`Population au-delà de ${fmt(sm.school.threshold_km)} km (école)`, fmt(sm.school.pop_far))}${kv(`Population au-delà de ${fmt(sm.health.threshold_km)} km (santé)`, fmt(sm.health.pop_far))}
      ${kv("Distance médiane à une route éligible", km(sm.road_median_km))}</div>${extra}
    <div class="callout">Seuils = paramètres d'analyse, pas des normes. Santé : listes officielles à Chefchaouen, OpenStreetMap ailleurs (couverture inégale).</div>`;
  icons();
  el.querySelectorAll("tr.click[data-code]").forEach((tr) => tr.onclick = () => setTerritory(tr.dataset.prov, tr.dataset.code));
}

function renderDouar(el, d) {
  const C = d.computed, D = d.declared, loc = d.location;
  const status = { probable: ["probable", "warn"], approximate: ["approximatif", "warn"], confirmed: ["confirmé", "off"], unmatched: ["non localisé", "bad"] }[loc.status] || [loc.status, ""];
  const cmp = state.compare && state.compare.key !== d.key ? state.compare : null;
  const row = (label, decl, calc) => `<tr><td>${label}</td><td>${decl}</td><td>${calc}</td>${cmp ? `<td>${cmp.row(label)}</td>` : ""}</tr>`;
  const dkm = (v) => v === null ? '<span class="na">—</span>' : fmt(v, 2);
  const ckm = (v) => v === null || v === undefined ? '<span class="na">—</span>' : fmt(v, 2);
  const rowsDef = [["Route goudronnée", dkm(D.paved_road), "—"], ["Piste carrossable", dkm(D.drivable_road), "—"], ["Route éligible (directe)", "—", ckm(C.road_direct_km)],
    ["École primaire", dkm(D.primary_school), ckm(C.school.network_km)], ["Collège", dkm(D.middle_school), "—"], ["Lycée", dkm(D.high_school), "—"], ["Établissement de santé", dkm(D.health_centre), ckm(C.health.network_km)]];
  el.innerHTML = `<div style="display:flex;align-items:start;gap:8px"><div style="flex:1"><div class="title-ar">${esc(d.name)}</div>
      <div class="meta">Code HCP ${esc(d.code)} · ${esc(d.province)} · ${esc(d.commune || d.commune_ar)} · <span class="ar">${esc(d.fraction_ar)}</span></div></div>
      <button class="icon-btn" id="closeSel" title="Fermer" aria-label="Fermer la fiche"><i data-lucide="x"></i></button></div>
    <div class="grid2" style="margin-top:10px"><div class="stat"><small>Population</small><b>${fmt(d.population)}</b></div><div class="stat"><small>Ménages</small><b>${fmt(d.households)}</b></div></div>
    ${kv("Type de douar", { grouped: "groupé", split: "éclaté", dispersed: "dispersé" }[d.type] || d.type)}
    <div class="card" style="margin-top:10px"><h4><i data-lucide="route"></i>Accessibilité aux services (km)</h4>
      <table class="svc"><tr><th>Service</th><th>Déclaré HCP</th><th>Calculé réseau</th>${cmp ? `<th class="ar">${esc(cmp.name)}</th>` : ""}</tr>${rowsDef.map((r) => row(...r)).join("")}</table>
      <div class="meta" style="margin-top:6px">Déclaré : distances du RGPH 2024 (méthode non documentée${D.suppressed ? ", profil supprimé par le HCP" : ""}). Calculé : réseau OSM depuis le point du douar.</div></div>
    <div class="card"><h4><i data-lucide="building-2"></i>Établissements les plus proches (réseau)</h4>
      ${["school", "health"].map((s) => { const n = C[s].nearest; return kv(s === "school" ? "École" : "Santé", n ? `${esc(n.name || "(sans nom)")} <span class="badge">${esc(n.source)}</span>` : '<span class="na">Non disponible</span>'); }).join("")}
      ${kv("Ratio de détour école / santé", `${C.school.detour === null ? "—" : fmt(C.school.detour, 2)} / ${C.health.detour === null ? "—" : fmt(C.health.detour, 2)}`)}</div>
    <button class="btn primary" id="aNear" ${d.located ? "" : "disabled"}><i data-lucide="locate-fixed"></i>Voir les services à proximité</button>
    <button class="btn" id="aRoute" ${d.located && DATA.meta.engine === "prêt" ? "" : "disabled"}><i data-lucide="route"></i>Afficher l'itinéraire (école et santé)</button>
    <button class="btn" id="aCmp"><i data-lucide="git-compare"></i>${state.compare?.key === d.key ? "Douar de référence pour la comparaison" : "Comparer avec un autre douar"}</button>
    <button class="btn sim" disabled title="Module de simulation non disponible"><i data-lucide="flask-conical"></i>Simuler une intervention</button>
    <div class="meta" style="margin-top:10px">Coordonnées : ${esc(loc.source || "aucune")} · statut <span class="badge ${status[1]}">${esc(status[0])}</span> · revue : ${esc(loc.review || "—")}</div>`;
  icons();
  $("#closeSel").onclick = clearSelection;
  $("#aNear").onclick = () => { state.layers.school = Object.fromEntries(Object.keys(LABELS.school).map((k) => [k, true])); state.layers.health = Object.fromEntries(Object.keys(LABELS.health).map((k) => [k, true])); refreshFacilities(); map.flyTo({ center: [d.lon, d.lat], zoom: 12.5 }); };
  $("#aRoute").onclick = () => showRoutes(d);
  $("#aCmp").onclick = () => { state.compare = { key: d.key, name: d.name, row: (l) => (rowsDef.find((r) => r[0] === l) || [, "—", "—"]).slice(1).filter((x) => x !== "—").join(" / ") || "—" }; toast("Douar de référence enregistré : sélectionnez-en un autre."); renderDouar(el, d); };
}
async function showRoutes(d) {
  try {
    const [s, h] = await Promise.all([api(`/route/${d.key}?service=school`), api(`/route/${d.key}?service=health`)]);
    const feats = [[s, "#3B82F6"], [h, "#EF4444"]].filter(([r]) => r.path).map(([r, color]) => ({ type: "Feature", properties: { color }, geometry: { type: "LineString", coordinates: r.path } }));
    map.getSource("path").setData({ type: "FeatureCollection", features: feats });
    if (feats.length) map.fitBounds(bboxOf(feats), { padding: 60, duration: 700 });
    toast(feats.length ? "Itinéraires calculés sur le réseau (bleu : école, rouge : santé)" : "Aucun itinéraire réseau pour ce douar");
  } catch (e) { toast(e.message, true); }
}
function renderFacility(el, f) {
  el.innerHTML = `<div style="display:flex;gap:8px;align-items:start"><div style="flex:1"><div class="ptitle" style="margin:0"><i data-lucide="${f.t === "school" ? "graduation-cap" : "hospital"}"></i>${esc(f.n || "(sans nom)")}</div>
      <div class="meta">${f.t === "school" ? "Établissement scolaire" : "Établissement de santé"} · ${esc(LABELS[f.t][f.g] || f.g)}</div></div><button class="icon-btn" id="closeSel" aria-label="Fermer"><i data-lucide="x"></i></button></div>
    <div class="card" style="margin-top:10px">${kv("Catégorie (source)", esc(f.cat || "Non précisée"))}${kv("Source", esc(f.src === "official" ? "Liste officielle (data.gov.ma)" : "OpenStreetMap"))}
      ${kv("Statut de localisation", `<span class="badge ${f.st === "confirme" ? "off" : "warn"}">${esc(f.st)}</span>`)}${kv("Coordonnées", `${fmt(f.coords[1], 5)}, ${fmt(f.coords[0], 5)}`)}
      ${kv("Identifiant", esc(f.id))}</div>
    <div class="card"><h4><i data-lucide="users"></i>Douars desservis (calcul réseau)</h4>${kv("Douars dont c'est l'établissement le plus proche", fmt(f.served))}${kv("Population de ces douars", fmt(f.servedPop))}
      <div class="meta">Capacité, effectifs et lits : non disponibles (non inventés). Présence dans la source ≠ établissement ouvert.</div></div>`;
  icons(); $("#closeSel").onclick = clearSelection;
}
function renderRoad(el, r) {
  el.innerHTML = `<div style="display:flex;gap:8px;align-items:start"><div style="flex:1"><div class="ptitle" style="margin:0"><i data-lucide="route"></i>${esc(r.name || r.ref || "Tronçon sans nom")}</div>
      <div class="meta">Tronçon OSM ${esc(r.osm)}</div></div><button class="icon-btn" id="closeSel" aria-label="Fermer"><i data-lucide="x"></i></button></div>
    <div class="card" style="margin-top:10px">${kv("Catégorie (highway)", esc(r.highway))}${kv("Longueur", fmt(r.length_m) + " m")}${kv("Référence", esc(r.ref || "—"))}
      ${kv("Revêtement", r.surface ? esc(r.surface) : '<span class="na">Non renseigné</span>')}${kv("Type de piste", r.tracktype ? esc(r.tracktype) : '<span class="na">—</span>')}
      ${kv("Dans le réseau de calcul", r.eligible ? "oui" : "non (classe non éligible)")}</div>
    <button class="btn primary" id="toRes" ${r.eligible ? "" : "disabled"}><i data-lucide="shield-alert"></i>Simuler la fermeture de ce tronçon</button>`;
  icons(); $("#closeSel").onclick = clearSelection;
  $("#toRes").onclick = () => { state.res.segment = r; state.res.result = null; location.hash = "#resilience"; };
}
function renderAccessRight(el) {
  const ind = accessInd(), t = state.access.threshold;
  const rows = DATA.douars.features.map((f) => f.properties).filter((x) => (!state.province || x.p === state.province) && (!state.commune || x.cc === state.commune));
  const far = rows.filter((x) => x[ind] !== null && x[ind] > t), none = rows.filter((x) => x[ind] === null);
  const sortKey = state.access.sort === "pop" ? "pop" : ind;
  const list = [...far].sort((a, b) => b[sortKey] - a[sortKey]).slice(0, 150);
  el.innerHTML = `<div class="ptitle"><i data-lucide="route"></i>Au-delà de ${fmt(t, 1)} km</div><div class="sub">${INDICATORS[ind].label} · ${esc(state.province || "région TTA")}</div>
    <div class="grid2"><div class="stat"><small>Douars concernés</small><b>${fmt(far.length)}</b><div class="note">sur ${fmt(rows.length)} localisés</div></div>
      <div class="stat"><small>Population concernée</small><b>${fmt(far.reduce((a, x) => a + x.pop, 0))}</b><div class="note">${fmt(100 * far.reduce((a, x) => a + x.pop, 0) / Math.max(rows.reduce((a, x) => a + x.pop, 0), 1), 1)} % des douars localisés</div></div></div>
    ${none.length ? `<div class="meta" style="margin-bottom:8px">${fmt(none.length)} douar(s) sans distance calculée (non comptés).</div>` : ""}
    <div class="card"><h4><i data-lucide="list"></i>Douars les moins bien desservis</h4>
      <div class="list" style="max-height:calc(100vh - 380px)"><table><tr><th data-s="dist">Distance ▾</th><th>Douar</th><th data-s="pop">Pop. ▾</th></tr>
      ${list.map((x) => `<tr class="click" data-k="${x.k}"><td class="num">${fmt(x[ind], 1)}</td><td><span class="ar">${esc(x.n)}</span><br><small class="meta">${esc(x.c)}</small></td><td class="num">${fmt(x.pop)}</td></tr>`).join("")}</table></div></div>`;
  icons();
  el.querySelectorAll("tr.click").forEach((tr) => tr.onclick = () => selectDouar(tr.dataset.k));
  el.querySelectorAll("th[data-s]").forEach((th) => th.onclick = () => { state.access.sort = th.dataset.s; renderAccessRight(el); });
}

// ------------------------------------------------------------------ résilience
function clearResilience() {
  ["res-closed", "res-route", "res-aff"].forEach((s) => map.getSource(s)?.setData({ type: "FeatureCollection", features: [] }));
}
async function runResilience() {
  const r = state.res; if (!r.segment) return;
  r.busy = true; renderLeft();
  try {
    const res = await api("/resilience", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ segments: [r.segment.i], service: r.service }) });
    r.result = res;
    const seg = DATA.roads.features.find((f) => f.properties.i === r.segment.i);
    map.getSource("res-closed").setData({ type: "FeatureCollection", features: seg ? [seg] : [] });
    map.getSource("res-aff").setData({ type: "FeatureCollection", features: res.affected.filter((a) => a.lon !== null).map((a) => ({ type: "Feature", properties: a, geometry: { type: "Point", coordinates: [a.lon, a.lat] } })) });
    const rf = [];
    if (res.route?.before) rf.push({ type: "Feature", properties: { kind: "before" }, geometry: { type: "LineString", coordinates: res.route.before } });
    if (res.route?.after) rf.push({ type: "Feature", properties: { kind: "after" }, geometry: { type: "LineString", coordinates: res.route.after } });
    map.getSource("res-route").setData({ type: "FeatureCollection", features: rf });
    const all = [...(seg ? [seg] : []), ...rf];
    if (all.length) map.fitBounds(bboxOf(all), { padding: 60, duration: 700 });
    state.selected = null; toast("Simulation terminée");
  } catch (e) { toast(e.message, true); }
  r.busy = false; renderLeft(); renderRight();
}
function renderResilienceRight(el) {
  const r = state.res.result;
  if (!r) { el.innerHTML = `<div class="empty"><i data-lucide="shield-alert"></i><h3>Analyse de la coupure</h3><p>Sélectionnez un tronçon sur la carte puis lancez la simulation. Les distances vers l'école et la santé sont recalculées pour tous les douars localisés.</p></div>`; return icons(); }
  const S = r.services, svc = state.res.service;
  const block = (k, label) => { const x = S[k]; return `<div class="card"><h4><i data-lucide="${k === "school" ? "graduation-cap" : "hospital"}"></i>${label}</h4>
    ${kv("Douars dont la distance augmente", fmt(x.douars_longer))}${kv("Douars qui perdent l'accès", fmt(x.douars_lost))}${kv("Population affectée", fmt(x.population_affected))}
    ${kv("Allongement moyen", x.douars_longer ? fmt(x.mean_extra_km, 2) + " km" : "—")}${kv("Allongement maximal", x.douars_longer ? fmt(x.max_extra_km, 2) + " km" : "—")}</div>`; };
  const none = !S.school.douars_longer && !S.school.douars_lost && !S.health.douars_longer && !S.health.douars_lost;
  el.innerHTML = `<div class="ptitle"><i data-lucide="shield-alert"></i>Analyse de la coupure</div><div class="sub">Tronçon ${esc(state.res.segment?.name || state.res.segment?.ref || state.res.segment?.osm)} fermé (simulation)</div>
    ${none ? `<div class="callout">Aucun douar n'est affecté : un itinéraire de même longueur existe, ou le tronçon n'est utilisé par aucun plus court chemin.</div>` : ""}
    ${block("health", "Accès à la santé")}${block("school", "Accès à l'éducation")}
    ${r.route ? `<div class="card"><h4><i data-lucide="route"></i>Itinéraire alternatif</h4>${kv("Douar le plus peuplé affecté", `<span class="ar">${esc(r.route.douar)}</span>`)}<div class="meta">Blanc : itinéraire actuel · turquoise pointillé : itinéraire après coupure (${svc === "health" ? "santé" : "école"}).</div></div>` : ""}
    ${r.affected.length ? `<div class="card"><h4><i data-lucide="list"></i>Douars affectés (${svc === "health" ? "santé" : "école"})</h4><div class="list"><table><tr><th>Douar</th><th>Avant</th><th>Après</th><th>Pop.</th></tr>
      ${r.affected.slice(0, 100).map((a) => `<tr class="click" data-k="${a.k}"><td><span class="ar">${esc(a.n)}</span></td><td class="num">${fmt(a.before_km, 1)}</td><td class="num">${a.lost ? '<span class="badge bad">perdu</span>' : fmt(a.after_km, 1)}</td><td class="num">${fmt(a.pop)}</td></tr>`).join("")}</table></div></div>` : ""}`;
  icons();
  el.querySelectorAll("tr.click").forEach((tr) => tr.onclick = () => selectDouar(tr.dataset.k));
}

// ------------------------------------------------------------------ page Données
async function renderDataPage() {
  const el = $("#dataPage");
  if (!DATA.quality) DATA.quality = await api("/quality");
  const q = DATA.quality, c = q.counts;
  const src = $("#srcFilter")?.value || "", flag = $("#flagFilter")?.value || "";
  const an = q.anomalies.filter((a) => (!src || a.src === src) && (!flag || a.flags.includes(flag)));
  const stat = (l, v, n = "") => `<div class="stat"><small>${l}</small><b>${v}</b><div class="note">${n}</div></div>`;
  el.innerHTML = `<h2>Qualité des données</h2><p class="lead">Critères explicites et vérifiables — pas de score de confiance composite.</p>
    <div class="kpis">${stat("Douars recensés (RGPH 2024)", fmt(c.recenses))}${stat("Géolocalisés", fmt(c.geolocalises), "points candidats Mission 1")}${stat("Coordonnées validées", fmt(c.valides), "revue QGIS non faite")}
      ${stat("Coordonnées manquantes", fmt(c.manquants))}${stat("Couverture pondérée", fmt(c.pop_coverage_pct, 1) + " %", "population des douars localisés")}</div>
    <div class="data-grid"><div><div class="card"><h4><i data-lucide="triangle-alert"></i>Anomalies géographiques à examiner (${fmt(an.length)})</h4>
        <div class="list"><table><tr><th>Douar</th><th>Commune</th><th>Province</th><th>Source</th><th>Signaux</th></tr>
        ${an.map((a) => `<tr class="click" data-k="${a.k}"><td class="ar">${esc(a.n)}</td><td>${esc(a.c)}</td><td>${esc(a.p)}</td><td>${esc(a.src)}</td><td>${a.flags.map((f) => `<span class="badge warn">${esc(f.replaceAll("_", " "))}</span>`).join(" ")}</td></tr>`).join("") || '<tr><td colspan="5" class="meta">Aucune anomalie pour ces filtres.</td></tr>'}</table></div></div>
      <div class="card"><h4><i data-lucide="clipboard-check"></i>Contrôles du pipeline</h4><div class="list"><table><tr><th>Contrôle</th><th>Statut</th><th>N</th><th>Détail</th></tr>
        ${q.pipeline_checks.map((x) => `<tr><td>${esc(x.check)}</td><td><span class="badge ${x.status === "OK" ? "off" : "warn"}">${esc(x.status)}</span></td><td class="num">${fmt(x.n_issues)}</td><td class="meta">${esc(x.detail)}</td></tr>`).join("")}</table></div></div></div>
      <div><div class="card"><h4><i data-lucide="map-pin"></i>Localisation des douars</h4>${Object.entries(q.by_status).map(([k, v]) => kv(esc(k), fmt(v))).join("")}<div style="height:8px"></div>${Object.entries(q.by_source).map(([k, v]) => kv("source " + esc(k), fmt(v))).join("")}</div>
        <div class="card"><h4><i data-lucide="building-2"></i>Établissements par source et statut</h4><div class="list"><table><tr><th>Type</th><th>Source</th><th>Statut</th><th>N</th></tr>
          ${q.facilities.map((x) => `<tr><td>${x.facility_type === "school" ? "École" : "Santé"}</td><td>${esc(x.source)}</td><td>${esc(x.geoloc_status)}</td><td class="num">${fmt(x.n)}</td></tr>`).join("")}</table></div></div>
        <div class="card"><h4><i data-lucide="book-open"></i>Sources</h4>${q.sources.map((s) => `<div class="kv"><span>${esc(s.name)}<br><small>${esc(s.licence)}</small></span><span>${esc(s.date)}</span></div>`).join("")}</div></div></div>`;
  icons();
  el.querySelectorAll("tr.click").forEach((tr) => tr.onclick = () => { location.hash = "#carte"; setTimeout(() => selectDouar(tr.dataset.k), 50); });
}

// ------------------------------------------------------------------ recherche
function wireSearch(input, box) {
  let t;
  input.addEventListener("input", () => {
    clearTimeout(t);
    t = setTimeout(async () => {
      const q = input.value.trim(); if (q.length < 2) { box.hidden = true; return; }
      const res = await api(`/search?q=${encodeURIComponent(q)}`);
      box.innerHTML = res.length ? res.map((r) => `<button data-k="${r.k}"><span class="ar">${esc(r.n)}</span><small>${esc(r.c)} · ${esc(r.p)}${r.located ? "" : " · non localisé"}</small></button>`).join("") : '<div class="meta" style="padding:8px">Aucun douar trouvé</div>';
      box.hidden = false;
      box.querySelectorAll("button").forEach((b) => b.onclick = () => { box.hidden = true; input.value = ""; if (state.page === "donnees") location.hash = "#carte"; selectDouar(b.dataset.k); });
    }, 220);
  });
  input.addEventListener("keydown", (e) => { if (e.key === "Escape") box.hidden = true; });
}

// ------------------------------------------------------------------ navigation
function route() {
  const page = (location.hash || "#carte").slice(1);
  state.page = ["carte", "regionale", "accessibilite", "simulation", "optimisation", "resilience", "donnees"].includes(page) ? page : "carte";
  document.querySelectorAll(".nav a").forEach((a) => a.classList.toggle("active", a.dataset.page === state.page));
  $("#dataPage").hidden = state.page !== "donnees";
  if (state.page === "resilience" && state.selected?.type !== "road") state.selected = null;
  if (state.page !== "resilience") clearResilience(); else if (state.res.segment) map.setFilter("sel-road", ["==", ["get", "i"], state.res.segment.i]);
  renderLeft(); applyFilters(); renderRight();
  if (state.page === "donnees") renderDataPage();
}

document.querySelectorAll(".collapse").forEach((b) => b.onclick = () => { $("#" + b.dataset.target).classList.toggle("collapsed"); setTimeout(() => map.resize(), 220); });
document.querySelectorAll(".basemaps button").forEach((b) => b.onclick = () => setBase(b.dataset.base));
$("#themeBtn").onclick = () => { const r = document.documentElement; r.dataset.theme = r.dataset.theme === "light" ? "dark" : "light"; setBase(state.basemap); };
wireSearch($("#globalSearch"), $("#searchResults"));
document.addEventListener("click", (e) => { if (!e.target.closest(".search")) $("#searchResults").hidden = true; });
icons();

(async function init() {
  $("#rightContent").innerHTML = '<div class="meta">Chargement des données…</div>';
  try {
    const [meta, douars, facilities, communes, provinces, roads] = await Promise.all(["/meta", "/douars", "/facilities", "/communes", "/provinces", "/roads"].map((p) => api(p)));
    Object.assign(DATA, { meta, douars, facilities, communes, provinces, roads });
    const b = $("#dataBadge"); b.textContent = `Données ${meta.run.data_mode === "REEL" ? "réelles" : "SYNTHÉTIQUES"} · ${meta.run.run_at_utc.slice(0, 10)}`;
    b.className = "chip " + (meta.run.data_mode === "REEL" ? "ok" : "warn");
    const go = () => { addLayers(); map.fitBounds(bboxOf(provinces.features), { padding: 30, duration: 0 }); window.addEventListener("hashchange", route); route(); };
    map.loaded() ? go() : map.on("load", go);
    if (meta.engine !== "prêt") pollEngine();
  } catch (e) { $("#rightContent").innerHTML = `<div class="empty"><h3>Données indisponibles</h3><p>${esc(e.message)}</p><p class="meta">Lancer le pipeline en mode real puis redémarrer l'API.</p></div>`; }
})();
async function pollEngine() {
  const m = await api("/meta"); DATA.meta.engine = m.engine; DATA.meta.engine_error = m.engine_error;
  if (m.engine === "en préparation") return setTimeout(pollEngine, 3000);
  if (state.page === "resilience") renderLeft();
  if (state.selected?.type === "douar") renderRight();
}
