"""API RifAccess (FastAPI) + interface web statique.

    uvicorn app.api.main:app --host 127.0.0.1 --port 8000

Données : sorties du pipeline sur données réelles (python -m rifaccess.pipeline). Le moteur de résilience se construit en arrière-plan
au démarrage (~20 s), ou à la première requête qui en a besoin ; /api/meta indique quand il est prêt.
"""
import gzip
import json
import struct
import threading
import zlib
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from fastapi import FastAPI, HTTPException
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from pyproj import Transformer

from rifaccess.resilience import ResilienceEngine

from .store import Store, _num

WEB = Path(__file__).resolve().parents[1] / "web"
S: Store = None
ENGINE = {"status": "en préparation", "engine": None, "error": None}
CACHE = {}
_ENGINE_LOCK = threading.Lock()


def _build_engine():
    """Construit le moteur réseau une seule fois, même si plusieurs fils le demandent en même temps."""
    with _ENGINE_LOCK:
        if ENGINE["engine"] is not None or ENGINE["error"] is not None:
            return
        try:
            d = S.douars_work[S.douars_work["analysable"].astype(bool)].reset_index(drop=True)
            roads = S.roads_work[S.roads_work["eligible"].astype(bool)]
            engine = ResilienceEngine(roads, d, S.facilities_work, S.cfg["snap_tolerance_m"])
            ENGINE["douars"] = d
            ENGINE["engine"] = engine
            ENGINE["status"] = "prêt"
        except Exception as e:  # l'API reste utilisable sans le module de résilience
            ENGINE["status"], ENGINE["error"] = "erreur", str(e)


def _engine():
    """Moteur réseau, construit à la demande s'il n'est pas prêt. Sur un hébergement serverless (Vercel),
    l'instance peut être gelée entre deux requêtes et le fil de démarrage ne pas avoir fini."""
    if ENGINE["engine"] is None:
        _build_engine()
    return ENGINE["engine"]


def _prepare():
    _build_engine()
    if ENGINE["engine"] is not None:
        for s in ("school", "health"):   # surfaces préparées d'avance (quelques secondes chacune)
            try:
                _surface(s)
            except Exception:  # la surface sera recalculée à la première requête
                pass


@asynccontextmanager
async def lifespan(_):
    global S
    S = Store()
    threading.Thread(target=_prepare, daemon=True).start()
    threading.Thread(target=_warm, daemon=True).start()
    yield


def _warm():
    """Prépare en arrière-plan les réponses lourdes pour que le premier affichage soit rapide."""
    for fn in (locator, region, douars, facilities, communes, provinces, roads):
        try:
            fn()
        except Exception:  # une erreur réapparaîtra (et sera journalisée) à la vraie requête
            pass


app = FastAPI(title="RifAccess API", lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=1000)


@app.middleware("http")
async def revalidate_static(request, call_next):
    """Fichiers de l'interface : revalidés à chaque chargement (évite une page servie depuis un vieux cache)."""
    response = await call_next(request)
    if not request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


def fc(features):
    return {"type": "FeatureCollection", "features": features}


def geom(g, nd=5):
    return shapely.geometry.mapping(shapely.set_precision(g, 10 ** -nd))


def cached(key, fn):
    """Met en cache le JSON sérialisé et compressé une seule fois (recompresser 25 Mo à chaque requête prend ~8 s)."""
    if key not in CACHE:
        body = fn()
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
        CACHE[key] = gzip.compress(body, compresslevel=6)
    return Response(CACHE[key], media_type="application/json", headers={"Content-Encoding": "gzip"})


# ---------------------------------------------------------------- métadonnées et synthèses
@app.get("/api/meta")
def meta():
    rai = {int(r.threshold_m): _num(r.rai_proxy_pct, 3) for r in S.rai.itertuples()}   # l'interface tronque à 1 décimale
    return {"run": S.meta, "region": S.summary(), "rai_proxy_pct": rai, "thresholds_m": S.thresholds,
            "provinces": sorted(S.douars["province"].dropna().unique()),
            "province_stats": {p: {k: v for k, v in S.summary(province=p).items() if k.startswith("hcp_")}
                               for p in sorted(S.douars["province"].dropna().unique())},
            "engine": ENGINE["status"], "engine_error": ENGINE["error"],
            "osm": S.osm_meta, "official_services": S.merge_meta}


