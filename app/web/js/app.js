// RifAccess — interface cartographique (MapLibre GL JS, sans build). Données : API FastAPI (/api), jamais inventées.
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const fmt = (v, d = 0) => (v === null || v === undefined || Number.isNaN(v)) ? "—" : new Intl.NumberFormat("fr-FR", { minimumFractionDigits: d, maximumFractionDigits: d }).format(v);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const NA = '<span class="na">Non disponible</span>';
const kmv = (v, d = 1) => (v === null || v === undefined) ? NA : `${fmt(v, d)} <small>km</small>`;
const median = (a) => { const s = a.filter((x) => x !== null && x !== undefined).sort((x, y) => x - y); if (!s.length) return null; const m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
const EMPTY = { type: "FeatureCollection", features: [] };

async function api(path, opts) {
  const r = await fetch(`/api${path}`, opts);
  if (!r.ok) { let m = r.statusText; try { m = (await r.json()).detail || m; } catch (_) {} throw new Error(m); }
  return r.json();
}
function toast(msg, err = false) {
  const t = $("#toast"); t.textContent = msg; t.className = "toast" + (err ? " err" : ""); t.hidden = false;
  clearTimeout(toast._t); toast._t = setTimeout(() => (t.hidden = true), 3200);
}
const progress = (on) => { $("#progress").hidden = !on; };

// ------------------------------------------------------------------ configuration et état
const SUB = {
  edu: { primaire: "Écoles primaires", college: "Collèges", lycee: "Lycées", non_precise: "Non classés (OSM)" },
  health: { hopital: "Hôpitaux", centre: "Centres de santé", dispensaire: "Dispensaires", autre: "Autres", non_precise: "Non classés (OSM)" },
  roads: { major: "Voies express et routes principales", secondary: "Routes régionales", tertiary: "Routes provinciales", local: "Routes locales et pistes", other: "Autres voies (non utilisées)" },
};
const ROAD_GROUPS = { major: ["trunk", "primary"], secondary: ["secondary"], tertiary: ["tertiary"], local: ["unclassified", "residential", "service", "track"] };
// distance : du proche (sable) au lointain (lie-de-vin), à la manière des cartes de temps de trajet du Malaria Atlas Project
const RAMP = ["#fbefd5", "#f2c88b", "#e0894f", "#b9473a", "#6e2234"];
const SEQ_GREEN = ["#e6efe9", "#bcd6c6", "#86b59b", "#4f8c6c", "#24603f"];
const SEQ_POPULATION = ["#f1eee8", "#d9d3c7", "#b7ae9e", "#8b8171", "#5d5446"];
const NO_DATA = "#b8b2a6";
const COL = { edu: "#4f46a0", health: "#0e7c6b", accent: "#c2522d", ink: "#17191c", paper: "#f5f3ee", alert: "#b42318" };
const INDICATORS = {
  s: { label: "Distance réseau — école", stops: [2, 5, 10, 20], unit: "km" }, h: { label: "Distance réseau — santé", stops: [2, 5, 10, 20], unit: "km" },
  sd: { label: "Distance à vol d'oiseau — école", stops: [2, 5, 10, 20], unit: "km" }, hd: { label: "Distance à vol d'oiseau — santé", stops: [2, 5, 10, 20], unit: "km" },
  r: { label: "Distance à une route éligible", stops: [0.5, 1, 2, 5], unit: "km" },
};
const REGION_IND = {
  school: { label: "Accessibilité à l'éducation", seg: "École", prop: "school_med_km", stops: [2, 4, 6, 10], unit: "km", ramp: RAMP, douar: "s",
            def: "Distance médiane par la route des douars localisés de la commune vers l'école la plus proche (listes officielles à Chefchaouen, OpenStreetMap ailleurs ; les unités satellites ne sont pas recensées).", worst: "desc" },
  health: { label: "Accessibilité à la santé", seg: "Santé", prop: "health_med_km", stops: [5, 10, 20, 35], unit: "km", ramp: RAMP, douar: "h",
            def: "Distance médiane par la route vers l'établissement de santé le plus proche. Listes officielles à Chefchaouen ; ailleurs, OpenStreetMap ne recense qu'une partie des centres de santé : les distances y sont des majorants, à lire avec l'indicateur « Santé HCP ».", worst: "desc" },
  hcp_health: { label: "Santé : distance déclarée au RGPH 2024", seg: "Santé HCP", prop: "hcp_health_med_km", provKey: "hcp_health_med_km", stops: [3, 6, 9, 12], unit: "km", ramp: RAMP,
            def: "Distance moyenne des logements du douar au centre de santé, déclarée au RGPH 2024 (HCP) ; médiane des douars de la commune dont le profil est publié. Donnée officielle, tous douars confondus.", worst: "desc" },
  paved: { label: "Route goudronnée à moins de 2 km", seg: "Route goudronnée", prop: "hcp_paved_2km_pct", provKey: "hcp_paved_2km_pct", stops: [40, 60, 80, 95], unit: "%", ramp: SEQ_GREEN,
            def: "Part de la population des douars dont la distance moyenne déclarée au RGPH 2024 vers une route goudronnée est d'au plus 2 km : la définition du RAI (ODD 9.1.1) appliquée aux données officielles du HCP.", worst: "asc" },
  population: { label: "Population des douars", seg: "Population", prop: "population", stops: [5000, 10000, 15000, 25000], unit: "hab.", ramp: SEQ_POPULATION,
                def: "Population RGPH 2024 des douars de la commune (rurale, hors centres urbains).", worst: "desc" },
  coverage: { label: "Couverture des données", seg: "Couverture", prop: "coverage_pct", stops: [40, 60, 80, 95], unit: "%", ramp: SEQ_GREEN,
              def: "Part des douars de la commune qui ont un point (OpenStreetMap ou GeoNames).", worst: "asc" },
};
const state = {
  page: "regionale", province: null, commune: null, selected: null, basemap: "standard", pitched: false,
  popMin: 0, maxKm: null, indicator: "s", regionInd: "paved", openSub: null,
  layers: { edu: true, health: true, douars: true, roads: true, access: false, terrain: true, limits: true,
            sub: { edu: Object.fromEntries(Object.keys(SUB.edu).map((k) => [k, true])), health: Object.fromEntries(Object.keys(SUB.health).map((k) => [k, true])),
                   roads: { major: true, secondary: true, tertiary: true, local: true, other: false }, provinces: true, communes: true },
            surface: false, surfaceOpacity: 0.65, hillshade: 0.35 },
  opts: { labels: true, mask: true, locator: true },
  access: { service: "school", method: "net", threshold: 5, page: 0, sort: "dist" },
  res: { segment: null, service: "health", result: null, busy: false, douar: null },
  dataTab: "couverture", dataPage: 0,
};
const DATA = {};
// libellés lisibles des codes de statut et de source (les codes restent dans l'API)
const LABEL = { probable: "probable", approximate: "approximatif", unmatched: "sans point", confirmed: "confirmé", hcp_official: "officiel HCP",
  osm: "OpenStreetMap", geonames: "GeoNames", other: "autre source", aucune: "aucune", official: "liste officielle",
  confirme: "confirmé", approximatif: "approximatif", osm_unverified: "non vérifié", unknown: "inconnu" };
const lab = (k) => LABEL[k] || k;

// ------------------------------------------------------------------ carte et fonds
const ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services";
const map = new maplibregl.Map({
  container: "map", bounds: [[-6.3, 34.45], [-3.75, 35.95]], fitBoundsOptions: { padding: 30 }, minZoom: 5.5, maxZoom: 17, maxPitch: 70, attributionControl: false,
  style: { version: 8, glyphs: `${location.origin}/vendor/glyphs/{fontstack}/{range}.pbf`, sources: {
    sat: { type: "raster", tiles: [`${ESRI}/World_Imagery/MapServer/tile/{z}/{y}/{x}`], tileSize: 256, maxzoom: 18, attribution: "Imagerie © Esri, Maxar" },
    "std-dark": { type: "raster", tiles: [`${ESRI}/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}`], tileSize: 256, maxzoom: 16, attribution: "Fond © Esri" },
    "std-light": { type: "raster", tiles: [`${ESRI}/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}`], tileSize: 256, maxzoom: 16, attribution: "Fond © Esri" },
    relief: { type: "raster", tiles: [`${ESRI}/World_Topo_Map/MapServer/tile/{z}/{y}/{x}`], tileSize: 256, maxzoom: 18, attribution: "Topographie © Esri" },
    "lab-sat": { type: "raster", tiles: [`${ESRI}/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}`], tileSize: 256, maxzoom: 18 },
    "lab-dark": { type: "raster", tiles: [`${ESRI}/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}`], tileSize: 256, maxzoom: 16 },
    "lab-light": { type: "raster", tiles: [`${ESRI}/Canvas/World_Light_Gray_Reference/MapServer/tile/{z}/{y}/{x}`], tileSize: 256, maxzoom: 16 },
    dem: { type: "raster-dem", tiles: ["https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"], tileSize: 256, encoding: "terrarium", maxzoom: 13,
           attribution: "Relief AWS Terrain Tiles" } },
    layers: [{ id: "bg-paper", type: "background", paint: { "background-color": "#ece8e0" } },
             { id: "bg-sat", type: "raster", source: "sat", layout: { visibility: "none" }, paint: { "raster-saturation": 0.08, "raster-contrast": 0.06 } },
             { id: "bg-std-dark", type: "raster", source: "std-dark", layout: { visibility: "none" } },
             { id: "bg-std-light", type: "raster", source: "std-light" },
             { id: "bg-relief", type: "raster", source: "relief", layout: { visibility: "none" } },
             { id: "hillshade", type: "hillshade", source: "dem", paint: { "hillshade-exaggeration": 0.35, "hillshade-shadow-color": "#3b342c", "hillshade-highlight-color": "#ffffff", "hillshade-accent-color": "#5a5146" } }] },
});
// La carte est prête dès que son style est chargé : les couches RifAccess peuvent être ajoutées même si les fonds
// de carte (Esri, relief) ne répondent pas, par exemple sans connexion. On ne dépend pas de l'événement « load ».
const mapReady = new Promise((resolve) => {
  const check = () => (map.isStyleLoaded() ? resolve() : setTimeout(check, 150));
  map.once("load", resolve); check();
});
map.addControl(new maplibregl.ScaleControl({ unit: "metric" }), "bottom-left");
map.addControl(new maplibregl.AttributionControl({ compact: false, customAttribution: "HCP RGPH 2024 · data.gov.ma · © OpenStreetMap" }), "bottom-right");
new ResizeObserver(() => map.resize()).observe($("#mapwrap"));
const popup = new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 10, maxWidth: "280px" });

function setBase(b) {
  state.basemap = b;
  const dark = document.documentElement.dataset.theme !== "light";
  const vis = { "bg-sat": b === "satellite", "bg-std-dark": b === "standard" && dark, "bg-std-light": b === "standard" && !dark, "bg-relief": b === "relief" };
  for (const [id, on] of Object.entries(vis)) map.setLayoutProperty(id, "visibility", on ? "visible" : "none");
  const lab = { "lab-sat": b === "satellite", "lab-dark": b === "standard" && dark, "lab-light": b === "standard" && !dark };
  for (const [id, on] of Object.entries(lab)) if (map.getLayer(id)) map.setLayoutProperty(id, "visibility", on && state.opts.labels ? "visible" : "none");
  map.setPaintProperty("hillshade", "hillshade-exaggeration", b === "relief" ? 0.55 : b === "satellite" ? state.layers.hillshade : 0.25);
  map.setLayoutProperty("hillshade", "visibility", state.layers.terrain ? "visible" : "none");
  const night = dark || b === "satellite";
  map.setPaintProperty("bg-paper", "background-color", dark ? "#1a1c1f" : "#ece8e0");
  if (map.getLayer("mask")) {
    map.setPaintProperty("mask", "fill-color", night ? "rgba(17,18,20,0.55)" : "rgba(245,243,238,0.72)");
    map.setPaintProperty("region-line", "line-color", night ? COL.paper : COL.ink);
    map.setPaintProperty("provinces-line", "line-color", night ? "rgba(245,243,238,0.7)" : "#857f74");
    map.setPaintProperty("communes-line", "line-color", night ? "rgba(245,243,238,0.4)" : "#a9a295");
    map.setPaintProperty("province-labels", "text-color", night ? COL.paper : COL.ink);
    map.setPaintProperty("province-labels", "text-halo-color", night ? "rgba(17,18,20,0.85)" : "rgba(245,243,238,0.92)");
    map.setPaintProperty("res-route-before", "line-color", night ? COL.paper : COL.ink);
    paintRoads();
  }
  $$(".basemaps button").forEach((x) => x.classList.toggle("on", x.dataset.base === b));
}

