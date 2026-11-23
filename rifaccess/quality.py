"""Contrôles qualité minimum (cf. documentation §10). Les anomalies sont signalées, pas supprimées."""
import pandas as pd


def _row(check, n_issues, detail=""):
    return {"check": check, "status": "OK" if n_issues == 0 else "A_EXAMINER",
            "n_issues": int(n_issues), "detail": detail}


def run_checks(dim_douar, dim_facility, dim_road):
    rows = []
    rows.append(_row("douar_id non nul", dim_douar["douar_id"].isna().sum()))
    n_dup = dim_douar["dup_id"].sum()
    rows.append(_row("douar_id unique", n_dup,
                     f"lignes concernées : {list(dim_douar.loc[dim_douar.dup_id, 'douar_id'].unique())}" if n_dup else ""))
    rows.append(_row("population renseignée", dim_douar["pop_missing"].sum(), "signalée, non convertie en 0"))
    rows.append(_row("population >= 0", dim_douar["pop_negative"].fillna(False).sum()))
    rows.append(_row("coordonnées présentes", (~dim_douar["has_location"]).sum(),
                     "pas de remplacement par un centroïde de commune"))
    if "match_status" in dim_douar.columns:
        counts = dim_douar["match_status"].value_counts(dropna=False).to_dict()
        rows.append(_row("statut de localisation (Mission 1)", (~dim_douar["has_location"]).sum(),
                         f"répartition : {counts} ; seuls les statuts acceptés dans config.yaml reçoivent un point"))
    rows.append(_row("dans l'emprise d'étude", (dim_douar["has_location"] & ~dim_douar["in_study_area"]).sum(),
                     "signalé pour revue (CRS, appariement ou limite ?), pas supprimé"))
    valid = dim_douar.geometry.dropna().is_valid
    rows.append(_row("géométries douars valides", (~valid).sum()))
    rows.append(_row("type d'établissement connu", (dim_facility["facility_type"] == "unknown").sum()))
    rows.append(_row("routes linéaires valides",
                     (~dim_road.geometry.is_valid | (dim_road.geometry.geom_type != "LineString")).sum()))
    rows.append(_row("douars analysables", (~dim_douar["analysable"]).sum(),
                     f"{int(dim_douar['analysable'].sum())} analysables sur {len(dim_douar)}"))
    return pd.DataFrame(rows)
