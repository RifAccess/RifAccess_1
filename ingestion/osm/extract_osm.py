"""Extraction OSM (routes, écoles, santé) sur l'emprise d'étude, depuis un extrait PBF Geofabrik.

Lecture par le pilote OSM de GDAL (fourni avec pyogrio). Le PBF n'est pas modifié.
Les routes ne sont pas découpées : on garde toute ligne qui touche l'emprise + marge.
Les tags OSM d'origine sont conservés ; aucun attribut absent n'est inventé.

Usage :
    python ingestion/osm/extract_osm.py data/raw/osm/morocco-261122.osm.pbf
"""
import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pyogrio

CRS_WORK = "EPSG:32630"
ROAD_TAGS = ["surface", "tracktype", "access", "smoothness", "bridge", "tunnel", "maxspeed", "ref"]
FAC_TAGS = ["amenity", "healthcare", "isced:level", "operator", "operator:type", "name:ar", "name:fr"]
# Choix de l'équipe, à documenter : quelles valeurs OSM comptent comme école / santé
SCHOOL_AMENITY = {"school", "college"}
HEALTH_AMENITY = {"hospital", "clinic", "doctors"}
HEALTH_HEALTHCARE = {"hospital", "clinic", "centre", "doctor"}

_HSTORE = re.compile(r'"((?:[^"\\]|\\.)*)"=>"((?:[^"\\]|\\.)*)"')


def parse_other_tags(s):
    return dict(_HSTORE.findall(s)) if isinstance(s, str) else {}


def tags_frame(df):
    """Fusionne les colonnes de base et other_tags en un dict de tags par ligne."""
    base = [c for c in df.columns if c not in ("geometry", "other_tags")]
    out = []
    for row, other in zip(df[base].to_dict("records"), df.get("other_tags", pd.Series(index=df.index))):
        t = {k: v for k, v in row.items() if pd.notna(v)}
        t.update(parse_other_tags(other))
        out.append(t)
    return out


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def classify(t):
    if t.get("amenity") in SCHOOL_AMENITY:
        return "school"
    if t.get("amenity") in HEALTH_AMENITY or t.get("healthcare") in HEALTH_HEALTHCARE:
        return "health"
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pbf")
    ap.add_argument("--area", default="data/processed/communes.gpkg")
    ap.add_argument("--buffer-m", type=float, default=5000)
    ap.add_argument("--out", default="data/raw/osm")
    a = ap.parse_args()
    pbf, out = Path(a.pbf), Path(a.out)

    area = gpd.read_file(a.area).to_crs(CRS_WORK).geometry.union_all().buffer(a.buffer_m)
    area_geo = gpd.GeoSeries([area], crs=CRS_WORK).to_crs("EPSG:4326")
    bbox = tuple(area_geo.total_bounds)

    # --- routes
    lines = pyogrio.read_dataframe(pbf, layer="lines", bbox=bbox, where="highway IS NOT NULL")
    lines = lines.to_crs(CRS_WORK)
    lines = lines[lines.intersects(area)].copy()
    tags = tags_frame(lines)
    roads = gpd.GeoDataFrame({
        "road_segment_id": "way/" + lines["osm_id"].astype(str),
        "osm_id": lines["osm_id"].astype(str),
        "highway": lines["highway"],
        "name": lines["name"],
        **{k: [t.get(k) for t in tags] for k in ROAD_TAGS},
    }, geometry=lines.geometry.values, crs=CRS_WORK)

    # --- établissements : nœuds et polygones (point représentatif)
    parts = []
    pts = pyogrio.read_dataframe(pbf, layer="points", bbox=bbox,
                                 where="other_tags LIKE '%\"amenity\"=>%' OR other_tags LIKE '%\"healthcare\"=>%'")
    if len(pts):
        pts["osm_ref"] = "node/" + pts["osm_id"].astype(str)
        parts.append(pts.to_crs(CRS_WORK))
    polys = pyogrio.read_dataframe(pbf, layer="multipolygons", bbox=bbox,
                                   where="amenity IS NOT NULL OR other_tags LIKE '%\"healthcare\"=>%'")
    if len(polys):
        polys["osm_ref"] = [f"way/{w}" if pd.notna(w) else f"relation/{r}"
                            for w, r in zip(polys["osm_way_id"], polys["osm_id"])]
        polys = polys.to_crs(CRS_WORK)
        polys["geometry"] = polys.geometry.representative_point()
        parts.append(polys)
    fac = pd.concat(parts, ignore_index=True)
    fac = gpd.GeoDataFrame(fac, geometry="geometry", crs=CRS_WORK)
    fac = fac[fac.within(area)].copy()
    ftags = tags_frame(fac.drop(columns=["osm_ref"]))
    fac["facility_type"] = [classify(t) for t in ftags]
    keep = fac["facility_type"].notna().to_numpy()
    fac, ftags = fac[keep], [t for t, k in zip(ftags, keep) if k]
    facilities = gpd.GeoDataFrame({
        "facility_id": fac["osm_ref"].values,
        "facility_type": fac["facility_type"].values,
        "name": fac["name"].values,
        **{k.replace(":", "_"): [t.get(k) for t in ftags] for k in FAC_TAGS},
        "geom_source": ["node" if r.startswith("node/") else "polygon_representative_point" for r in fac["osm_ref"]],
        "validation_status": "unverified",   # présence OSM ≠ établissement ouvert/fonctionnel
    }, geometry=fac.geometry.values, crs=CRS_WORK)

    out.mkdir(parents=True, exist_ok=True)
    roads.to_crs("EPSG:4326").to_file(out / "roads.gpkg", driver="GPKG")
    facilities.to_crs("EPSG:4326").to_file(out / "facilities.gpkg", driver="GPKG")
    meta = {
        "source": "OpenStreetMap via Geofabrik", "pbf": pbf.name, "pbf_md5": md5(pbf),
        "attribution": "© OpenStreetMap contributors, ODbL 1.0",
        "extracted_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "area": a.area, "buffer_m": a.buffer_m,
        "school_rule": f"amenity in {sorted(SCHOOL_AMENITY)}",
        "health_rule": f"amenity in {sorted(HEALTH_AMENITY)} or healthcare in {sorted(HEALTH_HEALTHCARE)}",
        "n_roads": len(roads), "roads_by_highway": roads["highway"].value_counts().to_dict(),
        "n_facilities": facilities["facility_type"].value_counts().to_dict(),
        "facilities_by_source": facilities["geom_source"].value_counts().to_dict(),
    }
    (out / "osm_extract_metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(meta, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