// symboles des équipements : formes géométriques simples (carré = école, rond = santé), contour blanc pour l'imagerie
function makeIcon(kind) {
  const s = 64, c = document.createElement("canvas"); c.width = c.height = s; const g = c.getContext("2d");
  g.lineWidth = 6; g.strokeStyle = "#fff";
  if (kind === "school") {
    g.beginPath(); g.roundRect(12, 12, 40, 40, 7); g.fillStyle = COL.edu; g.fill(); g.stroke();
  } else {
    const r = kind === "hosp" ? 25 : kind === "disp" ? 15 : 20;
    g.beginPath(); g.arc(32, 32, r, 0, Math.PI * 2); g.fillStyle = COL.health; g.fill(); g.stroke();
    if (kind === "hosp") { g.beginPath(); g.arc(32, 32, 9, 0, Math.PI * 2); g.fillStyle = "#fff"; g.fill(); }
  }
  return g.getImageData(0, 0, s, s);
}

// ------------------------------------------------------------------ couches
const stepColor = (prop, stops, ramp = RAMP) => ["case", ["==", ["get", prop], null], NO_DATA,
  ["step", ["get", prop], ramp[0], stops[0], ramp[1], stops[1], ramp[2], stops[2], ramp[3], stops[3], ramp[4]]];

function addLayers() {
  for (const k of ["school", "hosp", "centre", "disp"]) map.addImage(`ic-${k}`, makeIcon(k), { pixelRatio: 2 });
  const hatch = new Uint8Array(8 * 8 * 4);
  for (let y = 0; y < 8; y++) for (let x = 0; x < 8; x++) {
    const line = (x + y) % 8 < 2, i = (y * 8 + x) * 4;
    hatch.set(line ? [177, 170, 156, 190] : [241, 238, 231, 225], i);
  }
  map.addImage("missing-data", { width: 8, height: 8, data: hatch });
  const src = (id, data, extra = {}) => map.addSource(id, { type: "geojson", data, ...extra });
  src("mask", DATA.region.mask); src("region", DATA.region.outline); src("provinces", DATA.provinces);
  src("province-pts", { type: "FeatureCollection", features: DATA.provinces.features.map((f) => ({ type: "Feature", properties: { province: f.properties.province }, geometry: { type: "Point", coordinates: [f.properties.lx, f.properties.ly] } })) });
  src("communes", DATA.communes, { promoteId: "code" }); src("roads", DATA.roads || EMPTY, { promoteId: "i" });   // routes : chargées après le premier affichage
  src("douars", DATA.douars, { promoteId: "k" });
  src("scenario-facilities", DATA.facilities);
  src("edu", facilities("school"), { cluster: true, clusterMaxZoom: 11, clusterRadius: 46 });
  src("hea", facilities("health"), { cluster: true, clusterMaxZoom: 11, clusterRadius: 46 });
  for (const s of ["sel", "path", "res-closed", "res-route", "res-aff", "proposal"]) src(s, EMPTY);
  const L = (def, before) => map.addLayer(def, before);

  L({ id: "communes-fill", type: "fill", source: "communes", layout: { visibility: "none" }, paint: { "fill-opacity": ["case", ["boolean", ["feature-state", "hover"], false], 0.92, 0.78] } });
  L({ id: "communes-missing", type: "fill", source: "communes", layout: { visibility: "none" }, paint: { "fill-pattern": "missing-data" } });
  L({ id: "mask", type: "fill", source: "mask", paint: { "fill-color": "rgba(245,243,238,0.72)" } });
  L({ id: "communes-line", type: "line", source: "communes", minzoom: 8.6, paint: { "line-color": "#a9a295", "line-opacity": 0.8, "line-width": 0.6 } });
  L({ id: "provinces-line", type: "line", source: "provinces", paint: { "line-color": "#857f74", "line-opacity": 0.9, "line-width": ["interpolate", ["linear"], ["zoom"], 7, 0.9, 11, 1.6] } });
  L({ id: "region-line", type: "line", source: "region", paint: { "line-color": COL.ink, "line-width": 1.8, "line-opacity": 0.95 } });
  L({ id: "communes-sel", type: "line", source: "communes", filter: ["==", ["get", "code"], ""], paint: { "line-color": COL.accent, "line-width": 2.8 } });
  // réseau routier : hiérarchie et apparition progressive selon le zoom
  const rl = (id, hw, color, w0, w1, minzoom, extra = {}) => L({ id, type: "line", source: "roads", minzoom,
    filter: ["all", ["get", "el"], ["in", ["get", "hw"], ["literal", hw]]], layout: { "line-join": "round", "line-cap": "round" },
    paint: { "line-color": color, "line-width": ["interpolate", ["linear"], ["zoom"], 7, w0, 14, w1], ...extra } });
  rl("roads-major-case", ROAD_GROUPS.major, "#ffffff", 3.4, 9, 0, { "line-opacity": 0.9 });
  rl("roads-local", ROAD_GROUPS.local, "#a39d92", 0.5, 1.6, 11, { "line-opacity": 0.6 });
  rl("roads-tertiary", ROAD_GROUPS.tertiary, "#7d8187", 0.6, 2.6, 9.3, { "line-opacity": 0.85 });
  rl("roads-secondary", ROAD_GROUPS.secondary, "#55595f", 0.9, 3.6, 7.8, { "line-opacity": 0.95 });
  rl("roads-major", ROAD_GROUPS.major, "#2e3135", 1.6, 5.5, 0);
  L({ id: "roads-other", type: "line", source: "roads", minzoom: 12.5, filter: ["!", ["get", "el"]], paint: { "line-color": "#a39d92", "line-width": 1, "line-dasharray": [2, 1.5], "line-opacity": 0.7 } });
  L({ id: "roads-hit", type: "line", source: "roads", minzoom: 11, filter: ["get", "el"], paint: { "line-color": "#000", "line-opacity": 0, "line-width": 12 } });
  L({ id: "sel-road", type: "line", source: "roads", filter: ["==", ["get", "i"], -1], paint: { "line-color": COL.accent, "line-width": 6 } });
  L({ id: "res-route-before", type: "line", source: "res-route", filter: ["==", ["get", "kind"], "before"], paint: { "line-color": COL.ink, "line-width": 3.5, "line-opacity": 0.85 } });
  L({ id: "res-route-after", type: "line", source: "res-route", filter: ["==", ["get", "kind"], "after"], paint: { "line-color": COL.accent, "line-width": 4, "line-dasharray": [2, 1.2] } });
  L({ id: "res-closed", type: "line", source: "res-closed", paint: { "line-color": COL.alert, "line-width": 7 } });
  L({ id: "path", type: "line", source: "path", paint: { "line-color": ["get", "color"], "line-width": 4, "line-dasharray": [1.6, 1] } });
  // noms de lieux Esri à partir de l'échelle provinciale ; à l'échelle régionale, seuls les noms de provinces (pas de doublons)
  for (const id of ["lab-sat", "lab-dark", "lab-light"]) L({ id, type: "raster", source: id, minzoom: 8.4, layout: { visibility: "none" } });
  L({ id: "province-labels", type: "symbol", source: "province-pts", maxzoom: 8.4, layout: { "text-field": ["upcase", ["get", "province"]], "text-font": ["Open Sans Semibold"],
    "text-size": 12, "text-letter-spacing": 0.12, "text-max-width": 8 }, paint: { "text-color": COL.ink, "text-halo-color": "rgba(245,243,238,.92)", "text-halo-width": 1.6 } });
  L({ id: "douars", type: "circle", source: "douars", minzoom: 8.4, paint: {
    "circle-radius": ["interpolate", ["linear"], ["zoom"], 7, ["interpolate", ["linear"], ["get", "pop"], 0, 1.8, 3000, 4], 13, ["interpolate", ["linear"], ["get", "pop"], 0, 4.5, 3000, 12]],
    "circle-color": "#ffffff", "circle-stroke-color": COL.ink, "circle-stroke-width": 1.5 } });
  L({ id: "res-aff", type: "circle", source: "res-aff", paint: { "circle-radius": 6.5, "circle-color": ["case", ["get", "lost"], COL.alert, "#e0894f"], "circle-stroke-color": "#fff", "circle-stroke-width": 1.4 } });
  for (const [sid, color] of [["edu", COL.edu], ["hea", COL.health]]) {
    L({ id: `${sid}-cl`, type: "circle", source: sid, filter: ["has", "point_count"], paint: { "circle-color": color, "circle-opacity": 0.88, "circle-stroke-color": "#fff", "circle-stroke-width": 2,
      "circle-radius": ["step", ["get", "point_count"], 13, 15, 16, 60, 20, 200, 24] } });
    L({ id: `${sid}-cn`, type: "symbol", source: sid, filter: ["has", "point_count"], layout: { "text-field": ["get", "point_count_abbreviated"], "text-font": ["Open Sans Semibold"], "text-size": 11.5, "text-allow-overlap": true }, paint: { "text-color": "#fff" } });
    L({ id: `${sid}-pt`, type: "symbol", source: sid, filter: ["!", ["has", "point_count"]], layout: { "icon-allow-overlap": true, "icon-size": ["interpolate", ["linear"], ["zoom"], 8, 0.7, 14, 1.05],
      "icon-image": sid === "edu" ? "ic-school" : ["match", ["get", "g"], "hopital", "ic-hosp", "dispensaire", "ic-disp", "ic-centre"] } });
  }
  L({ id: "scenario-facilities", source: "scenario-facilities", type: "symbol",
    layout: {visibility: "none", "icon-image": ["match", ["get", "t"], "school", "ic-school",
      ["match", ["get", "g"], "hopital", "ic-hosp", "dispensaire", "ic-disp", "ic-centre"]],
      "icon-allow-overlap": true, "icon-size": ["interpolate", ["linear"], ["zoom"], 8, 0.42, 12, 0.85]} });
  L({ id: "scenario-population", source: "douars", type: "symbol",
    layout: {visibility: "none", "text-font": ["Open Sans Semibold"],
      "text-field": ["case", ["==", ["get", "pop"], null], "Population inconnue", ["concat", ["to-string", ["get", "pop"]], " hab."]],
      "text-size": 11, "text-variable-anchor": ["left", "right", "top", "bottom"], "text-radial-offset": 0.85},
    paint: {"text-color": COL.ink, "text-halo-color": "#fff", "text-halo-width": 1.8} });
  L({ id: "sel-halo", type: "circle", source: "sel", paint: { "circle-radius": 17, "circle-color": "rgba(194,82,45,0.22)" } });
  L({ id: "sel", type: "circle", source: "sel", paint: { "circle-radius": 8, "circle-color": COL.accent, "circle-stroke-color": "#ffffff", "circle-stroke-width": 3 } });
  L({id: "proposal-line", type: "line", source: "proposal", filter: ["==", "$type", "LineString"], paint: {"line-color": COL.accent, "line-width": 4, "line-dasharray": [2, 1]}});
  L({id: "proposal-points", type: "circle", source: "proposal", filter: ["==", "$type", "Point"], paint: {"circle-color": COL.accent, "circle-radius": 6, "circle-stroke-color": "#fff", "circle-stroke-width": 2}});
  bindMapEvents(); setBase(state.basemap); applyLayers();
}
function facilities(t) {
  const sub = state.layers.sub[t === "school" ? "edu" : "health"];
  return { type: "FeatureCollection", features: DATA.facilities.features.filter((f) => f.properties.t === t && sub[f.properties.g] !== false) };
}
function douarFilter(withMax = true) {
  const f = ["all", [">=", ["get", "pop"], state.popMin]];
  if (state.province) f.push(["==", ["get", "p"], state.province]);
  if (state.commune) f.push(["==", ["get", "cc"], state.commune]);
  if (withMax && state.maxKm !== null) f.push(["any", ["==", ["get", state.indicator], null], [">", ["get", state.indicator], state.maxKm]]);
  return f;
}
const accessInd = () => state.access.service === "road" ? "r" : (state.access.service === "school" ? "s" : "h") + (state.access.method === "dir" ? "d" : "");

