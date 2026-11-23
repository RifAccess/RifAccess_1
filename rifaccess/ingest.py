"""Ingestion + staging + core. Même chemin de code pour données synthétiques et réelles."""
import unicodedata
import numpy as np
import pandas as pd
import geopandas as gpd

REQUIRED_DOUAR_COLS = ["douar_id", "name", "population", "lon", "lat"]


def _normalize_name(s):
    if pd.isna(s):
        return s
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return " ".join(s.casefold().split())


def read_douars(path, column_map=None):
    """Lit le CSV de douars. Le fichier original n'est jamais modifié."""
    src_id = (column_map or {}).get("douar_id", "douar_id")
    df = pd.read_csv(path, dtype={src_id: str}, encoding="utf-8-sig")   # codes en texte : zéros de tête conservés
    if column_map:
        df = df.rename(columns={v: k for k, v in column_map.items()})
    missing = [c for c in REQUIRED_DOUAR_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"Colonnes manquantes dans le fichier douars : {missing}. "
                         f"Colonnes trouvées : {list(df.columns)}. Ajuster real.column_map dans config.yaml.")
    return df


# Colonnes de la Mission 1 reportées telles quelles (traçabilité de la localisation)
MISSION1_KEEP = ["commune_code_7", "fraction_code_10", "commune_ar", "fraction_ar", "douar_type",
                 "households", "profile_suppressed", "name_not_unique_in_province", "reference_date"]
MATCHING_KEEP = ["match_status", "match_method", "source_gps", "licence_status", "review_status",
                 "confidence_note", "qa_outside_rough_bbox", "qa_shared_point", "qa_far_from_fraction",
                 "qa_point_in_declared_commune"]


def read_douars_mission1(douars_path, matching_path, accepted_status):
    """Adaptateur Mission 1 -> format attendu par le pipeline.

    - `douars.csv` est la liste maîtresse (1 ligne par douar, population HCP) ;
    - `douar_matching.csv` apporte le point candidat et son statut ; jointure sur `douar_id` uniquement ;
    - seuls les statuts de `accepted_status` donnent des coordonnées. Les autres douars sont conservés
      sans coordonnées (donc non analysables et signalés), jamais placés sur un centroïde.
    """
    d = pd.read_csv(douars_path, dtype={"douar_id": str}, encoding="utf-8-sig")
    m = pd.read_csv(matching_path, dtype={"douar_id": str}, encoding="utf-8-sig")
    for name, df, cols in [("douars", d, ["douar_id", "source_name", "name_norm", "population"]),
                           ("matching", m, ["douar_id", "latitude", "longitude", "match_status"])]:
        miss = [c for c in cols if c not in df.columns]
        if miss:
            raise ValueError(f"Fichier {name} de la Mission 1 : colonnes manquantes {miss}")
    if m["douar_id"].duplicated().any():
        raise ValueError("douar_matching.csv contient plusieurs lignes pour un même douar_id : grain attendu = 1 ligne par douar")
    orphans = set(m["douar_id"]) - set(d["douar_id"])
    if orphans:
        raise ValueError(f"{len(orphans)} douar_id du fichier de correspondance absents de douars.csv")

    keep_d = ["douar_id", "source_name", "name_norm", "population"] + [c for c in MISSION1_KEEP if c in d.columns]
    keep_m = ["douar_id", "latitude", "longitude"] + [c for c in MATCHING_KEEP if c in m.columns]
    out = d[keep_d].merge(m[keep_m], on="douar_id", how="left", validate="1:1")
    out["match_status"] = out["match_status"].fillna("unmatched")
    accepted = out["match_status"].isin(accepted_status)
    out["lon"] = out["longitude"].where(accepted)
    out["lat"] = out["latitude"].where(accepted)
    out["location_method"] = np.where(accepted & out["lon"].notna() & out["lat"].notna(),
                                      "mission1_" + out.get("match_method", pd.Series("point", index=out.index)).fillna("point").astype(str),
                                      "none")
    # drapeaux qa_* : booléens avec nuls (douars sans point) -> type booléen nullable, écrivable en GPKG
    tf = {True: True, False: False, "True": True, "False": False}
    for c in [c for c in out.columns if c.startswith("qa_")]:
        out[c] = out[c].map(tf).astype("boolean")
    out = out.drop(columns=["latitude", "longitude"]).rename(columns={"source_name": "name"})
    return out


