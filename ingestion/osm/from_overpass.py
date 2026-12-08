"""Routes et établissements OSM depuis une collecte Overpass (alternative à extract_osm.py).

Même sortie que extract_osm.py : data/raw/osm/roads.gpkg, facilities.gpkg et osm_extract_metadata.json.
La collecte est un fichier JSON compressé (gzip) produit par interrogation de l'API Overpass, tuile par tuile :

    {"format": "rifaccess-overpass-v1", "endpoint": ..., "highway_filter": ..., "osm_base": [...],
     "roads": [[way_id, {tags}, [[lon, lat], ...]], ...],
     "facilities": [{"type": "node|way|relation", "id": ..., "tags": {...}, "lat": ..., "lon": ...}, ...]}

Les règles de sélection (routes dans l'emprise + marge, écoles, santé) sont celles de extract_osm.py.

    python ingestion/osm/from_overpass.py data/raw/osm/overpass_tta.json.gz
"""
import argparse
import gzip
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
from shapely.geometry import LineString, Point

from extract_osm import CRS_WORK, FAC_TAGS, HEALTH_AMENITY, HEALTH_HEALTHCARE, ROAD_TAGS, SCHOOL_AMENITY, classify


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("collecte", help="fichier .json.gz de la collecte Overpass")
    ap.add_argument("--area", default="data/processed/communes.gpkg")
    ap.add_argument("--buffer-m", type=float, default=5000)
    ap.add_argument("--out", default="data/raw/osm")
    a = ap.parse_args()
    src, out = Path(a.collecte), Path(a.out)
    raw = src.read_bytes()
    col = json.loads(gzip.decompress(raw))
    if col.get("format") != "rifaccess-overpass-v1":
        raise ValueError(f"Format de collecte inattendu : {col.get('format')!r}")

    area = gpd.read_file(a.area).to_crs(CRS_WORK).geometry.union_all().buffer(a.buffer_m)

    # --- routes : une ligne par way OSM, tags d'origine conservés
    ways = {}
    for way_id, tags, coords in col["roads"]:
        if len(coords) >= 2 and tags.get("highway"):
            ways[int(way_id)] = (tags, coords)
    roads = gpd.GeoDataFrame({
        "road_segment_id": [f"way/{i}" for i in ways],
        "osm_id": [str(i) for i in ways],
        "highway": [t["highway"] for t, _ in ways.values()],
        "name": [t.get("name") for t, _ in ways.values()],
        **{k: [t.get(k) for t, _ in ways.values()] for k in ROAD_TAGS},
    }, geometry=[LineString(c) for _, c in ways.values()], crs="EPSG:4326").to_crs(CRS_WORK)
    roads = roads[roads.intersects(area)].copy()

    # --- établissements : nœuds et centres des polygones, mêmes règles que extract_osm.py
    seen, rows = set(), []
    for f in col["facilities"]:
        key = f"{f['type']}/{f['id']}"
        kind = classify(f.get("tags") or {})
        if key in seen or kind is None or f.get("lat") is None:
            continue
        seen.add(key)
        rows.append((key, kind, f["tags"], Point(f["lon"], f["lat"]), f["type"]))
    fac = gpd.GeoDataFrame({
        "facility_id": [r[0] for r in rows],
        "facility_type": [r[1] for r in rows],
        "name": [r[2].get("name") for r in rows],
        **{k.replace(":", "_"): [r[2].get(k) for r in rows] for k in FAC_TAGS},
        "geom_source": ["node" if r[4] == "node" else "polygon_center" for r in rows],
        "source": "osm", "geoloc_status": "osm_unverified",
        "validation_status": "unverified",   # présence OSM ≠ établissement ouvert/fonctionnel
    }, geometry=[r[3] for r in rows], crs="EPSG:4326").to_crs(CRS_WORK)
    fac = fac[fac.within(area)].copy()

    out.mkdir(parents=True, exist_ok=True)
    roads.to_crs("EPSG:4326").to_file(out / "roads.gpkg", driver="GPKG")
    fac.to_crs("EPSG:4326").to_file(out / "facilities.gpkg", driver="GPKG")
    bases = sorted({b for b in col.get("osm_base", []) if b})
    meta = {
        "source": f"OpenStreetMap via l'API Overpass ({col.get('endpoint', 'instance publique')})",
        "pbf": src.name, "collecte_sha256": hashlib.sha256(raw).hexdigest(),
        "attribution": "© OpenStreetMap contributors, ODbL 1.0",
        "osm_base_min": bases[0] if bases else None, "osm_base_max": bases[-1] if bases else None,
        "extracted_at_utc": (bases[-1] if bases else datetime.now(timezone.utc).isoformat(timespec="seconds")),
        "collected_at_utc": col.get("collected_at"),
        "highway_filter": col.get("highway_filter"),
        "area": a.area, "buffer_m": a.buffer_m,
        "school_rule": f"amenity in {sorted(SCHOOL_AMENITY)}",
        "health_rule": f"amenity in {sorted(HEALTH_AMENITY)} or healthcare in {sorted(HEALTH_HEALTHCARE)}",
        "n_roads": len(roads), "roads_by_highway": roads["highway"].value_counts().to_dict(),
        "n_facilities": fac["facility_type"].value_counts().to_dict(),
        "facilities_by_source": fac["geom_source"].value_counts().to_dict(),
    }
    (out / "osm_extract_metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(meta, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