function paintRoads(grey = state.page === "resilience") {
  const night = state.basemap === "satellite" || document.documentElement.dataset.theme === "dark";
  const pal = grey ? (night ? ["rgba(245,243,238,.35)", "rgba(245,243,238,.3)", "rgba(245,243,238,.25)", "rgba(245,243,238,.2)", "rgba(0,0,0,0)"]
                            : ["#c9c4ba", "#cfcac1", "#d5d0c8", "#dbd7cf", "rgba(0,0,0,0)"])
                   : (night ? ["#fff6e8", "#f1e6d2", "#e5dccb", "#d8cfbf", "rgba(17,18,20,.6)"] : ["#2e3135", "#55595f", "#7d8187", "#a39d92", "#ffffff"]);
  ["roads-major", "roads-secondary", "roads-tertiary", "roads-local", "roads-major-case"].forEach((id, i) => map.getLayer(id) && map.setPaintProperty(id, "line-color", pal[i]));
}
function applyLayers() {
  if (!map.getLayer("douars")) return;
  const P = state.page, L = state.layers, S = L.sub;
  const vis = (id, on) => map.getLayer(id) && map.setLayoutProperty(id, "visibility", on ? "visible" : "none");
  const onMap = P !== "donnees";
  const scenario = P === "simulation" || P === "resilience";
  vis("scenario-population", scenario); vis("scenario-facilities", scenario);
  // limites
  vis("provinces-line", L.limits && S.provinces); vis("province-labels", L.limits && S.provinces && P !== "resilience");
  vis("communes-line", (L.limits && S.communes) || P === "regionale"); map.setLayerZoomRange("communes-line", P === "regionale" || state.province ? 0 : 8.6, 24);
  vis("region-line", true); vis("mask", state.opts.mask);
  map.setFilter("communes-sel", ["==", ["get", "code"], state.commune || ""]);
  // choroplèthe (vue régionale seulement)
  vis("communes-fill", P === "regionale");
  vis("communes-missing", P === "regionale");
  if (P === "regionale") {
    const c = REGION_IND[state.regionInd];
    map.setPaintProperty("communes-fill", "fill-color", stepColor(c.prop, c.stops, c.ramp));
    map.setFilter("communes-missing", ["==", ["get", c.prop], null]);
  }
  // routes : grises en résilience (réseau non concerné), hiérarchisées ailleurs
  const showRoads = (L.roads || P === "resilience" || P === "simulation") && P !== "regionale";
  const grey = P === "resilience";
  vis("roads-major", showRoads && (S.roads.major || grey)); vis("roads-major-case", showRoads && (S.roads.major || grey));
  vis("roads-secondary", showRoads && (S.roads.secondary || grey)); vis("roads-tertiary", showRoads && (S.roads.tertiary || grey));
  vis("roads-local", showRoads && (S.roads.local || grey)); vis("roads-other", showRoads && S.roads.other && !grey);
  paintRoads(grey);
  map.setLayerZoomRange("roads-hit", grey ? 7 : 11, 24); map.setLayerZoomRange("roads-local", grey ? 9.5 : 11, 24);
  vis("roads-hit", showRoads); vis("sel-road", onMap);
  ["res-closed", "res-route-before", "res-route-after", "res-aff"].forEach((id) => vis(id, P === "resilience"));
  vis("proposal-line", P === "simulation"); vis("proposal-points", P === "simulation");
  vis("path", P === "carte");
  // équipements
  const showEdu = (P === "carte" && L.edu) || (P === "accessibilite" && state.access.service === "school");
  const showHea = (P === "carte" && L.health) || (P === "accessibilite" && state.access.service === "health");
  // en analyse d'accessibilité, pas de groupes (ils masqueraient les douars) : établissements individuels en zoomant
  const clusters = P !== "accessibilite";
  vis("edu-cl", showEdu && clusters); vis("edu-cn", showEdu && clusters); vis("edu-pt", showEdu);
  vis("hea-cl", showHea && clusters); vis("hea-cn", showHea && clusters); vis("hea-pt", showHea);
  // douars : progressifs sur la carte, analytiques ailleurs
  const showD = scenario || (P === "carte" && L.douars) || P === "accessibilite";
  vis("douars", showD);
  map.setLayerZoomRange("douars", P === "carte" && DATA.douars.features.length > 500 ? 8.4 : 0, 24);
  if (P === "accessibilite") {
    const ind = accessInd(), c = INDICATORS[ind];
    map.setFilter("douars", douarFilter(false));
    map.setPaintProperty("douars", "circle-color", stepColor(ind, c.stops));
    map.setPaintProperty("douars", "circle-opacity", ["case", ["==", ["get", ind], null], 1, [">", ["get", ind], state.access.threshold], 1, 0.16]);
    map.setPaintProperty("douars", "circle-stroke-color", ["case", ["==", ["get", ind], null], "#ffffff", COL.ink]);
  } else {
    map.setFilter("douars", scenario ? null : douarFilter());
    map.setPaintProperty("douars", "circle-color", !scenario && L.access ? stepColor(state.indicator, INDICATORS[state.indicator].stops) : "#ffffff");
    map.setPaintProperty("douars", "circle-opacity", 1); map.setPaintProperty("douars", "circle-stroke-color", COL.ink);
  }
  updateSurface(); renderLegend();
}

function bindMapEvents() {
  const hover = (layer, html) => {
    map.on("mousemove", layer, (e) => { map.getCanvas().style.cursor = "pointer"; popup.setLngLat(e.lngLat).setHTML(html(e.features[0].properties)).addTo(map); });
    map.on("mouseleave", layer, () => { map.getCanvas().style.cursor = ""; popup.remove(); });
  };
  hover("douars", (p) => `<b class="ar">${esc(p.n)}</b>${esc(p.c)} · ${fmt(p.pop)} hab.${state.page === "accessibilite" ? `<br>${INDICATORS[accessInd()].label} : ${p[accessInd()] ?? "—"} km` : ""}`);
  for (const id of ["edu-pt", "hea-pt", "scenario-facilities"]) hover(id, (p) => `<b>${esc(p.n || "(sans nom)")}</b>${p.t === "school" ? "Éducation" : "Santé"} · ${esc(SUB[p.t === "school" ? "edu" : "health"][p.g] || "")}${p.com ? " · " + esc(p.com) : ""}`);
  hover("res-aff", (p) => `<b class="ar">${esc(p.n)}</b>${fmt(p.pop)} hab. · ${p.lost ? "Perd l'accès" : `${p.before_km} → ${p.after_km} km`}`);
  let hovered = null;
  map.on("mousemove", "communes-fill", (e) => {
    const p = e.features[0].properties, c = REGION_IND[state.regionInd];
    if (hovered !== null) map.setFeatureState({ source: "communes", id: hovered }, { hover: false });
    hovered = p.code; map.setFeatureState({ source: "communes", id: hovered }, { hover: true });
    map.getCanvas().style.cursor = "pointer";
    popup.setLngLat(e.lngLat).setHTML(`<b>${esc(p.name || p.name_ar)}</b>${esc(p.province)}<br>${c.label} : ${p[c.prop] === null || p[c.prop] === undefined ? "pas de donnée" : fmt(p[c.prop], c.unit === "hab." ? 0 : 1) + " " + c.unit}`).addTo(map);
  });
  map.on("mouseleave", "communes-fill", () => { if (hovered !== null) map.setFeatureState({ source: "communes", id: hovered }, { hover: false }); hovered = null; popup.remove(); map.getCanvas().style.cursor = ""; });
  map.on("mousemove", "roads-hit", () => { if (!map.queryRenderedFeatures({ layers: ["douars"] }).length) map.getCanvas().style.cursor = "pointer"; });
  map.on("mouseleave", "roads-hit", () => (map.getCanvas().style.cursor = ""));
  map.on("click", (e) => {
    if (state.page === "simulation") return pickProposalPoint(e.lngLat);
    const targets = state.page === "resilience" ? ["res-aff", "roads-hit"] : ["douars", "edu-pt", "hea-pt", "edu-cl", "hea-cl", "communes-fill", "roads-hit"];
    const layers = targets.filter((l) => map.getLayer(l) && map.getLayoutProperty(l, "visibility") !== "none");
    const hit = map.queryRenderedFeatures(e.point, { layers });
    if (!hit.length) return;
    const f = hit[0], id = f.layer.id, p = f.properties;
    if (id.endsWith("-cl")) return map.getSource(id.slice(0, 3)).getClusterExpansionZoom(p.cluster_id).then((z) => map.easeTo({ center: f.geometry.coordinates, zoom: z + 0.3 }));
    if (id === "douars" || id === "res-aff") return state.page === "resilience" && state.res.result ? showResRoute(p.k) : selectDouar(p.k, false);
    if (id.endsWith("-pt")) return selectFacility(p, f.geometry.coordinates);
    if (id === "communes-fill") return setTerritory(p.province, p.code);
    if (id === "roads-hit") return selectRoad(p.i);
  });
}

// ------------------------------------------------------------------ surface d'accessibilité (image calculée par l'API)
async function updateSurface() {
  const L = state.layers, show = state.page === "carte" && L.access && L.surface && ["s", "h"].includes(state.indicator);
  if (!show) { if (map.getLayer("surface")) map.setLayoutProperty("surface", "visibility", "none"); return; }
  const svc = state.indicator === "s" ? "school" : "health";
  try {
    const m = await api(`/surface/${svc}/meta`), url = `/api/surface/${svc}.png`;
    if (!map.getSource("surface")) {
      map.addSource("surface", { type: "image", url, coordinates: m.coordinates });
      map.addLayer({ id: "surface", type: "raster", source: "surface", paint: { "raster-opacity": L.surfaceOpacity, "raster-resampling": "nearest", "raster-fade-duration": 150 } }, "mask");
    } else { map.getSource("surface").updateImage({ url, coordinates: m.coordinates }); map.setLayoutProperty("surface", "visibility", "visible"); }
    map.setPaintProperty("surface", "raster-opacity", L.surfaceOpacity);
  } catch (e) { toast(`Surface indisponible : ${e.message}`, true); }
}

// ------------------------------------------------------------------ territoire, fil d'Ariane, cadrage
function bboxOf(features) {
  let b = [180, 90, -180, -90];
  const walk = (c) => typeof c[0] === "number" ? (b = [Math.min(b[0], c[0]), Math.min(b[1], c[1]), Math.max(b[2], c[0]), Math.max(b[3], c[1])]) : c.forEach(walk);
  features.forEach((f) => walk(f.geometry.coordinates));
  return [[b[0], b[1]], [b[2], b[3]]];
}
const pad = () => ({ top: 70, bottom: 60, left: state.page === "carte" && !$("#layers").classList.contains("collapsed") ? 290 : 50, right: 130 });
function setTerritory(province, commune = null, fly = true) {
  state.province = province || null; state.commune = commune || null;
  if (state.selected?.type === "commune" && !commune) state.selected = null;
  if (fly) {
    let feats = [DATA.region.outline];
    if (commune) feats = DATA.communes.features.filter((f) => f.properties.code === commune);
    else if (province) feats = DATA.provinces.features.filter((f) => f.properties.province === province);
    map.fitBounds(bboxOf(feats), { padding: pad(), duration: 800, maxZoom: 12.5 });
  }
  applyLayers(); renderCrumbs(); renderToolbar(); renderSide();
}
function renderCrumbs() {
  const parts = [[DATA.meta?.run.dataset === "tanger-assilah" ? "Pilote Tanger-Assilah" : "Région TTA", () => { clearSelection(false); setTerritory(null); }]];
  if (state.province) parts.push([state.province, () => setTerritory(state.province)]);
  if (state.commune) { const c = communeProps(state.commune); parts.push([c?.name || c?.name_ar, () => setTerritory(state.province, state.commune)]); }
  if (state.selected?.type === "douar") parts.push([state.selected.data.name, null]);
  const el = $("#crumbs"); el.innerHTML = ""; el.hidden = state.page === "donnees";
  parts.forEach(([t, fn], i) => {
    if (i) el.insertAdjacentHTML("beforeend", '<span class="sep">›</span>');
    const b = document.createElement("button"); b.textContent = t; b.className = i === parts.length - 1 ? "" : "lnk";
    if (fn && i < parts.length - 1) b.onclick = fn; el.appendChild(b);
  });
}
const communeProps = (code) => DATA.communes.features.find((f) => f.properties.code === code)?.properties;

// ------------------------------------------------------------------ sélection
async function selectDouar(key, fly = true) {
  try {
    progress(true);
    const d = await api(`/douars/${encodeURIComponent(key)}`);
    state.selected = { type: "douar", id: key, data: d, tab: "acces" };
    map.setPaintProperty("sel", "circle-color", COL.accent);
    map.getSource("sel").setData(d.located ? { type: "FeatureCollection", features: [{ type: "Feature", geometry: { type: "Point", coordinates: [d.lon, d.lat] } }] } : EMPTY);
    map.getSource("path").setData(EMPTY); map.setFilter("sel-road", ["==", ["get", "i"], -1]);
    if (state.page !== "carte" && state.page !== "accessibilite") location.hash = "#carte";
    if (fly && d.located) map.flyTo({ center: [d.lon, d.lat], zoom: Math.max(map.getZoom(), 12), duration: 900, padding: { right: 0, left: 0, top: 0, bottom: 0 } });
    if (!d.located) toast("Ce douar n'a pas de coordonnées : il n'est pas placé sur la carte.");
    renderSide(); renderCrumbs();
  } catch (e) { toast(e.message, true); } finally { progress(false); }
}
function selectFacility(p, coords) {
  map.setPaintProperty("sel", "circle-color", COL.ink);
  const served = DATA.douars.features.filter((f) => f.properties[p.t === "school" ? "sf" : "hf"] === p.id);
  state.selected = { type: "facility", id: p.id, data: { ...p, coords, served: served.length, servedPop: served.reduce((a, f) => a + f.properties.pop, 0) } };
  map.getSource("sel").setData({ type: "FeatureCollection", features: [{ type: "Feature", geometry: { type: "Point", coordinates: coords } }] });
  renderSide();
}
async function selectRoad(i) {
  try {
    const r = await api(`/roads/${i}`);
    map.setFilter("sel-road", ["==", ["get", "i"], i]); map.getSource("sel").setData(EMPTY);
    if (state.page === "resilience") { state.res = { ...state.res, segment: r, result: null, douar: null }; clearResilience(); renderToolbar(); renderSide(); return; }
    state.selected = { type: "road", id: i, data: r }; renderSide();
  } catch (e) { toast(e.message, true); }
}
function clearSelection(render = true) {
  state.selected = null;
  if (map.getSource("sel")) { map.getSource("sel").setData(EMPTY); map.getSource("path").setData(EMPTY); map.setFilter("sel-road", ["==", ["get", "i"], -1]); }
  if (render) { renderSide(); renderCrumbs(); }
}