@app.get("/api/summary")
def summary(province: str | None = None, commune: str | None = None):
    return S.summary(province, commune)


@app.get("/api/locator.svg")
def locator():
    """Carte de situation : les 12 régions du Maroc (communes OSM du dépôt morocco-communes, ODbL), région 01 (TTA)
    mise en évidence. Contours fortement simplifiés : illustration de situation, pas une carte de référence."""
    if "locator" not in CACHE:
        geo = Path(__file__).resolve().parents[2] / "data" / "external" / "morocco-communes" / "data" / "v1" / "geometry"
        regions = {}
        for f in sorted(geo.glob("[0-9][0-9].topojson")):
            g = gpd.read_file(f, layer="communes")
            # fermer les petits interstices entre communes, puis simplifier
            regions[f.stem] = g.geometry.make_valid().union_all().buffer(0.03).buffer(-0.03).simplify(0.08)
        allg = shapely.union_all(list(regions.values()))
        x0, y0, x1, y1 = allg.bounds
        k, cx = 200 / (y1 - y0), np.cos(np.radians((y0 + y1) / 2))
        w = (x1 - x0) * cx * k

        def path(g):
            out = []
            for poly in getattr(g, "geoms", [g]):
                if poly.geom_type != "Polygon" or poly.area < 0.02:
                    continue
                pts = [f"{(x - x0) * cx * k:.1f},{(y1 - y) * k:.1f}" for x, y in poly.exterior.coords]
                out.append("M" + "L".join(pts) + "Z")
            return "".join(out)

        others = "".join(f'<path class="reg" d="{path(g)}"/>' for code, g in regions.items() if code != "01")
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-4 -4 {w + 8:.0f} 208" role="img" '
               f'aria-label="Situation de la région Tanger-Tétouan-Al Hoceïma au Maroc">'
               f'<path class="country" d="{path(allg)}"/>{others}<path class="tta" d="{path(regions["01"])}"/></svg>')
        CACHE["locator"] = svg.encode("utf-8")
    return Response(CACHE["locator"], media_type="image/svg+xml")


@app.get("/api/communes")
def communes():
    def build():
        st = S.communes_stats
        feats = []
        for r in S.communes.itertuples():
            x = st.loc[r.commune_code_7] if r.commune_code_7 in st.index else None
            props = {"code": r.commune_code_7, "name_ar": r.commune_ar, "name": r.name_osm_latin, "province": r.province,
                     "area_km2": _num(r.area_km2, 1)}
            if x is not None:
                props.update(n_douars=int(x.n_douars), n_located=int(x.n_located), population=int(x.population),
                             school_med_km=_num(x.school_med_m / 1000, 2), health_med_km=_num(x.health_med_m / 1000, 2),
                             road_med_km=_num(x.road_med_m / 1000, 2),
                             school_far_pct=_num(100 * x.school_pop_far / x.pop_located, 1) if x.pop_located else None,
                             health_far_pct=_num(100 * x.health_pop_far / x.pop_located, 1) if x.pop_located else None,
                             hcp_health_med_km=_num(x.hcp_health_med_km, 1), hcp_paved_2km_pct=_num(x.hcp_paved_2km_pct, 1))
            feats.append({"type": "Feature", "geometry": geom(r.geometry.simplify(0.0003), 4), "properties": props})
        return fc(feats)
    return cached("communes", build)


