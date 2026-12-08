"""Pipeline RifAccess : Raw -> Staging -> Core -> Analytics.   python -m rifaccess.pipeline

Entrées réelles uniquement, déclarées dans config.yaml (section real) : registre HCP des douars,
points des douars, routes et établissements OpenStreetMap. Il n'existe pas de mode de démonstration.
"""
import argparse
import json
import platform
from datetime import datetime, timezone
import pandas as pd

from . import __version__, ingest, quality, accessibility, indicators
from .config import load_config, resolve


def run(config_path=None):
    cfg = load_config(config_path)
    r = cfg["real"]
    paths = {"roads": resolve(cfg, r["roads"]), "facilities": resolve(cfg, r["facilities"])}
    if r.get("study_area"):
        paths["study_area"] = resolve(cfg, r["study_area"])
    source = r.get("douars_source", "csv")
    if source == "mission1":
        m1 = r["mission1"]
        paths["douars"] = resolve(cfg, m1["douars_csv"])
        paths["matching"] = resolve(cfg, m1["matching_csv"])
        oc = m1.get("official_coordinates") or {}
        if oc.get("csv"):
            paths["official_coordinates"] = resolve(cfg, oc["csv"])
    elif source == "csv":
        paths["douars"] = resolve(cfg, r["douars_csv"])
    else:
        raise ValueError("real.douars_source doit être 'mission1' ou 'csv'")
    missing = [f"{k} : {p}" for k, p in paths.items() if not p.exists()]
    if missing:
        raise FileNotFoundError("Fichiers d'entrée introuvables :\n  " + "\n  ".join(missing)
                                + "\nVoir data/README.md pour les préparer (OpenStreetMap, listes officielles).")
    if source == "mission1":
        official = None
        if "official_coordinates" in paths:
            master_ids = pd.read_csv(paths["douars"], dtype={"douar_id": str}, encoding="utf-8-sig")["douar_id"]
            official = ingest.read_official_coordinates(paths["official_coordinates"], oc["id_column"],
                                                        oc["x_column"], oc["y_column"], oc["crs"], master_ids)
        raw_douars = ingest.read_douars_mission1(paths["douars"], paths["matching"],
                                                 m1["accepted_match_status"], official)
    else:
        raw_douars = ingest.read_douars(paths["douars"], r["column_map"])
    study_area = ingest.read_study_area(paths["study_area"], cfg) if "study_area" in paths else None

    dirs = {k: resolve(cfg, cfg["paths"][k]) for k in ["staging_dir", "core_dir", "analytics_dir"]}
    for d in dirs.values():
        d.mkdir(parents=True, exist_ok=True)

    # Raw -> Staging
    staged = ingest.stage_douars(raw_douars, cfg, study_area)
    staged.to_csv(dirs["staging_dir"] / "stg_douars.csv", index=False)

    # Core
    dim_douar = ingest.build_dim_douar(staged, cfg)
    dim_fac = ingest.build_dim_facility(ingest.read_layer(paths["facilities"], cfg))
    dim_road = ingest.build_dim_road(ingest.read_layer(paths["roads"], cfg), cfg)
    dim_douar.to_file(dirs["core_dir"] / "dim_douar.gpkg", driver="GPKG")
    dim_fac.to_file(dirs["core_dir"] / "dim_facility.gpkg", driver="GPKG")
    dim_road.to_file(dirs["core_dir"] / "dim_road.gpkg", driver="GPKG")

    # Qualité
    qr = quality.run_checks(dim_douar, dim_fac, dim_road)

    # Analytics
    fa, dist_road, net = accessibility.compute_accessibility(dim_douar, dim_fac, dim_road, cfg)
    rai = indicators.rai_proxy(dim_douar, dist_road, cfg["rai_thresholds_m"])
    expo = indicators.exposed_population(fa, dim_douar, cfg["service_thresholds_m"])

    for df in (fa, rai, expo):
        df["data_mode"] = "REEL"
    a = dirs["analytics_dir"]
    qr.to_csv(a / "quality_report.csv", index=False)
    fa.to_csv(a / "fact_accessibility.csv", index=False)
    dist_road.to_csv(a / "fact_distance_to_road.csv", index=False)
    rai.to_csv(a / "fact_rai_proxy.csv", index=False)
    expo.to_csv(a / "fact_exposed_population.csv", index=False)

    meta = {"data_mode": "REEL",
            "run_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "rifaccess_version": __version__, "python": platform.python_version(),
            "crs_work": cfg["crs_work"], "snap_tolerance_m": cfg["snap_tolerance_m"],
            "detour_min_straight_m": cfg["detour_min_straight_m"],
            "study_area": r.get("study_area") or f"bbox {cfg['study_bbox']}",
            "coordinates_source": "official_coordinates" if "official_coordinates" in paths else source,
            "douars_source": source,
            "accepted_match_status": r["mission1"]["accepted_match_status"] if source == "mission1" else None,
            "inputs": {k: str(v.relative_to(cfg["_root"])) if v.is_relative_to(cfg["_root"]) else v.name
                       for k, v in paths.items()},
            "graph_nodes": net.G.number_of_nodes(), "graph_edges": net.G.number_of_edges(),
            "graph_connected_components": net.n_components()}
    (a / "run_metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"staged": staged, "quality": qr, "accessibility": fa, "rai": rai, "exposure": expo, "meta": meta}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=None)
    args = ap.parse_args()
    res = run(args.config)
    print(res["quality"].to_string(index=False))
    print(res["rai"].to_string(index=False))
    print(res["exposure"].to_string(index=False))
