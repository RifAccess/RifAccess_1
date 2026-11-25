#!/usr/bin/env python3
"""
RifAccess - Mission 1 : construction de la base des douars (région Tanger-Tétouan-Al Hoceïma,
ou une seule province avec --province).

Entrées
  --xlsx          Classeur HCP "Population et ménages par douar, région TTA, RGPH 2024" (non modifié, dans data/raw/)
  --places        (optionnel) api/data/douar-places.json du dépôt zkousama/morocco-communes
                  -> points candidats issus de GeoNames et d'OpenStreetMap
  --repo-douars   (optionnel) data/v1/douars/douars.csv du même dépôt, utilisé uniquement
                  comme contrôle croisé des ménages et de la population

Sorties (dans --out)
  douars.csv                  1 ligne par douar : identité, hiérarchie, type, ménages, population (SANS coordonnées)
  douar_matching.csv          1 ligne par douar : point candidat, source, statut, justification, licence
  douars.gpkg                 points candidats utilisables (WGS84), couche "douars"
  hcp_declared_distances.csv  distances moyennes DÉCLARÉES par le HCP (référence de validation, pas une vérité terrain)
  qa_report.md                contrôles qualité chiffrés

Règles appliquées (plan de collecte V1.0, §1.2 et §3) :
  - aucune coordonnée inventée ; aucun centroïde communal ;
  - jointure sur le CODE à 13 chiffres, jamais sur le nom seul ;
  - noms d'origine conservés, noms normalisés ajoutés à côté ;
  - 'X' (donnée supprimée par le HCP) n'est jamais converti en zéro ;
  - points d'origine "other" (fichier acheté, licence inconnue) EXCLUS de toutes les sorties ;
  - aucun statut 'confirmed' tant qu'une revue manuelle sous QGIS n'a pas eu lieu.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

CRS_GEO = "EPSG:4326"
CRS_METRIC = "EPSG:32630"  # UTM 30N : candidat du plan (§6.3), à valider selon l'emprise

TYPE_MAP = {"دوار مجمع": "grouped", "دوار مجزأ": "split", "دوار مشتت": "dispersed"}
TYPE_FR = {"grouped": "Douar groupé", "split": "Douar éclaté", "dispersed": "Douar dispersé"}

DIST_COLS = [
    "dist_paved_road_km",
    "dist_drivable_road_km",
    "dist_primary_school_km",
    "dist_middle_school_km",
    "dist_high_school_km",
    "dist_health_centre_km",
]

# Seuil d'ALERTE pour la revue (heuristique de l'équipe, pas une norme).
FAR_FROM_FRACTION_KM = 10.0
# Contrôle grossier d'emprise (hypothèse) : à remplacer par un test d'appartenance à la commune sous QGIS.
# Emprise des 146 communes TTA (01.topojson : lon -6.24/-3.80, lat 34.51/35.92) + ~0,1° de marge.
BBOX_LAT = (34.4, 36.0)
BBOX_LNG = (-6.4, -3.7)

ATTRIBUTION = {
    "geonames": "GeoNames, CC BY 4.0",
    "osm": "OpenStreetMap contributors, ODbL",
}


def norm_ar(s: object) -> str | None:
    """Nom normalisé POUR COMPARAISON uniquement (ne remplace jamais le nom d'origine)."""
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return None
    t = unicodedata.normalize("NFKC", str(s))
    t = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", t)  # diacritiques + tatweel
    t = t.translate(str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي"}))
    return re.sub(r"\s+", " ", t).strip()


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_hcp(xlsx: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Lit les deux feuilles de données (les 4 premières lignes sont des en-têtes)."""
    pop = pd.read_excel(xlsx, sheet_name=0, header=None, skiprows=4, dtype=object)
    men = pd.read_excel(xlsx, sheet_name=1, header=None, skiprows=4, dtype=object)

    base = ["code", "region_ar", "province_ar", "cercle_ar", "commune_ar", "fraction_ar", "name_ar", "type_ar", "households", "population"]
    pop = pop.iloc[:, :10].copy()
    pop.columns = base
    men = men.iloc[:, : 10 + 8 + 6].copy()
    men.columns = base + [f"dwelling_{i}" for i in range(8)] + DIST_COLS

    def _clean(df: pd.DataFrame) -> pd.DataFrame:
        # Les lignes de pied de page (légende des symboles) n'ont pas de code numérique.
        df = df[pd.to_numeric(df["code"], errors="coerce").notna()].copy()
        # Le classeur stocke le code comme nombre : le zéro de tête (ex. province 051...) est perdu.
        df["code"] = df["code"].astype("int64").astype(str).str.zfill(13)
        return df.reset_index(drop=True)

    return _clean(pop), _clean(men)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--xlsx", required=True, type=Path)
    ap.add_argument("--places", type=Path, default=None)
    ap.add_argument("--repo-douars", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=Path("data/processed"))
    ap.add_argument("--province", default=None, help="nom arabe d'une province (ex. شفشاون) ; défaut : toute la région")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    qa: list[str] = []

    # ------------------------------------------------------------------ 1. Population / ménages
    pop, men = load_hcp(args.xlsx)
    qa.append(f"- Classeur : `{args.xlsx.name}` (sha256 `{sha256(args.xlsx)[:16]}…`)")
    qa.append(f"- Lignes lues : feuille population {len(pop)}, feuille ménages {len(men)} (toutes provinces TTA)")

    d, m = pop.copy(), men.copy()
    if args.province:
        d = d[d["province_ar"].astype(str).str.contains(args.province)].copy()
        m = m[m["province_ar"].astype(str).str.contains(args.province)].copy()
        assert len(d) > 0, "Province introuvable : vérifier --province"

    # Contrôles d'intégrité (le script échoue si l'un d'eux casse).
    assert d["code"].is_unique, "Codes douar non uniques"
    assert set(d["code"]) == set(m["code"]), "Les deux feuilles ne couvrent pas les mêmes douars"
    d["households"] = pd.to_numeric(d["households"], errors="raise")
    d["population"] = pd.to_numeric(d["population"], errors="raise")
    assert (d["population"] >= 0).all() and (d["households"] >= 0).all(), "Valeur négative"
    assert (d["population"] >= d["households"]).all(), "Population < ménages"

    # 'X' = donnée supprimée par le HCP (profil) : on le signale, on ne le convertit pas en zéro.
    prof_x = pop.set_index("code")  # colonnes de profil non lues ici ; le drapeau vient de la feuille ménages
    m["profile_suppressed"] = m[DIST_COLS[0]].astype(str).eq("X")
    d = d.merge(m[["code", "profile_suppressed"]], on="code", how="left", validate="1:1")

    d["douar_type"] = d["type_ar"].map(TYPE_MAP)
    assert d["douar_type"].notna().all(), "Type de douar inconnu"
    d["name_norm"] = d["name_ar"].map(norm_ar)
    d["commune_norm"] = d["commune_ar"].map(norm_ar)
    d["fraction_norm"] = d["fraction_ar"].map(norm_ar)
    d["commune_code_7"] = d["code"].str[:7]
    d["fraction_code_10"] = d["code"].str[:10]
    d["reference_date"] = "2024-09-01"
    d["source_org"] = "HCP - RGPH 2024"
    d["source_file"] = args.xlsx.name

    # Noms non uniques : on les compte, on ne s'en sert jamais comme clé.
    d["name_not_unique_in_province"] = d.duplicated(["province_ar", "name_ar"], keep=False)
    dup_triplet = d.duplicated(["province_ar", "commune_norm", "fraction_norm", "name_norm"], keep=False).sum()

    cols = [
        "code", "commune_code_7", "fraction_code_10", "province_ar", "cercle_ar", "commune_ar", "fraction_ar", "name_ar",
        "name_norm", "douar_type", "households", "population", "profile_suppressed", "name_not_unique_in_province",
        "reference_date", "source_org", "source_file",
    ]
    out = d[cols].rename(columns={"code": "douar_id", "name_ar": "source_name"}).sort_values("douar_id")
    out["households"] = out["households"].astype(int)
    out["population"] = out["population"].astype(int)
    out.to_csv(args.out / "douars.csv", index=False, encoding="utf-8-sig")  # BOM pour Excel

    qa += [
        f"- **Douars {args.province or 'région TTA (toutes provinces)'}** : {len(out)} ; provinces : {out.province_ar.nunique()} ; communes (code 7 chiffres) : {out.commune_code_7.nunique()} ; "
        f"communes (noms) : {out.commune_ar.nunique()} ; fractions (code 10 chiffres) : {out.fraction_code_10.nunique()} ; "
        f"fractions (noms) : {out.groupby('commune_ar').fraction_ar.nunique().sum()}",
        f"- Population (somme) : {out.population.sum():,} ; ménages : {out.households.sum():,}".replace(",", " "),
        "- Types : " + ", ".join(f"{k} {v}" for k, v in out.douar_type.value_counts().items()),
        f"- Profil supprimé par le HCP ('X') : {int(out.profile_suppressed.sum())} douars (population/ménages restent fournis)",
        f"- Douars de moins de 30 habitants : {(out.population < 30).sum()}",
        f"- Lignes dont le nom de douar existe ailleurs dans la province : {int(out.name_not_unique_in_province.sum())} (jointure sur le code uniquement)",
        f"- Triplets (province, commune, fraction, nom normalisé) en doublon : {int(dup_triplet)}",
        "",
        "## Douars par province",
        "| Province | Douars | Communes | Population |\n|---|---|---|---|",
    ]
    qa += [f"| {k} | {len(g)} | {g.commune_code_7.nunique()} | {int(g.population.sum()):,} |".replace(",", " ")
           for k, g in out.groupby("province_ar")]

    # ------------------------------------------------------------------ 2. Distances déclarées HCP (référence)
    dist = m[["code"] + DIST_COLS].copy()
    for c in DIST_COLS:
        dist[c] = pd.to_numeric(dist[c], errors="coerce")  # 'X' -> vide (donnée supprimée), pas zéro
    dist = dist.rename(columns={"code": "douar_id"}).sort_values("douar_id")
    dist.to_csv(args.out / "hcp_declared_distances.csv", index=False, encoding="utf-8-sig")
    qa.append(f"- Distances HCP déclarées disponibles : {int(dist[DIST_COLS[0]].notna().sum())} douars (méthode du HCP non documentée dans le classeur)")

    # ------------------------------------------------------------------ 3. Contrôle croisé avec le dépôt (optionnel)
    if args.repo_douars and args.repo_douars.exists():
        r = pd.read_csv(args.repo_douars, dtype={"code": str}, encoding="utf-8-sig")
        r = r[r["code"].isin(out["douar_id"])]
        j = out.merge(r[["code", "households", "population"]], left_on="douar_id", right_on="code", how="left", suffixes=("", "_repo"))
        miss = int(j["code"].isna().sum())
        diff = int(((j.households != j.households_repo) | (j.population != j.population_repo)).sum()) - miss
        qa.append(f"- Contrôle croisé (douars.csv du dépôt) : {len(out) - miss}/{len(out)} codes retrouvés ; écarts ménages/population : {diff}")

    # ------------------------------------------------------------------ 4. Points candidats
    if args.places and args.places.exists():
        pdata = json.loads(args.places.read_text(encoding="utf-8"))
        by_code = {p[0]: p for p in pdata["places"]}
        qa.append(f"- Fichier de points : `{args.places.name}` (sha256 `{sha256(args.places)[:16]}…`) ; {len(by_code)} points au niveau national")
        rows = []
        n_other = 0
        for _, r in out.iterrows():
            p = by_code.get(r.douar_id)
            row = {
                "douar_id": r.douar_id, "source_name": r.source_name, "name_norm": r["name_norm"],
                "commune_ar": r.commune_ar, "fraction_ar": r.fraction_ar, "douar_type": r.douar_type,
                "latin_name_candidate": None, "source_gps": None, "source_place_id": None, "match_method": None,
                "latitude": np.nan, "longitude": np.nan, "match_status": "unmatched", "licence_status": None,
                "attribution": None, "confidence_note": "Aucun point candidat dans le fichier de points.",
                "review_status": "to_review", "reviewed_by": None, "reviewed_on": None,
            }
            if p:
                _, latin, src, lat, lng, pid, method = p
                if src == "other":
                    # Fichier de points acheté, hors crédits du dépôt : licence de redistribution inconnue.
                    n_other += 1
                    row.update(source_gps="other", licence_status="unverified_excluded",
                               confidence_note="Un point existe dans une source de licence non vérifiée ; exclu (ni coordonnées ni nom latin conservés).")
                else:
                    ok_name = method == "name"
                    row.update(
                        latin_name_candidate=latin, source_gps=src, source_place_id=pid, match_method=method,
                        latitude=lat, longitude=lng, match_status="probable" if ok_name else "approximate",
                        licence_status="open_attribution_required", attribution=ATTRIBUTION[src],
                        confidence_note=(
                            "Nom concordant avec un lieu de la même commune (appariement automatique, non revu)."
                            if ok_name else
                            "Appariement par proximité à des douars de la même fraction déjà placés (automatique, non revu)."
                        ),
                    )
            rows.append(row)
        mt = pd.DataFrame(rows)

        # --- QA spatiale (signaux de revue, jamais de suppression automatique)
        g = mt[mt.latitude.notna()].copy()
        g["qa_outside_rough_bbox"] = ~(g.latitude.between(*BBOX_LAT) & g.longitude.between(*BBOX_LNG))
        g["qa_shared_point"] = g.duplicated(["latitude", "longitude"], keep=False)
        import geopandas as gpd

        gdf = gpd.GeoDataFrame(g, geometry=gpd.points_from_xy(g.longitude, g.latitude), crs=CRS_GEO).to_crs(CRS_METRIC)
        gdf["fraction_code_10"] = gdf.douar_id.str[:10]
        gdf["x"], gdf["y"] = gdf.geometry.x, gdf.geometry.y
        far = {}
        for fc, grp in gdf.groupby("fraction_code_10"):
            if len(grp) < 3:
                continue
            for idx, rw in grp.iterrows():
                others = grp.drop(idx)
                dist_m = float(np.hypot(rw.x - others.x.median(), rw.y - others.y.median()))
                far[idx] = dist_m / 1000
        gdf["dist_to_fraction_median_km"] = pd.Series(far)
        gdf["qa_far_from_fraction"] = gdf["dist_to_fraction_median_km"] > FAR_FROM_FRACTION_KM
        flags = gdf[["douar_id", "dist_to_fraction_median_km", "qa_outside_rough_bbox", "qa_shared_point", "qa_far_from_fraction"]]
        mt = mt.merge(flags, on="douar_id", how="left")
        for c in ("qa_outside_rough_bbox", "qa_shared_point", "qa_far_from_fraction"):
            mt[c] = mt[c].astype("boolean")
        mt["dist_to_fraction_median_km"] = mt["dist_to_fraction_median_km"].round(2)
        mt.to_csv(args.out / "douar_matching.csv", index=False, encoding="utf-8-sig")

        # --- GeoPackage : uniquement les points utilisables, avec le contexte démographique
        keep = mt[mt.latitude.notna()].merge(out[["douar_id", "population", "households", "commune_code_7", "fraction_code_10"]], on="douar_id")
        gp = gpd.GeoDataFrame(keep, geometry=gpd.points_from_xy(keep.longitude, keep.latitude), crs=CRS_GEO)
        for c in gp.columns:
            if str(gp[c].dtype) == "boolean":
                gp[c] = gp[c].fillna(False).astype(bool)
        gp.to_file(args.out / "douars.gpkg", layer="douars", driver="GPKG")

        # --- Rapport
        tot_pop = int(out.population.sum())
        usable = mt[mt.latitude.notna()]
        pop_usable = int(out[out.douar_id.isin(usable.douar_id)].population.sum())
        qa += [
            "",
            "## Points candidats",
            f"- Douars avec un point utilisable (GeoNames/OSM) : **{len(usable)}/{len(out)}** ({100 * len(usable) / len(out):.0f} %) ; "
            f"population concernée : {pop_usable:,}/{tot_pop:,} ({100 * pop_usable / tot_pop:.0f} %)".replace(",", " "),
            f"- Points exclus car de licence non vérifiée (`other`) : {n_other}",
            f"- Douars sans aucun point : {int((mt.match_status == 'unmatched').sum()) - n_other}",
            "- Par source : " + ", ".join(f"{k} {v}" for k, v in usable.source_gps.value_counts().items()),
            "- Par méthode : " + ", ".join(f"{k} {v}" for k, v in usable.match_method.value_counts().items()),
            "- Par statut : " + ", ".join(f"{k} {v}" for k, v in mt.match_status.value_counts().items()),
            f"- Taux de correspondances dues au hasard annoncé par le dépôt (passes OSM/GeoNames) : {pdata.get('chance')} et {pdata.get('nearChance')} (à ne pas confondre avec une validation locale)",
            "",
            "## Signaux de revue (à examiner sous QGIS, rien n'est supprimé automatiquement)",
            f"- Hors emprise grossière {BBOX_LAT}/{BBOX_LNG} : {int(mt.qa_outside_rough_bbox.fillna(False).sum())}",
            f"- Points partagés par plusieurs douars : {int(mt.qa_shared_point.fillna(False).sum())}",
            f"- Éloignés de plus de {FAR_FROM_FRACTION_KM:g} km de la médiane de leur fraction : {int(mt.qa_far_from_fraction.fillna(False).sum())}",
            "",
            "## Couverture par commune (douars avec point / total)",
        ]
        cov = (
            mt.assign(has=mt.latitude.notna(), province_ar=mt.douar_id.map(out.set_index("douar_id").province_ar))
            .groupby(["province_ar", "commune_ar"]).agg(avec_point=("has", "sum"), total=("has", "size"))
            .assign(pct=lambda t: (100 * t.avec_point / t.total).round(0).astype(int)).sort_values("pct")
        )
        qa.append("| Province | Commune | Avec point | Total | % |\n|---|---|---|---|---|")
        qa += [f"| {i[0]} | {i[1]} | {int(r.avec_point)} | {int(r.total)} | {r.pct} |" for i, r in cov.iterrows()]
    else:
        qa.append("- Aucun fichier de points fourni : douar_matching.csv et douars.gpkg non générés.")

    (args.out / "qa_report.md").write_text("# Rapport qualité - mission 1 (généré)\n\n" + "\n".join(qa) + "\n", encoding="utf-8")
    print("\n".join(qa))


if __name__ == "__main__":
    main()
