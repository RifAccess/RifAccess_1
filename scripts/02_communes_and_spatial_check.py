#!/usr/bin/env python3
"""
RifAccess - Mission 1 : limites communales + test d'appartenance point -> commune.

Prérequis : 01_build_douars.py déjà exécuté (douars.csv, douar_matching.csv dans --out).

Entrée
  --topojson  data/v1/geometry/01.topojson du dépôt zkousama/morocco-communes
              (limites OSM admin_level=8, appariées au HCP par le tag ref:MA:HCP ; licence ODbL,
               coordonnées quantifiées à ~1 m)

Sorties (dans --out)
  communes.gpkg        couche "communes" : communes rurales de la zone d'étude (WGS84)
  douar_matching.csv   mis à jour : colonnes commune_at_point et qa_point_in_declared_commune
  douars.gpkg          régénéré avec ces colonnes
  qa_report.md         section "Test d'appartenance" ajoutée (remplacée si le script est relancé)

Règle : un point hors de sa commune est un SIGNAL DE REVUE, pas une suppression automatique.
Le code commune à 9 chiffres des limites = "01" (région TTA) + les 7 premiers chiffres du code douar.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import geopandas as gpd
import pandas as pd

CRS_GEO = "EPSG:4326"
CRS_METRIC = "EPSG:32630"  # candidat du plan (§6.3) ; couvre -6° à 0° de longitude
REGION_PREFIX = "01"  # région Tanger-Tétouan-Al Hoceïma (fichier 01.topojson)
SECTION = "## Test d'appartenance point → commune"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--topojson", required=True, type=Path)
    ap.add_argument("--out", type=Path, default=Path("data/processed"))
    args = ap.parse_args()

    douars = pd.read_csv(args.out / "douars.csv", dtype={"douar_id": str, "commune_code_7": str}, encoding="utf-8-sig")
    match = pd.read_csv(args.out / "douar_matching.csv", dtype={"douar_id": str}, encoding="utf-8-sig")
    # Relu depuis le CSV, les colonnes qa_* arrivent en texte ou en objets : on les remet en booléens
    # (sinon elles sont écrites en TEXT dans le GeoPackage et les filtres QGIS "= 1" ne trouvent rien).
    for c in ("qa_outside_rough_bbox", "qa_shared_point", "qa_far_from_fraction"):
        if c in match.columns:
            match[c] = match[c].map({True: True, False: False, "True": True, "False": False}).astype("boolean")

    # ---------------------------------------------------------------- communes
    com = gpd.read_file(args.topojson, layer="communes")
    com = com.set_crs(CRS_GEO) if com.crs is None else com.to_crs(CRS_GEO)  # TopoJSON : lon/lat WGS84

    ref = (
        douars.groupby(["commune_code_7", "commune_ar"], as_index=False)
        .agg(n_douars=("douar_id", "size"), population=("population", "sum"))
    )
    ref["commune_code_9"] = REGION_PREFIX + ref["commune_code_7"]
    missing = sorted(set(ref.commune_code_9) - set(com["code"]))
    assert not missing, f"Communes sans limite : {missing}"

    sel = com.merge(ref, left_on="code", right_on="commune_code_9", how="inner", validate="1:1")
    sel = sel.rename(columns={"name": "name_osm_latin"})[
        ["commune_code_9", "commune_code_7", "commune_ar", "name_osm_latin", "n_douars", "population", "geometry"]
    ]
    sel["area_km2"] = (sel.to_crs(CRS_METRIC).area / 1e6).round(2)
    sel["source"] = "OpenStreetMap contributors (admin_level=8), ODbL, via zkousama/morocco-communes"
    assert sel.geometry.is_valid.all(), "Géométrie invalide"
    sel.to_file(args.out / "communes.gpkg", layer="communes", driver="GPKG")

    # ---------------------------------------------------------------- point -> commune
    has = match[match.latitude.notna()].copy()
    pts = gpd.GeoDataFrame(has[["douar_id"]], geometry=gpd.points_from_xy(has.longitude, has.latitude), crs=CRS_GEO)
    # Jointure sur TOUTES les communes de la région (pas seulement la zone d'étude) :
    # un point tombé dans une commune voisine est alors identifiable.
    hit = gpd.sjoin(pts, com[["code", "name", "geometry"]], how="left", predicate="within")
    hit = hit.drop_duplicates("douar_id")  # un point sur une frontière peut toucher 2 polygones
    hit = hit.rename(columns={"code": "commune_at_point_code9", "name": "commune_at_point_osm"})[
        ["douar_id", "commune_at_point_code9", "commune_at_point_osm"]
    ]

    match = match.drop(columns=[c for c in match.columns if c in ("commune_at_point_code9", "commune_at_point_osm", "qa_point_in_declared_commune")])
    match = match.merge(hit, on="douar_id", how="left")
    match["declared_commune_code9"] = REGION_PREFIX + match["douar_id"].str[:7]
    inside = match["commune_at_point_code9"] == match["declared_commune_code9"]
    match["qa_point_in_declared_commune"] = pd.Series(pd.NA, index=match.index, dtype="boolean")
    has_pt = match.latitude.notna()
    match.loc[has_pt, "qa_point_in_declared_commune"] = inside[has_pt]
    match = match.drop(columns=["declared_commune_code9"])
    match.to_csv(args.out / "douar_matching.csv", index=False, encoding="utf-8-sig")

    # ---------------------------------------------------------------- GeoPackage des points régénéré
    keep = match[match.latitude.notna()].merge(
        douars[["douar_id", "population", "households", "commune_code_7", "fraction_code_10"]], on="douar_id"
    )
    gp = gpd.GeoDataFrame(keep, geometry=gpd.points_from_xy(keep.longitude, keep.latitude), crs=CRS_GEO)
    for c in gp.columns:
        if str(gp[c].dtype) == "boolean":
            gp[c] = gp[c].fillna(False).astype(bool)
    gp.to_file(args.out / "douars.gpkg", layer="douars", driver="GPKG")

    # ---------------------------------------------------------------- rapport
    pts_total = int(has_pt.sum())
    ok = int(match.qa_point_in_declared_commune.fillna(False).sum())
    out_rows = match[has_pt & (match.qa_point_in_declared_commune == False)]  # noqa: E712
    pop = douars.set_index("douar_id")["population"]
    lines = [
        SECTION,
        f"- Limites communales : {len(sel)}/{ref.shape[0]} communes de la zone d'étude (source OSM, ODbL, coordonnées quantifiées à ~1 m)",
        f"- Points dans la commune HCP déclarée : **{ok}/{pts_total}** ({100 * ok / pts_total:.1f} %)",
        f"- Points hors de la commune déclarée : **{len(out_rows)}** (population des douars concernés : {int(pop.reindex(out_rows.douar_id).sum()):,})".replace(",", " "),
    ]
    if len(out_rows):
        by = out_rows.assign(
            dans=out_rows.commune_at_point_osm.fillna("hors de toutes les communes de la région")
        ).groupby("dans").size().sort_values(ascending=False)
        lines.append("- Où tombent-ils : " + ", ".join(f"{k} ({v})" for k, v in by.items()))
        lines += ["", "| Douar (code) | Nom | Commune déclarée | Point dans | Source | Méthode | Statut |", "|---|---|---|---|---|---|---|"]
        for _, r in out_rows.sort_values(["commune_ar", "douar_id"]).iterrows():
            lines.append(
                f"| {r.douar_id} | {r.source_name} | {r.commune_ar} | {r.commune_at_point_osm if pd.notna(r.commune_at_point_osm) else '—'} "
                f"| {r.source_gps} | {r.match_method} | {r.match_status} |"
            )
    lines.append("")

    rep = args.out / "qa_report.md"
    text = rep.read_text(encoding="utf-8") if rep.exists() else "# Rapport qualité - mission 1 (généré)\n\n"
    text = re.sub(rf"\n?{re.escape(SECTION)}.*?(?=\n## |\Z)", "", text, flags=re.S).rstrip() + "\n\n" + "\n".join(lines)
    rep.write_text(text, encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()