// ------------------------------------------------------------------ barre d'outils (par page)
function territorySelects(withCommune = true) {
  const provs = DATA.meta.provinces.map((p) => `<option ${p === state.province ? "selected" : ""}>${esc(p)}</option>`).join("");
  const coms = DATA.communes.features.filter((f) => !state.province || f.properties.province === state.province)
    .sort((a, b) => (a.properties.name || "").localeCompare(b.properties.name || ""))
    .map((f) => `<option value="${f.properties.code}" ${f.properties.code === state.commune ? "selected" : ""}>${esc(f.properties.name || f.properties.name_ar)}</option>`).join("");
  return `<select id="tbProv" aria-label="Province ou préfecture"><option value="">Toutes les provinces</option>${provs}</select>` +
    (withCommune ? `<select id="tbCom" aria-label="Commune"><option value="">Toutes les communes</option>${coms}</select>` : "");
}
function bindTerritory(el) {
  const p = $("#tbProv", el), c = $("#tbCom", el);
  if (p) p.onchange = () => setTerritory(p.value || null);
  if (c) c.onchange = () => { const x = communeProps(c.value); setTerritory(x ? x.province : state.province, c.value || null); };
}
function renderToolbar() {
  const el = $("#toolbar"), P = state.page, a = state.access, r = state.res;
  let h = "";
  if (P === "carte") {
    h = `<div class="tb-title">Explorateur</div><span class="sep"></span>${territorySelects()}
      <div class="tb-search"><input id="tbSearch" class="input" placeholder="Douar (arabe, latin, code HCP)…" autocomplete="off" aria-label="Rechercher un douar"><div id="tbResults" class="pop search-results" hidden></div></div>
      <div class="grow"></div>
      <div class="adv"><button class="btn" id="advBtn" aria-expanded="false">Filtres avancés${state.popMin || state.maxKm !== null ? ' <span class="badge ok">actifs</span>' : ""}</button>
        <div id="advPop" class="pop adv-pop" hidden>
          <label>Population minimale : <b id="popV">${fmt(state.popMin)}</b> hab.</label><input id="popMin" type="range" min="0" max="3000" step="50" value="${state.popMin}">
          <label>Douars au-delà de : <b id="maxV">${state.maxKm === null ? "—" : fmt(state.maxKm, 1) + " km"}</b> (${INDICATORS[state.indicator].label.toLowerCase()})</label>
          <input id="maxKm" type="range" min="0" max="30" step="0.5" value="${state.maxKm ?? 0}">
          <p class="meta" style="margin:8px 0 0">L'indicateur se choisit dans la couche « Accessibilité ».</p></div></div>
      <button class="btn ghost" id="resetBtn" title="Réinitialiser les filtres">Réinitialiser</button>`;
  } else if (P === "regionale") {
    h = `<div class="tb-title">Vue d'ensemble</div><span class="meta">RGPH 2024 · ${DATA.meta.region.n_provinces} ${DATA.meta.region.n_provinces === 1 ? "province ou préfecture" : "provinces et préfectures"}</span><div class="grow"></div>
      <span class="field">Indicateur</span><div class="seg" id="regInd">${Object.entries(REGION_IND).map(([k, v]) => `<button data-v="${k}" class="${k === state.regionInd ? "on" : ""}">${v.seg}</button>`).join("")}</div>
      <span class="sep"></span>${territorySelects(false)}`;
  } else if (P === "accessibilite") {
    h = `<div class="tb-title">Analyse</div><span class="sep"></span>
      <span class="field">Service</span><div class="seg" id="svcSeg">${[["school", "Éducation"], ["health", "Santé"], ["road", "Route"]].map(([k, v]) => `<button data-v="${k}" class="${a.service === k ? "on" : ""}">${v}</button>`).join("")}</div>
      <span class="field">Méthode</span><div class="seg" id="methSeg"><button data-v="dir" class="${a.method === "dir" || a.service === "road" ? "on" : ""}">Vol d'oiseau</button><button data-v="net" class="${a.method === "net" && a.service !== "road" ? "on" : ""}" ${a.service === "road" ? "disabled title='Distance à la route : vol d’oiseau uniquement'" : ""}>Réseau routier</button></div>
      <span class="field">Seuil</span><input id="thr" type="range" min="0.5" max="30" step="0.5" value="${a.threshold}" aria-label="Seuil de distance"><span class="range-val" id="thrV">${fmt(a.threshold, 1)} km</span>
      <div class="grow"></div>${territorySelects()}`;
  } else if (P === "resilience") {
    const sg = r.segment;
    h = `<div class="tb-title">Résilience</div><span class="sep"></span>
      ${sg ? `<span class="badge ok">${esc(sg.name || sg.ref || sg.highway)} · ${fmt(sg.length_m / 1000, 1)} km</span>` : `<span class="meta">Cliquez une route sur la carte (zoomez pour viser)</span>`}
      <div class="grow"></div><span class="field">Service suivi</span>
      <div class="seg" id="resSvc"><button data-v="health" class="${r.service === "health" ? "on" : ""}">Santé</button><button data-v="school" class="${r.service === "school" ? "on" : ""}">Éducation</button></div>
      <button class="btn primary" id="runRes" ${!sg || r.busy || DATA.meta.engine !== "prêt" ? "disabled" : ""}>${r.busy ? "Calcul…" : "Simuler la fermeture"}</button>
      <button class="btn ghost" id="resetRes" ${!sg ? "disabled" : ""}>Réinitialiser</button>`;
  } else if (P === "simulation") {
    const disabled = proposal.busy ? "disabled" : "";
    h = `<div class="tb-title">Liaison proposée</div><label>Service <select id="simService" ${disabled}><option value="health">Santé</option><option value="school" ${proposal.service === "school" ? "selected" : ""}>Éducation</option></select></label>
      <label>Seuil <select id="simThreshold" ${disabled}>${[2,3,5,10].map(k => `<option value="${k}" ${k === proposal.threshold ? "selected" : ""}>${k} km</option>`).join("")}</select></label>
      <button id="simRun" class="btn primary" ${proposal.points.length !== 2 || proposal.busy || DATA.meta.engine !== "prêt" ? "disabled" : ""}>${proposal.busy ? "Calcul…" : "Calculer l’effet"}</button>
      <button id="simReset" class="btn ghost" ${proposal.points.length ? "" : "disabled"}>Replacer les points</button>`;
  } else if (P === "donnees") {
    h = `<div class="tb-title">Données & méthodologie</div><span class="meta">Sources, couverture, validation, anomalies</span>`;
  }
  el.innerHTML = h; bindTerritory(el);
  const on = (s, ev, fn) => { const x = $(s, el); if (x) x.addEventListener(ev, fn); };
  if ($("#tbSearch", el)) wireSearch($("#tbSearch", el), $("#tbResults", el));
  on("#advBtn", "click", (e) => { const p = $("#advPop"); p.hidden = !p.hidden; e.currentTarget.setAttribute("aria-expanded", String(!p.hidden)); });
  on("#popMin", "input", (e) => { state.popMin = +e.target.value; $("#popV").textContent = fmt(state.popMin); applyLayers(); });
  on("#maxKm", "input", (e) => { const v = +e.target.value; state.maxKm = v > 0 ? v : null; $("#maxV").textContent = v > 0 ? fmt(v, 1) + " km" : "—"; applyLayers(); });
  on("#resetBtn", "click", resetFilters);
  $$("#regInd button", el).forEach((b) => b.onclick = () => { state.regionInd = b.dataset.v; renderToolbar(); applyLayers(); renderSide(); });
  $$("#svcSeg button", el).forEach((b) => b.onclick = () => { state.access.service = b.dataset.v; if (b.dataset.v === "road") state.access.method = "dir"; state.access.page = 0; renderToolbar(); applyLayers(); renderSide(); });
  $$("#methSeg button", el).forEach((b) => b.onclick = () => { if (b.disabled) return; state.access.method = b.dataset.v; renderToolbar(); applyLayers(); renderSide(); });
  on("#thr", "input", (e) => { state.access.threshold = +e.target.value; $("#thrV").textContent = fmt(state.access.threshold, 1) + " km"; applyLayers(); renderSide(); });
  $$("#resSvc button", el).forEach((b) => b.onclick = () => { state.res.service = b.dataset.v; renderToolbar(); if (state.res.result) renderSide(); });
  on("#simRun", "click", calculateProposal);
  on("#simReset", "click", () => { proposal = {...proposal, points: [], result: null, error: null, busy: false}; drawProposal(); renderToolbar(); renderSide(); });
  for (const [id, field] of [["#simService", "service"], ["#simThreshold", "threshold"]]) on(id, "change", e => { proposal[field] = field === "threshold" ? Number(e.target.value) : e.target.value; proposal.result = null; proposal.error = null; drawProposal(); renderSide(); });
  on("#runRes", "click", runResilience);
  on("#resetRes", "click", () => { state.res = { ...state.res, segment: null, result: null, douar: null }; clearResilience(); map.setFilter("sel-road", ["==", ["get", "i"], -1]); renderToolbar(); renderSide(); });
}
function resetFilters() {
  Object.assign(state, { popMin: 0, maxKm: null, indicator: "s" });
  Object.assign(state.layers, { edu: true, health: true, douars: true, roads: true, access: false, surface: false, limits: true });
  Object.keys(state.layers.sub.edu).forEach((k) => (state.layers.sub.edu[k] = true)); Object.keys(state.layers.sub.health).forEach((k) => (state.layers.sub.health[k] = true));
  Object.assign(state.layers.sub.roads, { major: true, secondary: true, tertiary: true, local: true, other: false });
  refreshFacilities(); clearSelection(false); renderLayers(); setTerritory(null); toast("Filtres réinitialisés");
}
const refreshFacilities = () => { map.getSource("edu").setData(facilities("school")); map.getSource("hea").setData(facilities("health")); };

// ------------------------------------------------------------------ panneau des couches (page Carte)
function renderLayers() {
  const el = $("#layers"), L = state.layers;
  el.hidden = state.page !== "carte";
  if (el.hidden) return;
  if (!el.dataset.initialized) {
    el.classList.toggle("collapsed", window.matchMedia("(max-width: 650px)").matches);
    el.dataset.initialized = "true";
  }
  const cats = [
    ["edu", "Éducation", "key", "background:var(--edu)"], ["health", "Santé", "key round", "background:var(--health)"],
    ["douars", "Douars", "key round", "background:var(--panel);box-shadow:inset 0 0 0 2px var(--ink)"],
    ["roads", "Routes", "key line", "background:var(--muted)"], ["access", "Accessibilité", "key", `background:linear-gradient(90deg,${RAMP.join(",")})`],
    ["terrain", "Relief", "key", "background:#b8b2a6"], ["limits", "Limites", "key", "box-shadow:inset 0 0 0 2px var(--ink)"]];
  const sub = (k) => {
    if (k === "edu" || k === "health") return Object.entries(SUB[k]).map(([g, lab]) => `<label><input type="checkbox" data-sub="${k}" data-g="${g}" ${L.sub[k][g] ? "checked" : ""}>${lab}</label>`).join("");
    if (k === "roads") return Object.entries(SUB.roads).map(([g, lab]) => `<label><input type="checkbox" data-sub="roads" data-g="${g}" ${L.sub.roads[g] ? "checked" : ""}>${lab}</label>`).join("") +
      `<span class="meta">Routes locales et pistes visibles à l'échelle communale.</span>`;
    if (k === "douars") return `<span class="meta">Visibles à partir de l'échelle provinciale ; taille ∝ population. Filtres : « Filtres avancés ».</span>`;
    if (k === "access") return `<select id="lyInd" aria-label="Indicateur">${Object.entries(INDICATORS).map(([v, c]) => `<option value="${v}" ${v === state.indicator ? "selected" : ""}>${c.label}</option>`).join("")}</select>
      <label><input type="checkbox" id="lySurf" ${L.surface ? "checked" : ""} ${["s", "h"].includes(state.indicator) ? "" : "disabled"}>Surface continue (distance réseau)</label>
      <div class="opt">Opacité <input id="lySurfOp" type="range" min="0.2" max="1" step="0.05" value="${L.surfaceOpacity}"></div>`;
    if (k === "terrain") return `<div class="opt">Ombrage <input id="lyHill" type="range" min="0" max="1" step="0.05" value="${L.hillshade}"></div><span class="meta">MNT AWS Terrain Tiles. Bouton « 3D » : vue inclinée.</span>`;
    if (k === "limits") return `<label><input type="checkbox" data-sub="provinces" ${L.sub.provinces ? "checked" : ""}>Provinces</label><label><input type="checkbox" data-sub="communes" ${L.sub.communes ? "checked" : ""}>Communes (à l'échelle provinciale)</label>`;
    return "";
  };
  el.innerHTML = `<button class="ly-head" id="lyToggle" aria-expanded="${!el.classList.contains("collapsed")}">Couches<span class="chev"></span></button>
    <div class="ly-body">${cats.map(([k, lab, keyCls, keyStyle]) => `<div class="ly-row"><span class="${keyCls}" style="${keyStyle}"></span>
      <span class="lab">${lab}</span><button class="more ${state.openSub === k ? "open" : ""}" data-more="${k}" aria-label="Options ${lab}" aria-expanded="${state.openSub === k}">›</button>
      <input type="checkbox" class="sw" data-cat="${k}" ${L[k] ? "checked" : ""} aria-label="Afficher ${lab}"></div>${state.openSub === k ? `<div class="ly-sub">${sub(k)}</div>` : ""}`).join("")}</div>`;
  $("#lyToggle").onclick = (e) => {
    el.classList.toggle("collapsed");
    e.currentTarget.setAttribute("aria-expanded", String(!el.classList.contains("collapsed")));
  };
  $$("[data-cat]", el).forEach((i) => i.onchange = () => { L[i.dataset.cat] = i.checked; if (i.dataset.cat === "terrain") setBase(state.basemap); applyLayers(); });
  $$("[data-more]", el).forEach((b) => b.onclick = () => { state.openSub = state.openSub === b.dataset.more ? null : b.dataset.more; renderLayers(); });
  $$("[data-sub]", el).forEach((i) => i.onchange = () => {
    const s = i.dataset.sub;
    if (s === "provinces" || s === "communes") L.sub[s] = i.checked; else L.sub[s][i.dataset.g] = i.checked;
    if (s === "edu" || s === "health") refreshFacilities();
    applyLayers();
  });
  const on = (s, ev, fn) => { const x = $(s, el); if (x) x.addEventListener(ev, fn); };
  on("#lyInd", "change", (e) => { state.indicator = e.target.value; L.access = true; renderLayers(); applyLayers(); renderToolbar(); });
  on("#lySurf", "change", (e) => { L.surface = e.target.checked; L.access = true; renderLayers(); applyLayers(); });
  on("#lySurfOp", "input", (e) => { L.surfaceOpacity = +e.target.value; if (map.getLayer("surface")) map.setPaintProperty("surface", "raster-opacity", L.surfaceOpacity); });
  on("#lyHill", "input", (e) => { L.hillshade = +e.target.value; setBase(state.basemap); });
}