@app.get("/api/provinces")
def provinces():
    def build():   # provinces complètes (communes urbaines comprises), d'après les limites OSM de la région
        g = S.communes_all.dissolve("province", as_index=False)
        feats = []
        for r in g.itertuples():
            parts = [p for p in getattr(r.geometry, "geoms", [r.geometry]) if p.geom_type == "Polygon" and p.area > 1e-4]  # résidus de fusion retirés
            main = max(parts, key=lambda p: p.area)
            lp = main.representative_point()                                       # une seule étiquette, sur la partie principale
            feats.append({"type": "Feature", "geometry": geom(shapely.MultiPolygon(parts).simplify(0.0005), 4),
                          "properties": {"province": r.province, "lx": round(lp.x, 4), "ly": round(lp.y, 4)}})
        return fc(feats)
    return cached("provinces", build)


@app.get("/api/region")
def region():
    """Limite de la région TTA et masque (monde moins la région) pour atténuer l'extérieur."""
    def build():
        reg = S.region.simplify(0.0005)
        polys = sorted(getattr(reg, "geoms", [reg]), key=lambda p: p.area, reverse=True)
        world = [[-180, -85], [180, -85], [180, 85], [-180, 85], [-180, -85]]
        holes = [[[round(x, 4), round(y, 4)] for x, y in p.exterior.coords] for p in polys if p.area > 1e-4]
        return {"outline": {"type": "Feature", "properties": {}, "geometry": geom(reg, 4)},
                "mask": {"type": "Feature", "properties": {}, "geometry": {"type": "Polygon", "coordinates": [world] + holes}},
                "bounds": [round(v, 4) for v in reg.bounds]}
    return cached("region", build)


@app.get("/api/douars")
def douars():
    def build():
        d = S.douars[S.douars["analysable"].astype(bool)]
        km = lambda v: _num(v / 1000, 2)
        return fc([{"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(r.lon, 5), round(r.lat, 5)]},
                    "properties": {"k": r.douar_key, "n": r.name, "c": r.commune_latin or r.commune_ar, "cc": r.commune_code_7,
                                   "p": r.province, "pop": _num(r.population, 0), "s": km(r.school_net_m), "h": km(r.health_net_m),
                                   "sd": km(r.school_dir_m), "hd": km(r.health_dir_m), "r": km(r.road_m),
                                   "sf": r.school_fac if isinstance(r.school_fac, str) else None,
                                   "hf": r.health_fac if isinstance(r.health_fac, str) else None,
                                   "st": r.match_status}} for r in d.itertuples()])
    return cached("douars", build)


@app.get("/api/search")
def search(q: str, limit: int = 12):
    q = q.strip().lower()
    if len(q) < 2:
        return []
    d = S.douars
    hay = (d["name"].astype(str) + " " + d["commune_latin"].fillna("").astype(str) + " " + d["commune_ar"].astype(str)
           + " " + d["douar_id"].astype(str)).str.lower()
    hit = d[hay.str.contains(q, regex=False)].sort_values("population", ascending=False).head(limit)
    return [{"k": r.douar_key, "n": r.name, "c": r.commune_latin or r.commune_ar, "p": r.province,
             "located": bool(r.analysable), "lon": _num(r.lon, 5), "lat": _num(r.lat, 5)} for r in hit.itertuples()]