def read_study_area(path, cfg):
    """Emprise d'étude = union des polygones (ex. communes validées), en crs_geo."""
    g = gpd.read_file(path).to_crs(cfg["crs_geo"])
    return g.geometry.union_all()


def stage_douars(df, cfg, study_area=None):
    """Staging : typage, normalisation non destructive, drapeaux qualité. Aucune ligne supprimée.
    `study_area` (polygone en crs_geo) remplace le rectangle `study_bbox` quand il est fourni."""
    out = df.copy()
    out["name_original"] = out["name"]
    # Un nom normalisé fourni en amont (ex. Mission 1, noms arabes) prime : la normalisation ASCII
    # ci-dessous viderait un nom en écriture arabe.
    out["name_normalized"] = out["name_norm"] if "name_norm" in out.columns else out["name"].map(_normalize_name)
    out["population"] = pd.to_numeric(out["population"], errors="coerce")   # nul reste nul (pas 0)
    out["lon"] = pd.to_numeric(out["lon"], errors="coerce")
    out["lat"] = pd.to_numeric(out["lat"], errors="coerce")
    out["has_location"] = out[["lon", "lat"]].notna().all(axis=1)
    if study_area is not None:
        pts = gpd.points_from_xy(out["lon"].fillna(0), out["lat"].fillna(0))
        out["in_study_area"] = out["has_location"] & pd.Series(study_area.covers(pts), index=out.index)
    else:
        lon0, lat0, lon1, lat1 = cfg["study_bbox"]
        out["in_study_area"] = out["has_location"] & out["lon"].between(lon0, lon1) & out["lat"].between(lat0, lat1)
    out["dup_id"] = out.duplicated("douar_id", keep=False)
    out["pop_missing"] = out["population"].isna()
    out["pop_negative"] = out["population"] < 0
    return out


def build_dim_douar(staged, cfg):
    """Core : identifiants stables, géométrie projetée, méthode de localisation.
    Un douar sans coordonnées n'est JAMAIS remplacé par un centroïde de commune."""
    d = staged.copy()
    d["douar_key"] = d["douar_id"].astype(str)
    dup_rank = d.groupby("douar_id").cumcount()
    d.loc[d["dup_id"], "douar_key"] = d["douar_id"].astype(str) + "__" + dup_rank.astype(str)
    d["analysable"] = d["has_location"] & d["in_study_area"] & ~d["dup_id"] & ~d["pop_negative"].fillna(False)
    geom = gpd.points_from_xy(d["lon"], d["lat"], crs=cfg["crs_geo"])
    g = gpd.GeoDataFrame(d, geometry=geom, crs=cfg["crs_geo"])
    g.loc[~d["has_location"].values, "geometry"] = None
    if "location_method" in d.columns:
        g["location_method"] = np.where(d["has_location"], d["location_method"], "none")
    else:
        g["location_method"] = np.where(d["has_location"], "source_point", "none")
    return g.to_crs(cfg["crs_work"])


def read_layer(path, cfg):
    return gpd.read_file(path).to_crs(cfg["crs_work"])


def build_dim_facility(gdf):
    f = gdf.copy()
    f["facility_type"] = f["facility_type"].where(f["facility_type"].isin(["school", "health"]), "unknown")
    return f


def build_dim_road(gdf, cfg):
    r = gdf.copy()
    r["highway"] = r["highway"].fillna("unknown")
    r["eligible"] = r["highway"].isin(cfg["eligible_road_classes"])
    return r