// ------------------------------------------------------------------ légende dynamique
function ramp(stops, unit, colors = RAMP) {
  return `<div class="ramp" style="background:linear-gradient(90deg,${colors.join(",")})"></div><div class="ticks"><span>${unit === "%" ? "0" : "0"}</span>${stops.map((s) => `<span>${fmt(s, s < 1 ? 1 : 0)}</span>`).join("")}<span>${unit}</span></div>`;
}
function renderLegend() {
  const el = $("#legend"), P = state.page, L = state.layers;
  const fac = (e, h) => `${e ? `<div class="li"><img src="${iconURL("school")}" width="16" alt="">École</div>` : ""}${h ? `<div class="li"><img src="${iconURL("hosp")}" width="16" alt="">Hôpital</div><div class="li"><img src="${iconURL("centre")}" width="16" alt="">Centre de santé / dispensaire</div>` : ""}`;
  let h = "";
  if (P === "regionale") { const c = REGION_IND[state.regionInd]; h = `<h5>${c.label}</h5>${ramp(c.stops, c.unit, c.ramp)}<div class="li"><span class="missing-swatch"></span>Donnée indisponible</div>`; }
  else if (P === "accessibilite") { const c = INDICATORS[accessInd()]; h = `<h5>${c.label}</h5>${ramp(c.stops, c.unit)}<div class="li">Au-delà de ${fmt(state.access.threshold, 1)} km : opaques ; en deçà : atténués</div><div class="li"><span class="dot" style="background:${NO_DATA}"></span>sans distance calculée</div>${fac(state.access.service === "school", state.access.service === "health")}`; }
  else if (P === "simulation") h = `<h5>Simulation</h5><div class="li"><span class="line-s" style="border-color:${COL.accent};border-top-style:dashed"></span>Liaison proposée</div>`;
  else if (P === "resilience") h = `<h5>Résilience</h5><div class="li"><span class="line-s" style="border-color:${COL.alert}"></span>Tronçon fermé (simulation)</div><div class="li"><span class="dot" style="background:#e0894f"></span>Douar dont la distance augmente</div><div class="li"><span class="dot" style="background:${COL.alert}"></span>Douar qui perd l'accès</div><div class="li"><span class="line-s" style="border-color:var(--ink)"></span>Itinéraire actuel</div><div class="li"><span class="line-s" style="border-color:${COL.accent};border-top-style:dashed"></span>Itinéraire alternatif</div><div class="li"><span class="line-s" style="border-color:#cfcac1"></span>Réseau non concerné</div>`;
  else if (P === "carte") {
    if (L.access) { const c = INDICATORS[state.indicator]; h += `<h5>${c.label}${L.surface && ["s", "h"].includes(state.indicator) ? " (douars et surface)" : ""}</h5>${ramp(c.stops, c.unit)}<div class="li"><span class="dot" style="background:${NO_DATA}"></span>sans distance calculée</div><div style="height:6px"></div>`; }
    else if (L.douars) h += `<div class="li"><span class="dot" style="background:#ffffff;border-color:var(--ink)"></span>Douar (taille ∝ population)</div>`;
    h += fac(L.edu, L.health);
    if (L.roads) h += `<div class="li"><span class="line-s" style="border-color:var(--ink)"></span>Route principale</div><div class="li"><span class="line-s" style="border-color:var(--muted)"></span>Route régionale ou provinciale</div>`;
    if (L.limits) h += `<div class="li"><span class="line-s" style="border-color:var(--ink);border-top-width:2px"></span>Région · provinces</div>`;
  }
  if (P === "resilience" || P === "simulation") {
    h += '<div class="li"><span class="dot" style="background:#fff;border-color:var(--ink)"></span>Douar · population en habitants</div>' + fac(true, true);
  }
  el.innerHTML = h;
}
const ICON_URLS = {};
function iconURL(k) {
  if (!ICON_URLS[k]) { const c = document.createElement("canvas"); c.width = c.height = 64; c.getContext("2d").putImageData(makeIcon(k), 0, 0); ICON_URLS[k] = c.toDataURL(); }
  return ICON_URLS[k];
}

// ------------------------------------------------------------------ panneau contextuel / analytique
function setCtx(open) { $("#ctx").hidden = !open; }
function ctxShell(head, body, foot = "") {
  return `<div class="ctx-head">${head}</div><div class="ctx-body">${body}</div>${foot ? `<div class="ctx-foot">${foot}</div>` : ""}`;
}
const closeBtn = '<button class="close" id="ctxClose" aria-label="Fermer le panneau">Fermer</button>';
const row = (ic, k, v) => `<div class="row"><span class="k">${k}</span><span class="v">${v}</span></div>`;

let proposal = {points: [], service: "health", threshold: 5, result: null, busy: false};

function drawProposal() {
  const points = proposal.result?.endpoints || proposal.points;
  const features = points.map(coordinates => ({type: "Feature", properties: {}, geometry: {type: "Point", coordinates}}));
  if (points.length === 2) features.push({type: "Feature", properties: {}, geometry: {type: "LineString", coordinates: points}});
  map.getSource("proposal").setData({type: "FeatureCollection", features});
}

function pickProposalPoint(lngLat) {
  if (proposal.busy || proposal.points.length === 2) return;
  proposal.points.push(lngLat.toArray());
  drawProposal(); renderToolbar(); renderSide();
}

async function calculateProposal() {
  const current = proposal;
  current.busy = true; current.error = null; renderToolbar(); renderSide();
  try {
    current.result = await api("/simulation/road", {method: "POST", headers: {"Content-Type":"application/json"},
      body: JSON.stringify({endpoints: current.points, service: current.service, threshold_km: current.threshold})});
  } catch (e) { current.error = e.message; }
  current.busy = false;
  if (proposal === current && state.page === "simulation") { drawProposal(); renderToolbar(); renderSide(); }
}

function proposalPanel() {
  const r = proposal.result;
  const head = '<div class="t"><h2>Nouvelle liaison routière</h2></div>';
  const note = '<p class="meta">Liaison droite à double sens, raccordée au réseau uniquement aux deux extrémités. Le relief et le coût de construction restent à étudier.</p>';
  if (!r) {
    const prompt = ["Zoomez sur le réseau et cliquez au départ de la liaison.", "Cliquez sur la route à rejoindre.", "Choisissez le service et le seuil puis lancez le calcul."][proposal.points.length];
    return ctxShell(head, '<p role="status">' + esc(proposal.error || (proposal.busy ? "Calcul des distances…" : DATA.meta.engine === "prêt" ? prompt : "Moteur réseau : " + DATA.meta.engine)) + '</p>' + note);
  }
  const names = new Map(DATA.douars.features.map(f => [f.properties.k, f.properties.n]));
  const detail = r.changes.map(d => '<tr><td>' + esc(names.get(d.key) || d.key) + '</td><td>' +
    (d.before_m === null ? "Sans trajet" : fmt(d.before_m / 1000, 2)) + '</td><td>' + fmt(d.after_m / 1000, 2) + '</td></tr>').join("");
  const counts = group => fmt(group.douars) + (group.douars > 1 ? " douars · " : " douar · ") + fmt(group.population) + " hab.";
  return ctxShell(head, '<div class="rows">' +
    row("route", "Longueur proposée", kmv(r.length_m / 1000, 2)) +
    row("trending-down", "Trajet raccourci", counts(r.shorter)) +
    row("link", "Premier trajet disponible", counts(r.connected)) +
    row("users", "À portée avant", counts(r.within_before)) +
    row("users", "À portée après", counts(r.within_after)) +
    row("target", "Nouvellement à portée", counts(r.crossed)) + '</div><p class="meta">Seuil de ' +
    fmt(r.threshold_m / 1000, 1) + ' km · ' + (proposal.service === "school" ? "éducation" : "santé") +
    '. Écart entre clic et sommet routier : ' + r.snap_offsets_m.map(m => fmt(m) + " m").join(" / ") + '.</p>' +
    (detail ? '<details><summary>Distances par douar</summary><table class="tbl"><tr><th>Douar</th><th>Avant (km)</th><th>Après (km)</th></tr>' + detail + '</table></details>' :
    '<p>Cette liaison ne modifie aucun trajet vers le service choisi.</p>') + note);
}

function renderSide() {
  const P = state.page, s = state.selected, el = $("#ctx");
  if (P === "donnees") return setCtx(false);
  if (s && (P === "carte" || P === "accessibilite")) {
    setCtx(true);
    if (s.type === "douar") el.innerHTML = douarCard(s.data, s.tab);
    else if (s.type === "facility") el.innerHTML = facilityCard(s.data);
    else if (s.type === "road") el.innerHTML = roadCard(s.data); bindCtx(); return;
  }
  if (P === "carte") return setCtx(false);
  setCtx(true);
  if (P === "regionale") el.innerHTML = regionalPanel();
  else if (P === "simulation") el.innerHTML = proposalPanel();
  else if (P === "accessibilite") el.innerHTML = accessPanel();
  else if (P === "resilience") { if (!state.res.result) return setCtx(false); el.innerHTML = resiliencePanel(); }
  bindCtx();
}
function bindCtx() {
  const el = $("#ctx"), c = $("#ctxClose", el);
  if (c) c.onclick = () => clearSelection();
  $$("[data-tab]", el).forEach((b) => b.onclick = () => { state.selected.tab = b.dataset.tab; renderSide(); });
  $$("[data-k]", el).forEach((b) => b.onclick = () => state.page === "resilience" ? showResRoute(b.dataset.k) : selectDouar(b.dataset.k));
  $$("[data-code]", el).forEach((b) => b.onclick = () => setTerritory(b.dataset.prov, b.dataset.code));
  $$("[data-prov-only]", el).forEach((b) => b.onclick = () => setTerritory(b.dataset.provOnly));
  const on = (s, fn) => { const x = $(s, el); if (x) x.onclick = fn; };
  on("#aNear", nearby); on("#aRoute", () => showRoutes(state.selected.data));
  on("#aCenter", () => map.flyTo({ center: state.selected.data.coords, zoom: 14 }));
  on("#aToRes", () => { state.res = { ...state.res, segment: state.selected.data, result: null }; state.selected = null; location.hash = "#resilience"; });
  on("#allRes", openAccessTable);
  on("#backRegion", () => setTerritory(null));
}