@app.get("/api/douars/{key}")
def douar(key: str):
    d = S.douars[S.douars["douar_key"] == key]
    if d.empty:
        raise HTTPException(404, "Douar introuvable")
    r = d.iloc[0]
    f = S.facilities.set_index("facility_id")

    def near(s):
        fid = r[f"{s}_fac"]
        if not isinstance(fid, str) or fid not in f.index:
            return None
        x = f.loc[fid]
        return {"id": fid, "name": x["name"] if isinstance(x["name"], str) else None, "source": x["source"],
                "status": x["geoloc_status"], "lon": round(x.geometry.x, 5), "lat": round(x.geometry.y, 5)}

    km = lambda v: _num(v / 1000, 2)
    dec = lambda c: _num(r.get(c), 2)
    return {"key": key, "code": r["douar_id"], "name": r["name"], "commune": r["commune_latin"], "commune_ar": r["commune_ar"],
            "fraction_ar": r["fraction_ar"], "province": r["province"], "population": _num(r["population"], 0),
            "households": _num(r["households"], 0), "type": r["douar_type"], "located": bool(r["analysable"]),
            "lon": _num(r["lon"], 5), "lat": _num(r["lat"], 5),
            "location": {"status": r["match_status"], "method": r["location_method"], "source": r.get("source_gps"),
                         "review": r.get("review_status"), "note": r.get("confidence_note")},
            "computed": {s: {"network_km": km(r[f"{s}_net_m"]), "direct_km": km(r[f"{s}_dir_m"]),
                             "detour": _num(r[f"{s}_detour"], 2), "status": r[f"{s}_status"], "nearest": near(s)}
                         for s in ("school", "health")} | {"road_direct_km": km(r["road_m"])},
            "declared": {"paved_road": dec("dist_paved_road_km"), "drivable_road": dec("dist_drivable_road_km"),
                         "primary_school": dec("dist_primary_school_km"), "middle_school": dec("dist_middle_school_km"),
                         "high_school": dec("dist_high_school_km"), "health_centre": dec("dist_health_centre_km"),
                         "suppressed": None if pd.isna(r["profile_suppressed"]) else bool(r["profile_suppressed"])}}


@app.get("/api/facilities")
def facilities():
    def build():
        f = S.facilities
        return fc([{"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(r.geometry.x, 5), round(r.geometry.y, 5)]},
                    "properties": {"id": r.facility_id, "t": r.facility_type, "g": r.group,
                                   "n": r.name if isinstance(r.name, str) else None,
                                   "cat": r.category if isinstance(r.category, str) else None,
                                   "com": r.commune if isinstance(r.commune, str) else None,
                                   "prov": r.province if isinstance(r.province, str) else None,
                                   "src": r.source, "st": r.geoloc_status}} for r in f.itertuples()])
    return cached("facilities", build)


@app.get("/api/roads")
def roads():
    return cached("roads", roads_json)


def roads_json():
    """80 000 tronçons : géométries sérialisées en bloc par shapely (une boucle Python par objet est trop lente)."""
    r = S.roads
    gj = shapely.to_geojson(shapely.set_precision(r.geometry.simplify(0.00005).values, 1e-5))
    cls = r["highway"].str.replace("_link", "", regex=False)
    feats = [f'{{"type":"Feature","geometry":{g},"properties":{{"i":{i},"hw":{json.dumps(c)},"el":{"true" if e else "false"}}}}}'
             for g, i, c, e in zip(gj, r.index, cls, r["eligible"].astype(bool))]
    return ('{"type":"FeatureCollection","features":[' + ",".join(feats) + "]}").encode("utf-8")


@app.get("/api/roads/{i}")
def road(i: int):
    if i not in S.roads.index:
        raise HTTPException(404, "Tronçon introuvable")
    r = S.roads.loc[i]
    txt = lambda v: v if isinstance(v, str) else None
    return {"i": i, "osm": r["road_segment_id"], "highway": r["highway"], "name": txt(r["name"]), "ref": txt(r["ref"]),
            "surface": txt(r["surface"]), "tracktype": txt(r["tracktype"]), "access": txt(r["access"]),
            "length_m": _num(S.roads_work.loc[i].geometry.length, 0), "eligible": bool(r["eligible"])}


@app.get("/api/route/{key}")
def route(key: str, service: str = "school"):
    """Chemin réseau calculé (situation de référence) d'un douar vers l'établissement le plus proche."""
    eng = _engine()
    if eng is None:
        raise HTTPException(503, f"Moteur réseau {ENGINE['status']}")
    d = ENGINE["douars"]
    idx = np.where(d["douar_key"].to_numpy() == key)[0]
    if not len(idx) or service not in eng.baseline:
        raise HTTPException(404, "Douar non localisé ou service inconnu")
    base = eng.baseline[service]
    i = int(idx[0])
    if base["status"][i] != "ok":
        return {"path": None, "status": base["status"][i]}
    pts = eng.path(base, i)
    return {"path": to_wgs84(pts) if len(pts) > 1 else None, "status": "ok",
            "network_km": _num(base["dist_m"][i] / 1000, 2), "facility": base["facility"][i]}


