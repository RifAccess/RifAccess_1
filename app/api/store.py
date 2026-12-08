"""Données de l'application, chargées une fois depuis les sorties du pipeline (lecture seule).

Aucune valeur n'est inventée : jointures et agrégats simples sur data/processed, data/core, data/analytics.
"""
import json
import os
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

from rifaccess.config import load_config

ROOT = Path(__file__).resolve().parents[2]
PROVINCE_LATIN = {
    "الحسيمة": "Al Hoceïma", "العرائش": "Larache", "المضيق - الفنيدق": "M'diq-Fnideq", "تطوان": "Tétouan",
    "شفشاون": "Chefchaouen", "طنجة - أصيلة": "Tanger-Assilah", "فحص - انجرة": "Fahs-Anjra", "وزان": "Ouezzane",
}
HEALTH_GROUP = {  # catégories officielles (Mission 2) -> groupes d'affichage
    "Hopital provincial": "hopital", "Dispensaire rural": "dispensaire",
    "Centre de sante rural niveau 1": "centre", "Centre de sante rural niveau 2": "centre",
    "Centre de sante urbain niveau 1": "centre",
}
SCHOOL_GROUP = {"primaire": "primaire", "college": "college", "lycee": "lycee"}


def _num(v, nd=1):
    return None if v is None or (isinstance(v, float) and np.isnan(v)) else round(float(v), nd)