function douarCard(d, tab) {
  const C = d.computed, D = d.declared;
  const st = { hcp_official: ["HCP officiel", "ok"], probable: ["probable", "warn"], approximate: ["approximatif", "warn"], confirmed: ["confirmé", "ok"], unmatched: ["non localisé", "bad"] }[d.location.status] || [d.location.status, ""];
  const head = `<div class="t"><div class="title-ar">${esc(d.name)}</div><div class="sub">${esc(d.commune || d.commune_ar)} · ${esc(d.province)}</div></div>${closeBtn}`;
  const tabs = `<div class="tabs"><button data-tab="acces" class="${tab === "acces" ? "on" : ""}">Accès</button><button data-tab="details" class="${tab === "details" ? "on" : ""}">Détails</button></div>`;
  let body;
  if (tab === "details") {
    body = tabs + `<div class="rows">${row("hash", "Code HCP", esc(d.code))}${row("map", "Fraction", `<span class="ar">${esc(d.fraction_ar || "Non disponible")}</span>`)}
      ${row("home", "Type de douar", { grouped: "groupé", split: "éclaté", dispersed: "dispersé" }[d.type] || esc(d.type))}
      ${row("map-pin", "Coordonnées", d.located ? `${fmt(d.lat, 4)}, ${fmt(d.lon, 4)}` : NA)}${row("satellite", "Source du point", esc(d.location.source || "aucune"))}
      ${row("badge-check", "Statut", `<span class="badge ${st[1]}">${esc(st[0])}</span>`)}${row("clipboard-check", "Revue manuelle", esc(d.location.review || "—"))}
      ${row("git-fork", "Ratio de détour école / santé", `${C.school.detour === null ? "—" : fmt(C.school.detour, 2)} / ${C.health.detour === null ? "—" : fmt(C.health.detour, 2)}`)}</div>
      <p class="meta" style="margin:0">${esc(d.location.note || "")}</p>`;
  } else {
    const hasDeclared = [D.paved_road, D.primary_school, D.middle_school, D.high_school, D.health_centre].some(v => v !== null);
    body = tabs + `<div class="access-metric"><span>Distance à la route éligible</span><strong>${C.road_direct_km === null ? NA : `${fmt(C.road_direct_km, 2)} <small>km</small>`}</strong><small>À vol d'oiseau · pistes comprises</small></div>
      <div><div class="sec-title">Accès aux services par le réseau</div><div class="rows">
        ${row("graduation-cap", "École la plus proche", kmv(C.school.network_km, 2))}${row("hospital", "Santé la plus proche", kmv(C.health.network_km, 2))}</div><p class="meta">Distances calculées sur le réseau routier OpenStreetMap.</p></div>
      <div class="pair"><div class="stat"><small>Population</small><b>${fmt(d.population)}</b></div><div class="stat"><small>Ménages</small><b>${fmt(d.households)}</b></div></div>
      <details class="comparison"><summary>Comparer aux distances déclarées (HCP)</summary>${hasDeclared ? `<div class="rows">
        ${row("route", "Route goudronnée", kmv(D.paved_road, 2))}${row("graduation-cap", "École primaire", kmv(D.primary_school, 2))}${row("school", "Collège", kmv(D.middle_school, 2))}
        ${row("library", "Lycée", kmv(D.high_school, 2))}${row("hospital", "Centre de santé", kmv(D.health_centre, 2))}</div>` : `<p class="meta">Aucune distance déclarée disponible pour ce douar.</p>`}</details>`;
  }
  const foot = `<button class="btn primary block" id="aNear" ${d.located ? "" : "disabled"}>Voir les services à proximité</button>
    <button class="btn block" id="aRoute" ${d.located && DATA.meta.engine === "prêt" ? "" : "disabled"}>Analyser un itinéraire</button>`;
  return ctxShell(head, body, foot);
}
function facilityCard(f) {
  const kind = f.t === "school" ? "Établissement scolaire" : "Établissement de santé";
  const head = `<div class="t"><h2>${esc(f.n || "(sans nom)")}</h2><div class="sub">${kind} · ${esc(SUB[f.t === "school" ? "edu" : "health"][f.g] || f.g)}</div></div>${closeBtn}`;
  const body = `<div class="rows">${row("map-pinned", "Commune", f.com ? esc(f.com) : '<span class="na">hors région</span>')}${row("map", "Province", f.prov ? esc(f.prov) : '<span class="na">hors région</span>')}
    ${row("tag", "Catégorie (source)", esc(f.cat || "Non précisée"))}${row("database", "Source", f.src === "official" ? "Liste officielle (data.gov.ma)" : "OpenStreetMap")}
    ${row("badge-check", "Localisation", `<span class="badge ${f.st === "confirme" ? "ok" : "warn"}">${esc(f.st)}</span>`)}</div>
    <div><div class="sec-title">Douars desservis (calcul réseau)</div><div class="rows">${row("house", "Douars dont c'est le plus proche", fmt(f.served))}${row("users", "Population de ces douars", fmt(f.servedPop))}</div></div>
    <p class="meta" style="margin:0">Capacité, effectifs, lits : non disponibles. Présence dans la source ≠ établissement ouvert.</p>`;
  return ctxShell(head, body, `<button class="btn block" id="aCenter">Centrer sur la carte</button>`);
}
function roadCard(r) {
  const head = `<div class="t"><h2>${esc(r.name || r.ref || "Tronçon sans nom")}</h2><div class="sub">Tronçon OSM ${esc(r.osm)}</div></div>${closeBtn}`;
  const body = `<div class="rows">${row("route", "Catégorie (highway)", esc(r.highway))}${row("ruler", "Longueur", `${fmt(r.length_m / 1000, 2)} <small>km</small>`)}${row("hash", "Référence", esc(r.ref || "—"))}
    ${row("layers", "Revêtement", r.surface ? esc(r.surface) : '<span class="na">non renseigné</span>')}${row("network", "Réseau de calcul", r.eligible ? "inclus" : "non inclus")}</div>`;
  return ctxShell(head, body, `<button class="btn primary block" id="aToRes" ${r.eligible ? "" : "disabled"}>Simuler sa fermeture</button>`);
}
function nearby() {
  const d = state.selected.data;
  Object.assign(state.layers, { edu: true, health: true });
  Object.keys(state.layers.sub.edu).forEach((k) => (state.layers.sub.edu[k] = true)); Object.keys(state.layers.sub.health).forEach((k) => (state.layers.sub.health[k] = true));
  refreshFacilities(); renderLayers(); applyLayers();
  map.flyTo({ center: [d.lon, d.lat], zoom: 13, duration: 900 });
}
async function showRoutes(d) {
  try {
    progress(true);
    const [s, h] = await Promise.all([api(`/route/${d.key}?service=school`), api(`/route/${d.key}?service=health`)]);
    const feats = [[s, COL.edu], [h, COL.health]].filter(([r]) => r.path).map(([r, color]) => ({ type: "Feature", properties: { color }, geometry: { type: "LineString", coordinates: r.path } }));
    map.getSource("path").setData({ type: "FeatureCollection", features: feats });
    if (feats.length) map.fitBounds(bboxOf(feats), { padding: pad(), duration: 800 });
    toast(feats.length ? "Itinéraires par la route : violet vers l'école, vert vers la santé" : "Aucun itinéraire réseau pour ce douar");
  } catch (e) { toast(e.message, true); } finally { progress(false); }
}

// ---- vue régionale
function regionalPanel() {
  const c = REGION_IND[state.regionInd], provs = DATA.meta.provinces;
  const loc = DATA.douars.features.map((f) => f.properties);
  const byProv = provs.map((p) => {
    const ds = loc.filter((x) => x.p === p), cs = DATA.communes.features.map((f) => f.properties).filter((x) => x.province === p);
    let v;
    if (c.provKey) v = DATA.meta.province_stats?.[p]?.[c.provKey] ?? null;
    else if (c.douar) v = median(ds.map((x) => x[c.douar]));
    else if (c.prop === "population") v = cs.reduce((a, x) => a + (x.population || 0), 0);
    else { const pop = cs.reduce((a, x) => a + (x.population || 0), 0), pl = ds.reduce((a, x) => a + x.pop, 0); v = pop ? 100 * pl / pop : null; }
    return { p, v };
  }).sort((a, b) => (b.v ?? -1) - (a.v ?? -1));
  const max = Math.max(...byProv.map((x) => x.v || 0)) || 1;
  const colorOf = (v) => v === null ? NO_DATA : c.ramp[c.stops.findIndex((t) => v < t) === -1 ? 4 : c.stops.findIndex((t) => v < t)];
  const coms = DATA.communes.features.map((f) => f.properties).filter((x) => (!state.province || x.province === state.province) && x[c.prop] !== null && x[c.prop] !== undefined)
    .sort((a, b) => c.worst === "asc" ? a[c.prop] - b[c.prop] : b[c.prop] - a[c.prop]).slice(0, 5);
  const dec = c.unit === "hab." ? 0 : 1;
  let sel = "";
  if (state.commune) {
    const x = communeProps(state.commune);
    sel = `<div class="stat"><small>Commune sélectionnée</small><b style="font-size:17px">${esc(x.name || x.name_ar)}</b><div class="note">${esc(x.province)} · ${fmt(x.n_located)}/${fmt(x.n_douars)} douars localisés · ${fmt(x.population)} hab.</div>
      <div class="note">${c.label} : <b>${x[c.prop] === null || x[c.prop] === undefined ? "pas de donnée" : fmt(x[c.prop], dec) + " " + c.unit}</b></div></div>`;
  }
  const head = `<div class="t"><h2>${c.label}</h2><div class="sub">${esc(c.def)}</div></div>`;
  const body = `${sel}<div><div class="sec-title">Par province${c.douar ? " (médiane des douars)" : c.provKey ? " (douars au profil publié)" : ""}</div><div class="bars">${byProv.map((x) => `<div class="bar" data-prov-only="${esc(x.p)}" title="Centrer sur ${esc(x.p)}"><span class="lab">${esc(x.p)}</span><div class="track"><div class="fill" style="width:${100 * (x.v || 0) / max}%;background:${colorOf(x.v)}"></div></div><span class="v">${x.v === null ? "—" : fmt(x.v, c.unit === "hab." ? 0 : 1)}</span></div>`).join("")}</div></div>
    <div><div class="sec-title">${c.worst === "asc" ? "Communes les moins couvertes" : c.prop === "population" ? "Communes les plus peuplées" : "Communes les moins bien desservies"}${state.province ? " · " + esc(state.province) : ""}</div>
      <div class="mini-list">${coms.map((x, i) => `<button data-code="${x.code}" data-prov="${esc(x.province)}" class="${x.code === state.commune ? "on" : ""}"><span class="rank">${i + 1}</span><span class="nm">${esc(x.name || x.name_ar)}<small>${esc(x.province)}</small></span><span class="val">${fmt(x[c.prop], dec)} ${c.unit}</span></button>`).join("")}</div></div>`;
  const foot = state.province || state.commune ? `<button class="btn block" id="backRegion">Retour à la région</button>` : "";
  return ctxShell(head, body, foot);
}
function renderKpis() {
  const el = $("#kpis"), on = state.page === "regionale";
  el.hidden = !on; $(".app").classList.toggle("with-kpis", on);
  if (!on) return;
  const r = DATA.meta.region, rai = DATA.meta.rai_proxy_pct[2000];
  const k = (lab, val, note, tip) => `<div class="kpi" title="${esc(tip)}"><small>${lab}</small><b>${val}</b><span class="kpi-note">${note}</span></div>`;
  const pilot = DATA.meta.run.dataset === "tanger-assilah", cover = 100 * r.pop_located / r.population;
  el.innerHTML = k("Population rurale des douars", fmt(r.population), `${fmt(r.n_douars)} douars · RGPH 2024`, "Population RGPH 2024 des douars du périmètre affiché (hors centres urbains et nomades).") +
    k("Douars localisés", fmt(r.n_located), `${fmt(cover, 0)} % de la population`, `${fmt(r.n_located)} douars sur ${fmt(r.n_douars)} ont un point (${pilot ? "coordonnées officielles HCP" : "positions OpenStreetMap et GeoNames"}) ; population des douars localisés : ${fmt(r.pop_located)} sur ${fmt(r.population)}.`) +
    k("Route goudronnée à moins de 2 km", r.hcp_paved_2km_pct === null ? "—" : `${fmt(r.hcp_paved_2km_pct, 1)} %`, "distances déclarées HCP", `Part de la population des douars dont la distance moyenne déclarée au RGPH 2024 vers une route goudronnée est inférieure ou égale à 2 km (${fmt(r.hcp_paved_known_pop)} habitants avec une distance publiée ; profils masqués exclus). C'est la définition du RAI (ODD 9.1.1) appliquée aux données officielles.`) +
    k("RAI proxy OpenStreetMap", rai === undefined ? "—" : `${fmt(Math.floor(rai * 10) / 10, 1)} %`, "toute voie carrossable, pistes comprises", "Part de la population des douars localisés à moins de 2 km (vol d'oiseau) d'une voie éligible d'OpenStreetMap, pistes comprises. Proxy non officiel : il mesure la présence d'une voie, pas son revêtement.");
}