@app.get("/api/quality")
def quality():
    d = S.douars
    loc = d["analysable"].astype(bool)
    flags = ["qa_outside_rough_bbox", "qa_shared_point", "qa_far_from_fraction"]
    an = d[d[flags].fillna(False).astype(bool).any(axis=1) | (d["qa_point_in_declared_commune"].astype("boolean") == False)]  # noqa: E712
    f = S.facilities
    return {
        "counts": {"recenses": int(len(d)), "geolocalises": int(loc.sum()),
                   "officielles": int((d["match_status"] == "hcp_official").sum()),
                   "valides": int((d["match_status"] == "confirmed").sum()), "manquants": int((~loc).sum()),
                   "pop_coverage_pct": _num(100 * d.loc[loc, "population"].sum() / d["population"].sum(), 1)},
        "by_status": d["match_status"].fillna("unmatched").value_counts().to_dict(),
        "by_source": d["source_gps"].fillna("aucune").value_counts().to_dict(),
        "anomalies": [{"k": r.douar_key, "code": r.douar_id, "n": r.name, "c": r.commune_latin, "p": r.province,
                       "src": r.source_gps if isinstance(r.source_gps, str) else "aucune", "status": r.match_status,
                       "flags": [x.replace("qa_", "") for x in flags if bool(getattr(r, x)) is True]
                       + (["hors_commune_declaree"] if r.qa_point_in_declared_commune == False else []),  # noqa: E712 (NaN -> False)
                       "lon": _num(r.lon, 5), "lat": _num(r.lat, 5)} for r in an.itertuples()],
        "facilities": f.groupby(["facility_type", "source", "geoloc_status"]).size().rename("n").reset_index().to_dict("records"),
        "pipeline_checks": S.quality.fillna("").to_dict("records"),
        "sources": [
            {"name": "HCP — RGPH 2024, population et ménages par douar (région TTA)", "date": "2024-09-01", "licence": "à confirmer (HCP)"},
            {"name": "HCP — coordonnées officielles des douars de Tanger-Assilah", "date": "—", "licence": "usage local"} if S.pilot else {"name": "Points candidats des douars — GeoNames / OpenStreetMap (dépôt morocco-communes)", "date": "2026-10-29", "licence": "CC BY 4.0 / ODbL"},
            {"name": "Limites communales — OSM via morocco-communes", "date": "2026-10-29", "licence": "ODbL"},
            {"name": f"OpenStreetMap — routes et établissements ({(S.osm_meta or {}).get('pbf', 'Geofabrik')})",
             "date": ((S.osm_meta or {}).get("extracted_at_utc") or "")[:10], "licence": "ODbL, © contributeurs OSM"},
            *([] if S.pilot else [{"name": "Listes officielles écoles et santé (Mission 2, data.gov.ma) — Chefchaouen", "date": "2025–2026", "licence": "ODbL"}]),
            {"name": "Modèle numérique d'élévation", "date": "—", "licence": "non intégré"},
        ],
    }


# ---------------------------------------------------------------- surface d'accessibilité
SURFACE_CELL_M = 400                         # côté de cellule en mètres pseudo-Mercator (~330 m au sol à 35° N)
SURFACE_STOPS_KM = [2, 5, 10, 20]            # mêmes classes d'affichage que les douars
SURFACE_RAMP = [(251, 239, 213), (242, 200, 139), (224, 137, 79), (185, 71, 58), (110, 34, 52)]   # même rampe que l'interface


def _png_rgba(rgba):
    """Encode un tableau (h, w, 4) uint8 en PNG (zlib + struct, sans dépendance d'image)."""
    h, w, _ = rgba.shape
    raw = b"".join(b"\x00" + rgba[r].tobytes() for r in range(h))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) \
        + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")