def _read_json(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


class Store:
    def __init__(self):
        data = ROOT / "data"
        pilot = data / "confidential" / "tanger_assilah_pilot"
        dataset = os.environ.get("RIFACCESS_DATASET") or (
            "tanger-assilah" if (pilot / "dashboard.enabled").is_file() else "standard"
        )
        if dataset not in {"standard", "tanger-assilah"}:
            raise ValueError("RIFACCESS_DATASET doit valoir standard ou tanger-assilah")
        self.pilot = dataset == "tanger-assilah"
        self.cfg = load_config(pilot / "config.yaml") if self.pilot else load_config()
        outputs = self.cfg["_root"]
        p = data / "processed"
        core, ana = (outputs / self.cfg["paths"][key] for key in ("core_dir", "analytics_dir"))
        meta_path = ana / "run_metadata.json"
        if not meta_path.is_file():
            raise FileNotFoundError(f"Aucun résultat de calcul dans {ana}. Lancer d'abord le pipeline sur les données "
                                    "réelles (python -m rifaccess.pipeline), voir data/README.md.")
        self.meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if self.meta.get("data_mode") != "REEL":
            raise ValueError("Ces résultats ne proviennent pas d'une exécution sur données réelles : relancer le pipeline.")
        if self.pilot and (self.meta["data_mode"], self.meta["coordinates_source"]) != ("REEL", "official_coordinates"):
            raise ValueError("Le pilote exige une exécution réelle avec les coordonnées officielles.")
        self.meta["dataset"] = dataset
        W = self.cfg["crs_work"]

        hcp = pd.read_csv(p / "douars.csv", dtype={"douar_id": str, "commune_code_7": str}, encoding="utf-8-sig")
        hcp["province"] = hcp["province_ar"].map(PROVINCE_LATIN)
        declared = pd.read_csv(p / "hcp_declared_distances.csv", dtype={"douar_id": str}, encoding="utf-8-sig")
        com = gpd.read_file(p / "communes.gpkg").to_crs("EPSG:4326")
        com["commune_code_7"] = com["commune_code_7"].astype(str)
        com = com.merge(hcp.drop_duplicates("commune_code_7")[["commune_code_7", "province"]], on="commune_code_7", how="left")

        dd = gpd.read_file(core / "dim_douar.gpkg")                       # CRS de travail (métrique)
        dd["douar_key"] = dd["douar_key"].astype(str)
        dd["commune_code_7"] = dd["douar_id"].astype(str).str[:7]        # le GPKG perd le zéro de tête
        dd = dd.merge(hcp[["douar_id", "province", "cercle_ar"]], on="douar_id", how="left") \
               .merge(com[["commune_code_7", "name_osm_latin"]].rename(columns={"name_osm_latin": "commune_latin"}),
                      on="commune_code_7", how="left") \
               .merge(declared, on="douar_id", how="left")
        for col in ("dist_paved_road_km", "dist_drivable_road_km", "dist_primary_school_km", "dist_middle_school_km",
                    "dist_high_school_km", "dist_health_centre_km"):
            if col not in dd:          # colonne absente du fichier déclaré : inconnue, pas zéro
                dd[col] = np.nan
        # Un fichier de douars au format csv ne porte pas les métadonnées de la Mission 1 :
        # les attributs absents restent vides plutôt que d'être inventés.
        defaults = {"commune_ar": None, "fraction_ar": None, "douar_type": None,
                    "households": None, "profile_suppressed": None, "match_status": "unmatched",
                    "source_gps": None, "qa_outside_rough_bbox": None, "qa_shared_point": None,
                    "qa_far_from_fraction": None, "qa_point_in_declared_commune": None}
        for col, default in defaults.items():
            if col not in dd:
                dd[col] = default
        for col in ("commune_code_7", "province", "cercle_ar", "commune_latin", "commune_ar", "fraction_ar", "douar_type"):
            dd[col] = dd[col].astype(object).where(dd[col].notna(), None)
        fa = pd.read_csv(ana / "fact_accessibility.csv", dtype={"douar_key": str})
        for s in ("school", "health"):
            x = fa[fa.service_type == s].set_index("douar_key")
            dd[f"{s}_net_m"] = dd["douar_key"].map(x["network_distance_m"])
            dd[f"{s}_dir_m"] = dd["douar_key"].map(x["straight_distance_m"])
            dd[f"{s}_detour"] = dd["douar_key"].map(x["detour_ratio"])
            dd[f"{s}_fac"] = dd["douar_key"].map(x["nearest_facility_network"])
            status = dd["douar_key"].map(x["network_status"])
            dd[f"{s}_status"] = status.astype(object).where(status.notna(), None)
        road = pd.read_csv(ana / "fact_distance_to_road.csv", dtype={"douar_key": str}).set_index("douar_key")
        dd["road_m"] = dd["douar_key"].map(road["distance_to_road_m"])
        if self.pilot:
            com = com[com.commune_code_7.isin(dd.commune_code_7)].copy()
            dd["source_gps"] = "HCP"
            dd["match_status"] = "hcp_official"
            dd["confidence_note"] = "Coordonnées officielles transmises par le HCP."
            dd["review_status"] = None
            for flag in ("qa_outside_rough_bbox", "qa_shared_point", "qa_far_from_fraction"):
                dd[flag] = False  # Old flags describe replaced candidate points.
            polygons = com.to_crs(dd.crs).set_index("commune_code_7").geometry
            dd["qa_point_in_declared_commune"] = [
                polygons[code].covers(point) for code, point in zip(dd.commune_code_7, dd.geometry)
            ]
        self.douars_work = dd
        self.douars = dd.to_crs("EPSG:4326")
        self.communes = com

        # toutes les communes de la région (urbaines comprises) : limites régionale et provinciales complètes,
        # localisation administrative des établissements. Code 9 chiffres = "01" + province (3) + ...
        topo = ROOT / "data" / "external" / "morocco-communes" / "data" / "v1" / "geometry" / "01.topojson"
        allc = gpd.read_file(topo, layer="communes")
        allc = allc.set_crs("EPSG:4326") if allc.crs is None else allc.to_crs("EPSG:4326")
        allc["geometry"] = allc.geometry.make_valid()
        prov_of_code = dict(zip(hcp["douar_id"].str[:3], hcp["province"]))
        # Le code de la commune urbaine de Tanger est « 001511010 » dans morocco-communes (un zéro de trop) :
        # sans correction, il serait lu comme province 151 (Chefchaouen) au lieu de 511 (Tanger-Assilah).
        prov_code = np.where(allc["code"].str.startswith("00"), allc["code"].str[3:6], allc["code"].str[2:5])
        allc["province"] = pd.Series(prov_code, index=allc.index).map(prov_of_code)
        self.communes_all = allc[allc.province.isin(dd.province.dropna())] if self.pilot else allc
        self.region = self.communes_all.geometry.union_all()

        fac = gpd.read_file(core / "dim_facility.gpkg")
        for col, default in {"category": None, "source": "osm", "geoloc_status": "osm_unverified"}.items():
            if col not in fac:
                fac[col] = default
        if self.pilot:
            fac["source"] = "osm"
            fac["geoloc_status"] = "osm_unverified"
        adm = gpd.sjoin(fac.to_crs("EPSG:4326")[["geometry"]], allc[["name", "province", "geometry"]], how="left", predicate="within")
        adm = adm[~adm.index.duplicated()]
        fac["commune"], fac["province"] = adm["name"].values, adm["province"].values
        fac["group"] = np.where(fac["facility_type"] == "school", fac["category"].map(SCHOOL_GROUP),
                                fac["category"].map(HEALTH_GROUP))
        fac["group"] = fac["group"].fillna(pd.Series(np.where(fac["source"] == "osm", "non_precise", "autre"), index=fac.index))
        self.facilities_work = fac
        self.facilities = fac.to_crs("EPSG:4326")

        roads = gpd.read_file(core / "dim_road.gpkg")
        for col in ("name", "ref", "surface", "tracktype", "access"):
            if col not in roads:
                roads[col] = None
        if "road_segment_id" not in roads:
            roads["road_segment_id"] = roads.index.astype(str)
        roads["length_m"] = roads.length
        self.roads_work = roads
        self.roads = roads.to_crs("EPSG:4326")

        self.quality = pd.read_csv(ana / "quality_report.csv")
        self.rai = pd.read_csv(ana / "fact_rai_proxy.csv")
        self.exposed = pd.read_csv(ana / "fact_exposed_population.csv")
        self.merge_meta = _read_json(ROOT / "data" / "raw" / "services" / "facilities.json")
        self.osm_meta = _read_json(ROOT / "data" / "raw" / "osm" / "osm_extract_metadata.json")
        if self.pilot:
            self.osm_meta = _read_json(pilot / "osm" / "osm_extract_metadata.json")
            self.merge_meta = None
        self.thresholds = self.cfg["service_thresholds_m"]
        self.communes_stats = self._commune_stats()

    # ------------------------------------------------------------------ agrégats
    def _commune_stats(self):
        d = self.douars
        loc = d[d["analysable"].astype(bool)]
        g = d.groupby("commune_code_7").agg(n_douars=("douar_id", "size"), population=("population", "sum"))
        gl = loc.groupby("commune_code_7").agg(n_located=("douar_id", "size"), pop_located=("population", "sum"),
                                               school_med_m=("school_net_m", "median"), health_med_m=("health_net_m", "median"),
                                               road_med_m=("road_m", "median"))
        for s in ("school", "health"):
            far = loc[loc[f"{s}_net_m"] > self.thresholds[s]].groupby("commune_code_7")["population"].sum()
            gl[f"{s}_pop_far"] = far
        # distances déclarées par le HCP (RGPH 2024), tous les douars de la commune dont le profil est publié
        known = d[d["dist_paved_road_km"].notna() & d["population"].notna()]
        gh = known.groupby("commune_code_7").agg(hcp_health_med_km=("dist_health_centre_km", "median"),
                                                 hcp_pop_known=("population", "sum"))
        gh["hcp_paved_2km_pct"] = 100 * known[known["dist_paved_road_km"] <= 2].groupby("commune_code_7")["population"].sum() \
            .reindex(gh.index).fillna(0) / gh["hcp_pop_known"]
        return g.join(gl).join(gh).fillna({"n_located": 0, "pop_located": 0, "school_pop_far": 0, "health_pop_far": 0})

    def summary(self, province=None, commune=None):
        d = self.douars
        if province:
            d = d[d["province"] == province]
        if commune:
            d = d[d["commune_code_7"] == commune]
        loc = d[d["analysable"].astype(bool)]
        out = {"n_douars": int(len(d)), "n_located": int(len(loc)), "population": int(d["population"].sum()),
               "pop_located": int(loc["population"].sum()), "n_communes": int(d["commune_code_7"].nunique()),
               "n_provinces": int(d["province"].nunique())}
        for s in ("school", "health"):
            v = loc[f"{s}_net_m"]
            out[s] = {"median_net_km": _num(v.median() / 1000, 2), "median_dir_km": _num(loc[f"{s}_dir_m"].median() / 1000, 2),
                      "threshold_km": self.thresholds[s] / 1000,
                      "pop_far": int(loc.loc[v > self.thresholds[s], "population"].sum()),
                      "n_no_distance": int(v.isna().sum())}
        out["road_median_km"] = _num(loc["road_m"].median() / 1000, 2)
        # Indicateur officiel : distance moyenne déclarée par le HCP (RGPH 2024) à la route goudronnée, par douar.
        # Tous les douars du périmètre comptent, localisés ou non ; les profils masqués (« X ») sont exclus.
        known = d[d["dist_paved_road_km"].notna() & d["population"].notna()]
        pop_known = known["population"].sum()
        out["hcp_paved_2km_pct"] = _num(100 * known.loc[known["dist_paved_road_km"] <= 2, "population"].sum() / pop_known, 1) if pop_known else None
        out["hcp_paved_known_pop"] = int(pop_known)
        out["hcp_health_med_km"] = _num(known["dist_health_centre_km"].median(), 1)
        return out
