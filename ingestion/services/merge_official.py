"""Établissements : listes officielles (Mission 2) dans leur province, OSM ailleurs.

Les listes officielles viennent du dépôt d'équipe RifAccess/RifAccess (data/processed/schools_official.csv,
health_official.csv ; sources data.gov.ma, ODbL). Dans la province qu'elles couvrent, les établissements OSM
sont retirés pour éviter les doublons ; ailleurs, OSM est gardé tel quel.
Un établissement officiel sans coordonnées (« non_trouve ») n'est pas placé : il est compté, pas inventé.

    python ingestion/services/merge_official.py
"""
import argparse
import json
from pathlib import Path

import geopandas as gpd
import pandas as pd

OFFICIAL_PROVINCE = "شفشاون"   # province couverte par les listes officielles actuelles (Chefchaouen)


def read_official(path, kind):
    """kind = 'school' ou 'health' -> GeoDataFrame au format du pipeline (EPSG:4326)."""
    d = pd.read_csv(path, dtype=str, encoding="utf-8-sig")
    if kind == "school":
        d = d.rename(columns={"school_id": "facility_id", "nom_fr": "name", "cycle": "category"})
    else:
        d = d.rename(columns={"nom": "name", "categorie_libelle": "category"})
    located = d["lat"].notna() & d["lon"].notna()
    g = gpd.GeoDataFrame(d[located], geometry=gpd.points_from_xy(d.loc[located, "lon"].astype(float),
                                                                 d.loc[located, "lat"].astype(float)), crs="EPSG:4326")
    g["facility_type"] = kind
    g["source"] = "official"
    g["validation_status"] = g["geoloc_status"]          # confirme / probable / approximatif
    keep = ["facility_id", "facility_type", "name", "category", "source", "geoloc_status", "validation_status", "geometry"]
    return g[keep], int((~located).sum())


def merge(osm, schools, health, province_area):
    """osm : GeoDataFrame OSM ; province_area : polygone (EPSG:4326) où l'officiel remplace OSM."""
    osm = osm.to_crs("EPSG:4326").copy()
    inside = osm.within(province_area)
    osm = osm[~inside].assign(source="osm", geoloc_status="osm_unverified")
    cols = ["facility_id", "facility_type", "name", "source", "geoloc_status", "validation_status", "geometry"]
    off = pd.concat([schools, health], ignore_index=True)
    out = pd.concat([off, osm[cols]], ignore_index=True)
    return gpd.GeoDataFrame(out, geometry="geometry", crs="EPSG:4326"), int(inside.sum())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--osm", default="data/raw/osm/facilities.gpkg")
    ap.add_argument("--schools", default="data/raw/official_services/schools_official.csv")
    ap.add_argument("--health", default="data/raw/official_services/health_official.csv")
    ap.add_argument("--douars", default="data/processed/douars.csv")
    # toutes les communes de la région, urbaines comprises (communes.gpkg ne garde que les rurales)
    ap.add_argument("--all-communes", default="data/external/morocco-communes/data/v1/geometry/01.topojson")
    ap.add_argument("--out", default="data/raw/services/facilities.gpkg")
    a = ap.parse_args()

    d = pd.read_csv(a.douars, dtype={"douar_id": str}, encoding="utf-8-sig")
    prov_codes = d.loc[d["province_ar"] == OFFICIAL_PROVINCE, "douar_id"].str[:3].unique()
    assert len(prov_codes) == 1, "code province ambigu"
    com = gpd.read_file(a.all_communes, layer="communes")
    com = com.set_crs("EPSG:4326") if com.crs is None else com.to_crs("EPSG:4326")
    area = com[com["code"].str.startswith("01" + prov_codes[0])].geometry.union_all()   # code 9 = "01" + 7 chiffres

    schools, s_missing = read_official(a.schools, "school")
    health, h_missing = read_official(a.health, "health")
    out, n_osm_removed = merge(gpd.read_file(a.osm), schools, health, area)

    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    out.to_file(a.out, driver="GPKG")
    meta = {
        "official_province": OFFICIAL_PROVINCE, "official_files": [a.schools, a.health],
        "official_source": "dépôt RifAccess/RifAccess (Mission 2), data.gov.ma, ODbL",
        "official_located": {"school": len(schools), "health": len(health)},
        "official_without_coordinates": {"school": s_missing, "health": h_missing},
        "official_geoloc_status": out[out.source == "official"].groupby(["facility_type", "geoloc_status"]).size()
                                    .rename("n").reset_index().to_dict("records"),
        "osm_removed_in_official_province": n_osm_removed,
        "osm_kept_elsewhere": out[out.source == "osm"].facility_type.value_counts().to_dict(),
    }
    Path(a.out).with_suffix(".json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(meta, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