def _surface(service):
    key = f"surface_{service}"
    if key not in CACHE:
        eng = _engine()
        region = gpd.GeoSeries([S.communes.geometry.union_all()], crs="EPSG:4326").to_crs("EPSG:3857").iloc[0]
        x0, y0, x1, y1 = region.bounds
        xs = np.arange(x0 + SURFACE_CELL_M / 2, x1, SURFACE_CELL_M)
        ys = np.arange(y1 - SURFACE_CELL_M / 2, y0, -SURFACE_CELL_M)          # du nord au sud (lignes de l'image)
        gx, gy = np.meshgrid(xs, ys)
        inside = shapely.contains_xy(region, gx.ravel(), gy.ravel())
        wx, wy = Transformer.from_crs("EPSG:3857", S.cfg["crs_work"], always_xy=True).transform(gx.ravel()[inside], gy.ravel()[inside])
        val = np.full(gx.size, np.nan)
        val[inside] = eng.surface(service, wx, wy) / 1000
        cls = np.digitize(val, SURFACE_STOPS_KM)                               # 0..4
        rgba = np.zeros((gx.size, 4), np.uint8)
        ok = ~np.isnan(val)
        rgba[ok, :3] = np.array(SURFACE_RAMP, np.uint8)[cls[ok]]
        rgba[ok, 3] = 255
        to84 = Transformer.from_crs("EPSG:3857", "EPSG:4326", always_xy=True).transform
        xe0, xe1 = xs[0] - SURFACE_CELL_M / 2, xs[-1] + SURFACE_CELL_M / 2
        ye1, ye0 = ys[0] + SURFACE_CELL_M / 2, ys[-1] - SURFACE_CELL_M / 2
        corners = [to84(xe0, ye1), to84(xe1, ye1), to84(xe1, ye0), to84(xe0, ye0)]
        CACHE[key] = {"png": _png_rgba(rgba.reshape(gx.shape[0], gx.shape[1], 4)),
                      "meta": {"service": service, "coordinates": [[round(a, 6), round(b, 6)] for a, b in corners],
                               "cell_m": SURFACE_CELL_M, "stops_km": SURFACE_STOPS_KM,
                               "cells_in_region": int(inside.sum()), "cells_computed": int(ok.sum()),
                               "tolerance_m": S.cfg["snap_tolerance_m"]}}
    return CACHE[key]


@app.get("/api/surface/{service}/meta")
def surface_meta(service: str):
    if service not in ("school", "health"):
        raise HTTPException(404, "Service inconnu")
    if _engine() is None:
        raise HTTPException(503, f"Moteur réseau {ENGINE['status']}")
    return _surface(service)["meta"]


@app.get("/api/surface/{service}.png")
def surface_png(service: str):
    if service not in ("school", "health") or _engine() is None:
        raise HTTPException(404 if service not in ("school", "health") else 503, "Surface indisponible")
    return Response(_surface(service)["png"], media_type="image/png", headers={"Cache-Control": "no-cache"})


# ---------------------------------------------------------------- résilience
class RoadProposal(BaseModel):
    endpoints: tuple[tuple[float, float], tuple[float, float]]
    service: Literal["school", "health"]
    threshold_km: float = Field(default=5, gt=0, le=100)


@app.post("/api/simulation/road")
def simulate_road(body: RoadProposal):
    eng = _engine()
    if eng is None:
        raise HTTPException(503, "Le moteur réseau est en préparation ou indisponible.")
    points = np.asarray(body.endpoints)
    if not np.isfinite(points).all() or (np.abs(points) > [180, 90]).any():
        raise HTTPException(422, "Coordonnées géographiques invalides.")
    projection = Transformer.from_crs("EPSG:4326", S.cfg["crs_work"], always_xy=True)
    x, y = projection.transform(*points.T)
    try:
        result = eng.propose_link(np.column_stack([x, y]), body.service, body.threshold_km * 1000)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    result["endpoints"] = to_wgs84(result.pop("endpoints_xy"))
    return result