// ---- accessibilité
function accessRows() {
  const ind = accessInd();
  return DATA.douars.features.map((f) => f.properties).filter((x) => (!state.province || x.p === state.province) && (!state.commune || x.cc === state.commune)).map((x) => ({ ...x, v: x[ind] }));
}
function accessCaveat() {
  if (state.access.service === "health" && state.province !== "Chefchaouen")
    return "Hors Chefchaouen, OpenStreetMap ne recense qu'une partie des centres de santé : ces distances sont des majorants. Distance officielle : Vue régionale, indicateur Santé HCP.";
  if (state.access.service === "school")
    return "Écoles cartographiées, tous niveaux confondus ; les unités satellites du primaire n'y figurent pas. Distance officielle au primaire : fiche du douar, distances déclarées au RGPH 2024.";
  return "";
}
function accessPanel() {
  const rows = accessRows(), t = state.access.threshold, ind = accessInd();
  const far = rows.filter((x) => x.v !== null && x.v > t), none = rows.filter((x) => x.v === null);
  const popAll = rows.reduce((a, x) => a + x.pop, 0), popFar = far.reduce((a, x) => a + x.pop, 0);
  const top = [...far].sort((a, b) => b.v - a.v).slice(0, 5);
  const head = `<div class="t"><h2>Au-delà de ${fmt(t, 1)} km</h2><div class="sub">${INDICATORS[ind].label} · ${esc(state.commune ? communeProps(state.commune)?.name : state.province || (DATA.meta.run.dataset === "tanger-assilah" ? "Tanger-Assilah" : "région TTA"))}</div></div>`;
  const body = `<div class="pair"><div class="stat"><small>Douars concernés</small><b>${fmt(far.length)}</b><div class="note">sur ${fmt(rows.length)} localisés</div></div>
      <div class="stat"><small>Population concernée</small><b>${fmt(popFar)}</b><div class="note">${fmt(100 * popFar / Math.max(popAll, 1), 1)} % de la population des douars localisés</div></div></div>
    <div class="rows">${row("sigma", "Distance médiane (tous les douars)", kmv(median(rows.map((x) => x.v)), 2))}${row("circle-help", "Sans distance calculée", fmt(none.length))}</div>
    ${accessCaveat() ? `<p class="meta">${accessCaveat()}</p>` : ""}
    <div><div class="sec-title">Les 5 douars les moins bien desservis</div><div class="mini-list">${top.map((x, i) => `<button data-k="${x.k}"><span class="rank">${i + 1}</span><span class="nm"><span class="ar">${esc(x.n)}</span><small>${esc(x.c)} · ${fmt(x.pop)} hab.</small></span><span class="val">${fmt(x.v, 1)} km</span></button>`).join("") || '<span class="meta">Aucun douar au-delà du seuil.</span>'}</div></div>`;
  return ctxShell(head, body, `<button class="btn block" id="allRes" ${far.length ? "" : "disabled"}>Voir tous les résultats (${fmt(far.length)})</button>`);
}
function openAccessTable() {
  const per = 12, t = state.access.threshold, ind = accessInd();
  const draw = () => {
    const a = state.access, far = accessRows().filter((x) => x.v !== null && x.v > t).sort((x, y) => a.sort === "pop" ? y.pop - x.pop : y.v - x.v);
    const pages = Math.max(1, Math.ceil(far.length / per)); a.page = Math.min(a.page, pages - 1);
    const slice = far.slice(a.page * per, a.page * per + per);
    $("#modalTitle").textContent = `${INDICATORS[ind].label} — douars au-delà de ${fmt(t, 1)} km (${fmt(far.length)})`;
    $("#modalBody").innerHTML = `<table class="tbl"><tr><th>#</th><th>Douar</th><th>Commune</th><th>Province</th><th class="sort" data-s="pop">Population ▾</th><th class="sort" data-s="dist">Distance ▾</th></tr>
      ${slice.map((x, i) => `<tr class="click" data-k="${x.k}"><td>${a.page * per + i + 1}</td><td class="ar">${esc(x.n)}</td><td>${esc(x.c)}</td><td>${esc(x.p)}</td><td class="num">${fmt(x.pop)}</td><td class="num">${fmt(x.v, 2)} km</td></tr>`).join("")}</table>
      <div class="pager"><span>Page ${a.page + 1} / ${pages}</span><button class="btn" id="pgPrev" ${a.page ? "" : "disabled"} aria-label="Page précédente">‹</button><button class="btn" id="pgNext" ${a.page < pages - 1 ? "" : "disabled"} aria-label="Page suivante">›</button></div>`;
    $("#pgPrev").onclick = () => { a.page--; draw(); }; $("#pgNext").onclick = () => { a.page++; draw(); };
    $$("#modalBody th.sort").forEach((th) => th.onclick = () => { a.sort = th.dataset.s; a.page = 0; draw(); });
    $$("#modalBody tr.click").forEach((tr) => tr.onclick = () => { $("#modal").close(); selectDouar(tr.dataset.k); });
  };
  draw(); $("#modal").showModal();
}

// ---- résilience
function clearResilience() { ["res-closed", "res-route", "res-aff"].forEach((s) => map.getSource(s)?.setData(EMPTY)); }
async function runResilience() {
  const r = state.res; if (!r.segment) return;
  r.busy = true; renderToolbar(); progress(true);
  try {
    const res = await api("/resilience", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ segments: [r.segment.i], service: r.service }) });
    r.result = res; r.resultService = r.service;
    const seg = DATA.roads?.features.find((f) => f.properties.i === r.segment.i);
    map.getSource("res-closed").setData({ type: "FeatureCollection", features: seg ? [seg] : [] });
    map.getSource("res-aff").setData({ type: "FeatureCollection", features: res.affected.filter((a) => a.lon !== null).map((a) => ({ type: "Feature", properties: a, geometry: { type: "Point", coordinates: [a.lon, a.lat] } })) });
    const rf = routeFeatures(res.route);
    map.getSource("res-route").setData({ type: "FeatureCollection", features: rf });
    r.douar = res.affected.find((a) => !a.lost)?.k || null;
    const all = [...(seg ? [seg] : []), ...rf]; if (all.length) map.fitBounds(bboxOf(all), { padding: { top: 70, bottom: 60, left: 50, right: 60 }, duration: 800 });
    toast("Simulation terminée");
  } catch (e) { toast(e.message, true); }
  r.busy = false; progress(false); renderToolbar(); renderSide();
}
const routeFeatures = (rt) => rt ? [["before", rt.before], ["after", rt.after]].filter(([, c]) => c).map(([kind, c]) => ({ type: "Feature", properties: { kind }, geometry: { type: "LineString", coordinates: c } })) : [];
async function showResRoute(key) {
  try {
    progress(true);
    const rt = await api(`/resilience/route/${encodeURIComponent(key)}?service=${state.res.resultService || state.res.service}`);
    state.res.douar = key;
    const rf = routeFeatures(rt); map.getSource("res-route").setData({ type: "FeatureCollection", features: rf });
    if (rf.length) map.fitBounds(bboxOf(rf), { padding: { top: 70, bottom: 60, left: 50, right: 60 }, duration: 700 });
    else toast("Pas d'itinéraire alternatif : ce douar perd l'accès au service.");
    renderSide();
  } catch (e) { toast(e.message, true); } finally { progress(false); }
}
function resiliencePanel() {
  const r = state.res.result, svc = state.res.resultService || "health", x = r.services[svc];
  const anyAlt = r.affected.some((a) => !a.lost);
  const list = r.affected.slice(0, 5);
  const head = `<div class="t"><h2>Analyse de la coupure</h2><div class="sub">${esc(state.res.segment?.name || state.res.segment?.ref || state.res.segment?.osm)} fermé (simulation) · accès ${svc === "health" ? "à la santé" : "à l'éducation"}</div></div>`;
  const body = `<div class="pair"><div class="stat"><small>Population affectée</small><b>${fmt(x.population_affected)}</b></div><div class="stat"><small>Douars déconnectés</small><b>${fmt(x.douars_lost)}</b></div>
      <div class="stat"><small>Allongement moyen</small><b>${x.douars_longer ? fmt(x.mean_extra_km, 1) : "—"}</b><div class="note">${x.douars_longer ? `km · ${fmt(x.douars_longer)} douar${x.douars_longer > 1 ? "s" : ""}` : "aucun"}</div></div>
      <div class="stat"><small>Itinéraire alternatif</small><b style="font-size:18px">${anyAlt ? "Disponible" : x.douars_lost ? "Aucun" : "—"}</b></div></div>
    ${!x.douars_lost && !x.douars_longer ? '<div class="note-box">Aucun douar affecté pour ce service : un itinéraire équivalent existe ou le tronçon n\'est sur aucun plus court chemin.</div>' : ""}
    ${list.length ? `<div><div class="sec-title">Douars affectés — choisir un itinéraire</div><div class="mini-list">${list.map((a, i) => `<button data-k="${a.k}" class="${a.k === state.res.douar ? "on" : ""}"><span class="rank">${i + 1}</span><span class="nm"><span class="ar">${esc(a.n)}</span><small>${fmt(a.pop)} hab.</small></span><span class="val">${a.lost ? '<span class="badge bad">perdu</span>' : `+${fmt(a.after_km - a.before_km, 1)} km`}</span></button>`).join("")}</div></div>` : ""}
    <p class="meta" style="margin:0">Simulation de vulnérabilité du réseau OSM, pas une prédiction. Pas de temps de trajet (vitesses non documentées).</p>`;
  return ctxShell(head, body);
}

