"""Synthèse publiable des résultats : agrégats par commune et par province (aucune donnée au douar).

Lit les sorties du pipeline (data/core, data/analytics) et le registre HCP (data/processed), puis écrit :
  data/results/communes_acces.csv    une ligne par commune rurale
  data/results/provinces_acces.csv   une ligne par province ou préfecture, plus la région
et affiche les chiffres clés repris dans le README.

    python scripts/03_synthese_resultats.py
"""
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROVINCE_LATIN = {
    "الحسيمة": "Al Hoceïma", "العرائش": "Larache", "المضيق - الفنيدق": "M'diq-Fnideq", "تطوان": "Tétouan",
    "شفشاون": "Chefchaouen", "طنجة - أصيلة": "Tanger-Assilah", "فحص - انجرة": "Fahs-Anjra", "وزان": "Ouezzane",
}
SCHOOL_KM, HEALTH_KM = 3, 5


def load():
    meta = json.loads((ROOT / "data/analytics/run_metadata.json").read_text(encoding="utf-8"))
    hcp = pd.read_csv(ROOT / "data/processed/douars.csv", dtype={"douar_id": str, "commune_code_7": str}, encoding="utf-8-sig")
    dec = pd.read_csv(ROOT / "data/processed/hcp_declared_distances.csv", dtype={"douar_id": str}, encoding="utf-8-sig")
    com = gpd.read_file(ROOT / "data/processed/communes.gpkg")[["commune_code_7", "commune_ar", "name_osm_latin"]]
    dd = gpd.read_file(ROOT / "data/core/dim_douar.gpkg")[["douar_id", "douar_key", "analysable"]]
    fa = pd.read_csv(ROOT / "data/analytics/fact_accessibility.csv", dtype={"douar_key": str})
    road = pd.read_csv(ROOT / "data/analytics/fact_distance_to_road.csv", dtype={"douar_key": str})
    d = hcp[["douar_id", "commune_code_7", "province_ar", "population"]].merge(dec, on="douar_id", how="left")
    d = d.merge(dd.astype({"douar_id": str}).drop_duplicates("douar_id"), on="douar_id", how="left")
    d["analysable"] = d["analysable"].fillna(False).astype(bool)
    for s in ("school", "health"):
        x = fa[fa.service_type == s].set_index("douar_key")["network_distance_m"] / 1000
        d[f"{s}_km"] = d["douar_key"].map(x)
    d["road_km"] = d["douar_key"].map(road.set_index("douar_key")["distance_to_road_m"] / 1000)
    d["province"] = d["province_ar"].map(PROVINCE_LATIN)
    return meta, d, com


def summarise(g):
    loc = g[g["analysable"]]
    known = g[g["dist_paved_road_km"].notna()]
    pk = known["population"].sum()
    out = {
        "douars": len(g), "population": int(g["population"].sum()),
        "douars_localises": len(loc), "population_localisee": int(loc["population"].sum()),
        "ecole_km_mediane": loc["school_km"].median(), "sante_km_mediane": loc["health_km"].median(),
        "route_km_mediane": loc["road_km"].median(),
        f"pop_ecole_plus_{SCHOOL_KM}km": int(loc.loc[loc["school_km"] > SCHOOL_KM, "population"].sum()),
        f"pop_sante_plus_{HEALTH_KM}km": int(loc.loc[loc["health_km"] > HEALTH_KM, "population"].sum()),
        "pop_sante_plus_10km": int(loc.loc[loc["health_km"] > 10, "population"].sum()),
        "hcp_route_goudronnee_2km_pct": 100 * known.loc[known["dist_paved_road_km"] <= 2, "population"].sum() / pk if pk else np.nan,
        "hcp_sante_km_moyenne_ponderee": np.average(known["dist_health_centre_km"].dropna(),
                                                     weights=known.loc[known["dist_health_centre_km"].notna(), "population"])
        if known["dist_health_centre_km"].notna().any() else np.nan,
    }
    pl = out["population_localisee"]
    out["part_pop_sante_plus_5km_pct"] = 100 * out[f"pop_sante_plus_{HEALTH_KM}km"] / pl if pl else np.nan
    out["part_pop_ecole_plus_3km_pct"] = 100 * out[f"pop_ecole_plus_{SCHOOL_KM}km"] / pl if pl else np.nan
    return pd.Series(out)


def main():
    meta, d, com = load()
    out = ROOT / "data/results"
    out.mkdir(parents=True, exist_ok=True)
    c = d.groupby("commune_code_7").apply(summarise, include_groups=False).reset_index()
    c = com.merge(c, on="commune_code_7", how="right").merge(
        d.drop_duplicates("commune_code_7")[["commune_code_7", "province"]], on="commune_code_7", how="left")
    c = c[["province", "commune_code_7", "name_osm_latin", "commune_ar"] + [k for k in c.columns if k not in
          ("province", "commune_code_7", "name_osm_latin", "commune_ar")]].sort_values(["province", "name_osm_latin"])
    c.round(2).to_csv(out / "communes_acces.csv", index=False, encoding="utf-8")
    p = d.groupby("province").apply(summarise, include_groups=False)
    p.loc["Région Tanger-Tétouan-Al Hoceïma"] = summarise(d)
    p.round(2).to_csv(out / "provinces_acces.csv", encoding="utf-8")
    note = {"calcul": meta.get("run_at_utc"), "positions": meta.get("coordinates_source"),
            "statuts_retenus": meta.get("accepted_match_status"), "seuils_km": {"ecole": SCHOOL_KM, "sante": HEALTH_KM},
            "unite": "agrégats par commune et par province ; distances réseau par la route en km (médianes des douars localisés)"}
    (out / "LISEZMOI.json").write_text(json.dumps(note, indent=2, ensure_ascii=False), encoding="utf-8")
    pd.set_option("display.width", 200)
    print(p.round(1).T.to_string())


if __name__ == "__main__":
    main()