class Closure(BaseModel):
    segments: list[int]
    service: str = "health"


@app.post("/api/resilience")
def resilience(body: Closure):
    eng = _engine()
    if eng is None:
        raise HTTPException(503, f"Moteur de résilience {ENGINE['status']}" + (f" : {ENGINE['error']}" if ENGINE["error"] else ""))
    pos = {sid: k for k, sid in enumerate(eng.segment_ids)}
    closed = [pos[i] for i in body.segments if i in pos]
    if not closed:
        raise HTTPException(400, "Tronçon hors du réseau routier éligible : sa fermeture ne change aucune distance.")
    rep = eng.close(closed)
    ENGINE["last"] = rep          # dernier scénario : itinéraire alternatif d'un douar à la demande
    d = ENGINE["douars"]
    out = {"segments": body.segments, "services": {}}
    for s, r in rep.items():
        aff = r["lost"] | r["longer"]
        out["services"][s] = {"douars_lost": int(r["lost"].sum()), "douars_longer": int(r["longer"].sum()),
                              "population_affected": int(eng.population[aff].sum()),
                              "population_lost": int(eng.population[r["lost"]].sum()),
                              "mean_extra_km": _num(r["extra_m"][r["longer"]].mean() / 1000, 2) if r["longer"].any() else 0,
                              "max_extra_km": _num(r["extra_m"].max() / 1000, 2) if r["longer"].any() else 0}
    s = body.service if body.service in rep else "health"
    r = rep[s]
    aff_idx = np.where(r["lost"] | r["longer"])[0]
    order = aff_idx[np.argsort(-eng.population[aff_idx])]
    out["affected"] = [{"k": d.loc[i, "douar_key"], "n": d.loc[i, "name"], "c": d.loc[i, "commune_latin"],
                        "pop": int(eng.population[i]), "lon": _num(d.loc[i, "lon"], 5), "lat": _num(d.loc[i, "lat"], 5),
                        "before_km": _num(r["base"]["dist_m"][i] / 1000, 2), "after_km": _num(r["new"]["dist_m"][i] / 1000, 2),
                        "lost": bool(r["lost"][i])} for i in order[:300]]
    longer = [i for i in order if r["longer"][i]]
    if longer:
        i = longer[0]
        before, after = eng.path(r["base"], i), eng.path(r["new"], i)
        out["route"] = {"douar": d.loc[i, "name"], "before": to_wgs84(before) if len(before) > 1 else None,
                        "after": to_wgs84(after) if len(after) > 1 else None}
    return out


@app.get("/api/resilience/route/{key}")
def resilience_route(key: str, service: str = "health"):
    """Itinéraires avant / après la dernière fermeture simulée, pour un douar donné."""
    eng, rep = ENGINE["engine"], ENGINE.get("last")
    if eng is None or rep is None or service not in rep:
        raise HTTPException(409, "Aucune simulation en cours : lancez d'abord une fermeture.")
    idx = np.where(ENGINE["douars"]["douar_key"].to_numpy() == key)[0]
    if not len(idx):
        raise HTTPException(404, "Douar non localisé")
    i, r = int(idx[0]), rep[service]
    before, after = eng.path(r["base"], i), eng.path(r["new"], i)
    return {"before": to_wgs84(before) if r["base"]["status"][i] == "ok" and len(before) > 1 else None,
            "after": to_wgs84(after) if r["new"]["status"][i] == "ok" and len(after) > 1 else None,
            "before_km": _num(r["base"]["dist_m"][i] / 1000, 2), "after_km": _num(r["new"]["dist_m"][i] / 1000, 2)}


def to_wgs84(xy):
    """Chemin en coordonnées métriques -> liste [lon, lat]."""
    line = gpd.GeoSeries([shapely.linestrings(xy)], crs=S.cfg["crs_work"]).to_crs("EPSG:4326").iloc[0]
    return [[round(x, 5), round(y, 5)] for x, y in line.coords]


# Interface web (fichiers statiques) : monté en dernier pour ne pas masquer /api
app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