// ------------------------------------------------------------------ page Données (onglets, pagination)
async function renderDataPage() {
  const el = $("#dataPage");
  if (!DATA.quality) { el.innerHTML = '<div class="skeleton" style="width:40%"></div>'; DATA.quality = await api("/quality"); }
  const q = DATA.quality, c = q.counts, T = state.dataTab;
  const tabs = [["couverture", "Couverture"], ["anomalies", "Anomalies"], ["sources", "Sources"], ["methode", "Méthodologie"]];
  const stat = (l, v, n = "") => `<div class="stat"><small>${l}</small><b>${v}</b><div class="note">${n}</div></div>`;
  let body = "";
  if (T === "couverture") {
    body = `<div class="data-stats">${stat("Douars recensés", fmt(c.recenses), "RGPH 2024")}${stat("Géolocalisés", fmt(c.geolocalises), "points disponibles")}${(DATA.meta.run.dataset === "tanger-assilah" ? stat("Coordonnées officielles", fmt(c.officielles), "source HCP") : stat("Coordonnées validées", fmt(c.valides), "revue terrain"))}${stat("Coordonnées manquantes", fmt(c.manquants))}${stat("Couverture pondérée", fmt(c.pop_coverage_pct, 1) + " %", "par la population")}</div>
      <div class="data-columns">
        <div class="card"><h4>Statut des points</h4>${Object.entries(q.by_status).map(([k, v]) => `<div class="row"><span class="k">${esc(lab(k))}</span><span class="v">${fmt(v)}</span></div>`).join("")}</div>
        <div class="card"><h4>Source des coordonnées</h4>${Object.entries(q.by_source).map(([k, v]) => `<div class="row"><span class="k">${esc(lab(k))}</span><span class="v">${fmt(v)}</span></div>`).join("")}</div>
        <div class="card"><h4>Établissements par source</h4><table class="tbl"><tr><th>Type</th><th>Source</th><th>Localisation</th><th>N</th></tr>${q.facilities.map((x) => `<tr><td>${x.facility_type === "school" ? "École" : "Santé"}</td><td>${esc(lab(x.source))}</td><td>${esc(lab(x.geoloc_status))}</td><td class="num">${fmt(x.n)}</td></tr>`).join("")}</table></div></div>`;
  } else if (T === "anomalies") {
    const src = state.dataSrc || "", flag = state.dataFlag || "", per = 10;
    const an = q.anomalies.filter((a) => (!src || a.src === src) && (!flag || a.flags.includes(flag)));
    const pages = Math.max(1, Math.ceil(an.length / per)); state.dataPage = Math.min(state.dataPage, pages - 1);
    body = `<div class="card" style="min-height:0"><h4>Anomalies géographiques à examiner (${fmt(an.length)})<span style="flex:1"></span>
        <select id="dsSrc"><option value="">Toutes les sources</option>${["osm", "geonames", "aucune"].map((s) => `<option ${s === src ? "selected" : ""}>${s}</option>`).join("")}</select>
        <select id="dsFlag"><option value="">Tous les signaux</option>${[["shared_point", "Point partagé"], ["far_from_fraction", "Loin de sa fraction"], ["outside_rough_bbox", "Hors emprise"], ["hors_commune_declaree", "Hors commune déclarée"]].map(([v, l]) => `<option value="${v}" ${v === flag ? "selected" : ""}>${l}</option>`).join("")}</select></h4>
      <table class="tbl"><tr><th>Douar</th><th>Code</th><th>Commune</th><th>Province</th><th>Source</th><th>Signaux</th></tr>
      ${an.slice(state.dataPage * per, state.dataPage * per + per).map((a) => `<tr class="click" data-k="${a.k}"><td class="ar">${esc(a.n)}</td><td class="num">${esc(a.code)}</td><td>${esc(a.c)}</td><td>${esc(a.p)}</td><td>${esc(a.src)}</td><td>${a.flags.map((f) => `<span class="badge warn">${esc(f.replaceAll("_", " "))}</span>`).join(" ")}</td></tr>`).join("") || '<tr><td colspan="6" class="meta">Aucune anomalie pour ces filtres.</td></tr>'}</table>
      <div class="pager"><span>Page ${state.dataPage + 1} / ${pages}</span><button class="btn" id="dpPrev" ${state.dataPage ? "" : "disabled"}>‹</button><button class="btn" id="dpNext" ${state.dataPage < pages - 1 ? "" : "disabled"}>›</button></div></div>`;
  } else if (T === "sources") {
    body = `<div class="card"><h4>Sources et dates</h4><table class="tbl"><tr><th>Donnée</th><th>Date</th><th>Licence</th></tr>${q.sources.map((s) => `<tr><td>${esc(s.name)}</td><td>${esc(s.date)}</td><td>${esc(s.licence)}</td></tr>`).join("")}
      <tr><td>Fonds de carte : imagerie et cartes Esri ; relief AWS Terrain Tiles</td><td>—</td><td>conditions des fournisseurs (attribution affichée)</td></tr></table>
      <p class="meta">Exécution du pipeline : ${esc(DATA.meta.run.run_at_utc)} UTC · données réelles · CRS ${esc(DATA.meta.run.crs_work)}.</p></div>`;
  } else {
    body = `<div style="display:grid;grid-template-columns:1.2fr 1fr;gap:12px;min-height:0"><div class="card"><h4>Définitions</h4><div class="rows">
      <div class="row"><span class="k"><b>Distance HCP (déclarée)</b> — distances du RGPH 2024 par douar ; méthode non documentée dans le classeur.</span></div>
      <div class="row"><span class="k"><b>Distance réseau</b> — raccordement du point du douar au sommet routier le plus proche (≤ ${fmt(DATA.meta.run.snap_tolerance_m)} m) + plus court chemin sur les routes éligibles jusqu'à l'établissement le plus proche. Mode route, sentiers exclus.</span></div>
      <div class="row"><span class="k"><b>Vol d'oiseau</b> — distance en ligne droite au plus proche établissement ou à la route éligible.</span></div>
      <div class="row"><span class="k"><b>RAI Proxy</b> — part de la population des douars localisés à moins de 2 km d'une route éligible ; territorial, non officiel, pas de score par douar.</span></div>
      <div class="row"><span class="k"><b>Surface d'accessibilité</b> — même règle que les douars appliquée à chaque cellule (~330 m) ; ce n'est pas une population.</span></div>
      <div class="row"><span class="k"><b>Résilience</b> — retrait d'un tronçon et recalcul exact des distances ; vulnérabilité du réseau, pas une prédiction.</span></div>
      <div class="row"><span class="k"><b>Seuils</b> — ${fmt(DATA.meta.thresholds_m.school / 1000)} km (école), ${fmt(DATA.meta.thresholds_m.health / 1000)} km (santé) : paramètres d'analyse, pas des normes.</span></div></div></div>
      <div class="card" style="min-height:0"><h4>Contrôles du pipeline</h4><table class="tbl"><tr><th>Contrôle</th><th>Statut</th><th>N</th></tr>${q.pipeline_checks.map((x) => `<tr><td>${esc(x.check)}</td><td><span class="badge ${x.status === "OK" ? "ok" : "warn"}">${esc(x.status)}</span></td><td class="num">${fmt(x.n_issues)}</td></tr>`).join("")}</table></div></div>`;
  }
  el.innerHTML = `<div class="data-tabs" role="tablist">${tabs.map(([k, l]) => `<button role="tab" data-dt="${k}" class="${k === T ? "on" : ""}" aria-selected="${k === T}">${l}</button>`).join("")}</div><div class="data-body" style="grid-template-rows:${T === "couverture" ? "auto minmax(0,1fr)" : "minmax(0,1fr)"}">${body}</div>`;
  $$("[data-dt]", el).forEach((b) => b.onclick = () => { state.dataTab = b.dataset.dt; state.dataPage = 0; renderDataPage(); });
  const on = (s, ev, fn) => { const x = $(s, el); if (x) x.addEventListener(ev, fn); };
  on("#dsSrc", "change", (e) => { state.dataSrc = e.target.value; state.dataPage = 0; renderDataPage(); });
  on("#dsFlag", "change", (e) => { state.dataFlag = e.target.value; state.dataPage = 0; renderDataPage(); });
  on("#dpPrev", "click", () => { state.dataPage--; renderDataPage(); }); on("#dpNext", "click", () => { state.dataPage++; renderDataPage(); });
  $$("tr.click", el).forEach((tr) => tr.onclick = () => { location.hash = "#carte"; setTimeout(() => selectDouar(tr.dataset.k), 60); });
}

// ------------------------------------------------------------------ recherche
function wireSearch(input, box) {
  let t;
  input.addEventListener("input", () => {
    clearTimeout(t);
    t = setTimeout(async () => {
      const q = input.value.trim(); if (q.length < 2) { box.hidden = true; return; }
      const res = await api(`/search?q=${encodeURIComponent(q)}&limit=8`);
      box.innerHTML = res.length ? res.map((r) => `<button data-k="${r.k}"><span class="ar">${esc(r.n)}</span><small>${esc(r.c)} · ${esc(r.p)}${r.located ? "" : " · non localisé"}</small></button>`).join("") : '<div class="meta" style="padding:10px">Aucun douar trouvé</div>';
      box.hidden = false;
      $$("button", box).forEach((b) => b.onclick = () => { box.hidden = true; input.value = ""; selectDouar(b.dataset.k); });
    }, 200);
  });
  input.addEventListener("keydown", (e) => { if (e.key === "Escape") box.hidden = true; });
}

// ------------------------------------------------------------------ navigation
const PAGES = ["regionale", "carte", "accessibilite", "simulation", "resilience", "donnees"];
function route() {
  const previousPage = state.page;
  const page = (location.hash || "#regionale").slice(1);
  state.page = PAGES.includes(page) ? page : "regionale";
  $$(".nav a").forEach((a) => {
    const active = a.dataset.page === state.page;
    a.classList.toggle("active", active);
    if (active) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  if (state.page === "simulation") drawProposal();
  $("#navMobile").value = state.page;
  $("#dataPage").hidden = state.page !== "donnees"; $("#mapwrap").style.visibility = state.page === "donnees" ? "hidden" : "visible";
  if (state.page !== "carte" && state.page !== "accessibilite" && state.selected?.type !== "commune") state.selected = null;
  if (state.page !== "resilience") clearResilience(); else if (state.res.segment) map.setFilter("sel-road", ["==", ["get", "i"], state.res.segment.i]);
  $("#locator").classList.toggle("hidden", !state.opts.locator || state.page === "donnees");
  renderKpis(); renderToolbar(); renderLayers(); applyLayers(); renderSide(); renderCrumbs();
  if (state.page === "regionale" && previousPage !== "regionale" && !state.province && !state.commune) {
    const b = DATA.region.bounds;
    map.fitBounds([[b[0], b[1]], [b[2], b[3]]], { padding: 30, duration: 400 });
  }
  if (state.page === "donnees") renderDataPage();
}

document.addEventListener("click", (e) => {
  if (!e.target.closest(".search")) $("#searchResults").hidden = true;
  if (!e.target.closest(".tb-search") && $("#tbResults")) $("#tbResults").hidden = true;
  if (!e.target.closest(".settings")) $("#settingsPop").hidden = true;
  if (!e.target.closest(".adv") && $("#advPop")) $("#advPop").hidden = true;
});
$$(".basemaps button").forEach((b) => b.onclick = () => setBase(b.dataset.base));
$("#themeBtn").onclick = () => {
  const r = document.documentElement;
  r.dataset.theme = r.dataset.theme === "light" ? "dark" : "light";
  $("#themeBtn").setAttribute("aria-pressed", String(r.dataset.theme === "dark"));
  $("#themeBtn").textContent = r.dataset.theme === "dark" ? "Clair" : "Sombre";
  setBase(state.basemap);
};
$(".skip-link").onclick = (e) => { e.preventDefault(); $("#toolbar").focus(); };
$("#settingsBtn").onclick = (e) => { const p = $("#settingsPop"); p.hidden = !p.hidden; e.currentTarget.setAttribute("aria-expanded", String(!p.hidden)); };
$("#optLabels").onchange = (e) => { state.opts.labels = e.target.checked; setBase(state.basemap); };
$("#optMask").onchange = (e) => { state.opts.mask = e.target.checked; applyLayers(); };
$("#optLocator").onchange = (e) => { state.opts.locator = e.target.checked; $("#locator").classList.toggle("hidden", !e.target.checked); };
$("#navMobile").onchange = (e) => (location.hash = "#" + e.target.value);
$("#zoomIn").onclick = () => map.zoomIn(); $("#zoomOut").onclick = () => map.zoomOut();
$("#homeBtn").onclick = () => { clearSelection(false); setTerritory(null); };
$("#locator").onclick = () => { if (state.page === "donnees") location.hash = "#carte"; clearSelection(false); setTerritory(null); };
$("#pitchBtn").onclick = (e) => {
  state.pitched = !state.pitched; e.currentTarget.classList.toggle("on", state.pitched); e.currentTarget.setAttribute("aria-pressed", String(state.pitched));
  if (state.pitched) { map.setTerrain({ source: "dem", exaggeration: 1.5 }); map.easeTo({ pitch: 58, duration: 700 }); }
  else { map.easeTo({ pitch: 0, duration: 500 }); setTimeout(() => map.setTerrain(null), 520); }
};
$("#fsBtn").onclick = () => document.fullscreenElement ? document.exitFullscreen() : $(".app").requestFullscreen?.();
$("#modalClose").onclick = () => $("#modal").close();
wireSearch($("#globalSearch"), $("#searchResults"));

(async function init() {
  progress(true);
  try {
    const [meta, region, douars, facilities, communes, provinces] = await Promise.all(["/meta", "/region", "/douars", "/facilities", "/communes", "/provinces"].map((p) => api(p)));
    communes.features.forEach((f) => { const p = f.properties; p.coverage_pct = p.n_douars ? 100 * (p.n_located || 0) / p.n_douars : null; });
    Object.assign(DATA, { meta, region, douars, facilities, communes, provinces, roads: null });
    // le réseau routier (80 000 tronçons) arrive en arrière-plan : l'interface s'affiche sans l'attendre
    api("/roads").then((r) => { DATA.roads = r; if (map.getSource("roads")) map.getSource("roads").setData(r); }).catch((e) => toast(`Réseau routier indisponible : ${e.message}`, true));
    $("#dataBadge").innerHTML = `Données réelles · calcul du ${esc(meta.run.run_at_utc.slice(0, 10))} · moteur réseau : <span id="engSt">${esc(meta.engine)}</span>`;
    $("#datasetStatus").textContent = "Données réelles · RGPH 2024";
    $("#datasetStatus").title = `Calcul du ${meta.run.run_at_utc.slice(0, 10)}`;
    if (meta.run.dataset === "tanger-assilah") {
      $("#datasetStatus").textContent = "Pilote Tanger-Assilah";
      $(".provisional").textContent = "Douars HCP · services OSM";
      $(".provisional").title = "Coordonnées officielles HCP. Routes et établissements issus d’OpenStreetMap.";
    }
    fetch("/api/locator.svg").then((r) => r.ok ? r.text() : "").then((svg) => { $("#locatorSvg").innerHTML = svg; }).catch(() => {});
    const go = () => { addLayers(); map.fitBounds([[region.bounds[0], region.bounds[1]], [region.bounds[2], region.bounds[3]]], { padding: 40, duration: 0 }); $(".maplibregl-ctrl-attrib")?.classList.remove("maplibregl-compact-show"); window.addEventListener("hashchange", route); route(); progress(false);
      // recadrage une fois la mise en page stabilisée (indicateurs, panneau)
      requestAnimationFrame(() => { map.resize(); map.fitBounds([[region.bounds[0], region.bounds[1]], [region.bounds[2], region.bounds[3]]], { padding: 30, duration: 0 }); }); };
    mapReady.then(go);
    if (meta.engine !== "prêt") pollEngine();
  } catch (e) { progress(false); $("#toolbar").innerHTML = `<span class="badge bad">Données indisponibles : ${esc(e.message)}</span><span class="meta">Lancer le pipeline (python -m rifaccess.pipeline) puis redémarrer l'API.</span>`; }
})();
async function pollEngine() {
  const m = await api("/meta"); DATA.meta.engine = m.engine; const s = $("#engSt"); if (s) s.textContent = m.engine;
  if (m.engine === "en préparation") return setTimeout(pollEngine, 3000);
  if (["resilience", "simulation"].includes(state.page)) { renderToolbar(); renderSide(); }
  if (state.selected?.type === "douar") renderSide();
}
