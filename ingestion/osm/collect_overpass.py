"""Collecte des routes et des établissements OSM par l'API Overpass, tuile par tuile.

Écrit le fichier lu par from_overpass.py (format rifaccess-overpass-v1, JSON compressé gzip). C'est la méthode
de la collecte du 8 décembre 2026, faite sur l'instance maps.mail.ru : tuiles de 0,1 degré pour les routes,
une requête pour les établissements ; une tuile qui échoue après trois essais (429, 502, 503, 504, délai)
est découpée en quatre. Seule la bibliothèque standard est utilisée pour le réseau.

    python ingestion/osm/collect_overpass.py --out data/raw/osm/overpass_tta_AAAAMMJJ.json.gz
    python ingestion/osm/collect_overpass.py --endpoint https://maps.mail.ru/osm/tools/overpass/api/interpreter --out ...
"""
import argparse
import gzip
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from extract_osm import HEALTH_AMENITY, HEALTH_HEALTHCARE, SCHOOL_AMENITY

ENDPOINT = "https://overpass-api.de/api/interpreter"
BBOX = (-6.30, 34.45, -3.75, 35.95)   # ouest, sud, est, nord : study_bbox de config.yaml, marge de 5 km comprise
HIGHWAY = "^(motorway|trunk|primary|secondary|tertiary|unclassified|residential|living_street|service|track|road)(_link)?$"
ROADS_Q = '[out:json][timeout:180];way["highway"~"' + HIGHWAY + '"]({bbox});out tags geom;'
FAC_Q = ('[out:json][timeout:180];(nwr["amenity"~"^(' + "|".join(sorted(SCHOOL_AMENITY | HEALTH_AMENITY)) + ')$"]({bbox});'
         'nwr["healthcare"~"^(' + "|".join(sorted(HEALTH_HEALTHCARE)) + ')$"]({bbox}););out tags center;')
RETRY = (429, 502, 503, 504)


def fetch(endpoint, query, tries=3):
    """Réponse JSON d'Overpass, ou None si l'instance reste saturée (la tuile sera alors découpée)."""
    data = urllib.parse.urlencode({"data": query}).encode()
    for i in range(tries):
        try:
            req = urllib.request.Request(endpoint, data=data, headers={"User-Agent": "RifAccess (datathon HCP 2026)"})
            with urllib.request.urlopen(req, timeout=240) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code not in RETRY:
                raise
        except (TimeoutError, urllib.error.URLError):
            pass
        time.sleep(10 * (i + 1))
    return None


def tiles(w, s, e, n, step):
    nx, ny = round((e - w) / step + 0.4999), round((n - s) / step + 0.4999)
    for i in range(nx):
        for j in range(ny):
            yield (round(w + i * step, 5), round(s + j * step, 5), round(min(w + (i + 1) * step, e), 5), round(min(s + (j + 1) * step, n), 5))


def collect(get, bbox, step, min_step=0.0125):
    """Éléments de toutes les tuiles. get((ouest, sud, est, nord)) renvoie la réponse Overpass ou None."""
    todo, elements, bases = list(tiles(*bbox, step)), [], []
    while todo:
        w, s, e, n = todo.pop()
        res = get((w, s, e, n))
        if res is None:
            if e - w <= min_step:
                raise RuntimeError(f"Tuile {w},{s},{e},{n} : échec malgré le découpage")
            mx, my = (w + e) / 2, (s + n) / 2
            todo += [(w, s, mx, my), (mx, s, e, my), (w, my, mx, n), (mx, my, e, n)]
            continue
        elements += res.get("elements", [])
        bases.append(res.get("osm3s", {}).get("timestamp_osm_base"))
    return elements, bases


def build(road_els, fac_els, bases, **info):
    """Collecte au format rifaccess-overpass-v1 ; une voie ou un établissement vus dans deux tuiles comptent une fois."""
    roads = {el["id"]: [el["id"], el.get("tags", {}), [[p["lon"], p["lat"]] for p in el.get("geometry") or [] if p]]
             for el in road_els if el.get("type") == "way"}
    facs = {}
    for el in fac_els:
        pos = el if "lat" in el else el.get("center") or {}
        facs[(el["type"], el["id"])] = {"type": el["type"], "id": el["id"], "tags": el.get("tags", {}),
                                        "lat": pos.get("lat"), "lon": pos.get("lon")}
    return {"format": "rifaccess-overpass-v1", **info, "highway_filter": HIGHWAY,
            "osm_base": sorted({b for b in bases if b}), "roads": list(roads.values()), "facilities": list(facs.values())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="fichier .json.gz à écrire")
    ap.add_argument("--endpoint", default=ENDPOINT)
    ap.add_argument("--bbox", type=float, nargs=4, default=BBOX, metavar=("OUEST", "SUD", "EST", "NORD"))
    ap.add_argument("--tile-deg", type=float, default=0.1)
    ap.add_argument("--pause-s", type=float, default=1.0, help="pause entre deux requêtes, par courtoisie envers l'instance")
    a = ap.parse_args()

    def getter(template):
        def get(b):
            time.sleep(a.pause_s)
            return fetch(a.endpoint, template.format(bbox=f"{b[1]},{b[0]},{b[3]},{b[2]}"))   # Overpass : sud,ouest,nord,est
        return get

    road_els, road_bases = collect(getter(ROADS_Q), a.bbox, a.tile_deg)
    fac_els, fac_bases = collect(getter(FAC_Q), a.bbox, a.bbox[2] - a.bbox[0])
    col = build(road_els, fac_els, road_bases + fac_bases, endpoint=a.endpoint, bbox=list(a.bbox), tile_deg=a.tile_deg,
                collected_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(gzip.compress(json.dumps(col, ensure_ascii=False, separators=(",", ":")).encode("utf-8")))
    print(f"{len(col['roads'])} voies, {len(col['facilities'])} établissements, "
          f"base OSM du {col['osm_base'][0]} au {col['osm_base'][-1]} -> {out}")


if __name__ == "__main__":
    main()
