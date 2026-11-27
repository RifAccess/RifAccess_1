"""API RifAccess (FastAPI) + interface web statique.

    uvicorn app.api.main:app --host 127.0.0.1 --port 8000

Données : sorties du pipeline (mode real). Le moteur de résilience se construit en arrière-plan
au démarrage (~20 s) ; /api/meta indique quand il est prêt.
"""
import gzip
import json
import threading
from contextlib import asynccontextmanager
from pathlib import Path

import geopandas as gpd
import numpy as np
import shapely
from fastapi import FastAPI, HTTPException
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from rifaccess.resilience import ResilienceEngine

from .store import Store, _num

WEB = Path(__file__).resolve().parents[1] / "web"
S: Store = None
ENGINE = {"status": "en préparation", "engine": None, "error": None}
CACHE = {}


def _build_engine():
    try:
        d = S.douars_work[S.douars_work["analysable"].astype(bool)].reset_index(drop=True)
        roads = S.roads_work[S.roads_work["eligible"].astype(bool)]
        ENGINE["engine"] = ResilienceEngine(roads, d, S.facilities_work, S.cfg["snap_tolerance_m"])
        ENGINE["douars"] = d
        ENGINE["status"] = "prêt"
    except Exception as e:  # l'API reste utilisable sans le module de résilience
        ENGINE["status"], ENGINE["error"] = "erreur", str(e)


@asynccontextmanager
async def lifespan(_):
    global S
    S = Store()
    threading.Thread(target=_build_engine, daemon=True).start()
    threading.Thread(target=_warm, daemon=True).start()
    yield


def _warm():
    """Prépare en arrière-plan les réponses lourdes pour que le premier affichage soit rapide."""
    for fn in (douars, facilities, communes, provinces, roads):
        try:
            fn()
        except Exception:  # une erreur réapparaîtra (et sera journalisée) à la vraie requête
            pass


app = FastAPI(title="RifAccess API", lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=1000)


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
            "engine": ENGINE["status"], "engine_error": ENGINE["error"],
            "osm": S.osm_meta, "official_services": S.merge_meta}


@app.get("/api/summary")
def summary(province: str | None = None, commune: str | None = None):
    return S.summary(province, commune)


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
                             health_far_pct=_num(100 * x.health_pop_far / x.pop_located, 1) if x.pop_located else None)
            feats.append({"type": "Feature", "geometry": geom(r.geometry.simplify(0.0003), 4), "properties": props})
        return fc(feats)
    return cached("communes", build)


@app.get("/api/provinces")
def provinces():
    def build():
        g = S.communes.dissolve("province", as_index=False)
        return fc([{"type": "Feature", "geometry": geom(r.geometry.simplify(0.0005), 4),
                    "properties": {"province": r.province}} for r in g.itertuples()])
    return cached("provinces", build)


@app.get("/api/douars")
def douars():
    def build():
        d = S.douars[S.douars["analysable"].astype(bool)]
        km = lambda v: _num(v / 1000, 2)
        return fc([{"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(r.lon, 5), round(r.lat, 5)]},
                    "properties": {"k": r.douar_key, "n": r.name, "c": r.commune_latin or r.commune_ar, "cc": r.commune_code_7,
                                   "p": r.province, "pop": int(r.population), "s": km(r.school_net_m), "h": km(r.health_net_m),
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
            "fraction_ar": r["fraction_ar"], "province": r["province"], "population": int(r["population"]),
            "households": int(r["households"]), "type": r["douar_type"], "located": bool(r["analysable"]),
            "lon": _num(r["lon"], 5), "lat": _num(r["lat"], 5),
            "location": {"status": r["match_status"], "method": r["location_method"], "source": r.get("source_gps"),
                         "review": r.get("review_status"), "note": r.get("confidence_note")},
            "computed": {s: {"network_km": km(r[f"{s}_net_m"]), "direct_km": km(r[f"{s}_dir_m"]),
                             "detour": _num(r[f"{s}_detour"], 2), "status": r[f"{s}_status"], "nearest": near(s)}
                         for s in ("school", "health")} | {"road_direct_km": km(r["road_m"])},
            "declared": {"paved_road": dec("dist_paved_road_km"), "drivable_road": dec("dist_drivable_road_km"),
                         "primary_school": dec("dist_primary_school_km"), "middle_school": dec("dist_middle_school_km"),
                         "high_school": dec("dist_high_school_km"), "health_centre": dec("dist_health_centre_km"),
                         "suppressed": bool(r["profile_suppressed"])}}


@app.get("/api/facilities")
def facilities():
    def build():
        f = S.facilities
        return fc([{"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(r.geometry.x, 5), round(r.geometry.y, 5)]},
                    "properties": {"id": r.facility_id, "t": r.facility_type, "g": r.group,
                                   "n": r.name if isinstance(r.name, str) else None,
                                   "cat": r.category if isinstance(r.category, str) else None,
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
    eng = ENGINE["engine"]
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
            {"name": "Points candidats des douars — GeoNames / OpenStreetMap (dépôt morocco-communes)", "date": "2026-10-29", "licence": "CC BY 4.0 / ODbL"},
            {"name": "Limites communales — OSM via morocco-communes", "date": "2026-10-29", "licence": "ODbL"},
            {"name": f"OpenStreetMap — routes et établissements ({(S.osm_meta or {}).get('pbf', 'Geofabrik')})",
             "date": ((S.osm_meta or {}).get("extracted_at_utc") or "")[:10], "licence": "ODbL, © contributeurs OSM"},
            {"name": "Listes officielles écoles et santé (Mission 2, data.gov.ma) — Chefchaouen", "date": "2025–2026", "licence": "ODbL"},
            {"name": "Modèle numérique d'élévation", "date": "—", "licence": "non intégré"},
        ],
    }


# ---------------------------------------------------------------- résilience
class Closure(BaseModel):
    segments: list[int]
    service: str = "health"


@app.post("/api/resilience")
def resilience(body: Closure):
    eng = ENGINE["engine"]
    if eng is None:
        raise HTTPException(503, f"Moteur de résilience {ENGINE['status']}" + (f" : {ENGINE['error']}" if ENGINE["error"] else ""))
    pos = {sid: k for k, sid in enumerate(eng.segment_ids)}
    closed = [pos[i] for i in body.segments if i in pos]
    if not closed:
        raise HTTPException(400, "Tronçon hors du réseau routier éligible : sa fermeture ne change aucune distance.")
    rep = eng.close(closed)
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


def to_wgs84(xy):
    """Chemin en coordonnées métriques -> liste [lon, lat]."""
    line = gpd.GeoSeries([shapely.linestrings(xy)], crs=S.cfg["crs_work"]).to_crs("EPSG:4326").iloc[0]
    return [[round(x, 5), round(y, 5)] for x, y in line.coords]


# Interface web (fichiers statiques) : monté en dernier pour ne pas masquer /api
app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
