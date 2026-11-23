"""Adaptateur Mission 1 -> pipeline, testé sur des fichiers FICTIFS au format de scripts/01."""
import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
import yaml
from shapely.geometry import box

from rifaccess import ingest, synthetic
from rifaccess.config import load_config
from rifaccess.pipeline import run

# codes à 13 chiffres, dont un avec zéro de tête (doit rester du texte)
IDS = ["0110101010001", "1110101010002", "1110101010003", "1110101010004", "1110101010005"]


def _write_fake_mission1(d):
    douars = pd.DataFrame({
        "douar_id": IDS,
        "commune_code_7": [110101] * 5,
        "source_name": ["دوار ألف", "دوار باء", "دوار جيم", "دوار دال", "دوار ألف"],
        "name_norm": ["دوار الف", "دوار باء", "دوار جيم", "دوار دال", "دوار الف"],
        "households": [50, 30, 20, 10, 40],
        "population": [300, 180, 120, 60, 240],
        "profile_suppressed": [False, False, True, False, False],
    })
    matching = pd.DataFrame({
        "douar_id": IDS,
        "latitude": [35.15, 35.16, 35.14, np.nan, 35.17],
        "longitude": [-5.25, -5.24, -5.26, np.nan, -5.23],
        "match_status": ["probable", "approximate", "probable", "unmatched", "probable"],
        "match_method": ["name", "near", "name", None, "name"],
        "licence_status": ["open_attribution_required"] * 3 + [None, "open_attribution_required"],
        "qa_shared_point": [False, False, True, None, False],
    })
    douars.to_csv(d / "douars.csv", index=False, encoding="utf-8-sig")
    matching.to_csv(d / "douar_matching.csv", index=False, encoding="utf-8-sig")
    return d / "douars.csv", d / "douar_matching.csv"


def test_adapter_joins_on_code_and_keeps_text_ids(tmp_path):
    dp, mp = _write_fake_mission1(tmp_path)
    out = ingest.read_douars_mission1(dp, mp, ["probable", "approximate"])
    assert list(out["douar_id"]) == IDS                       # zéro de tête conservé
    assert len(out) == 5                                      # aucune ligne supprimée
    assert out.loc[0, "name"] == "دوار ألف"                   # nom d'origine conservé
    # population utilisée telle quelle, même si le profil HCP est supprimé
    assert out.loc[2, "population"] == 120


def test_unaccepted_status_gets_no_coordinates(tmp_path):
    dp, mp = _write_fake_mission1(tmp_path)
    out = ingest.read_douars_mission1(dp, mp, ["probable"]).set_index("douar_id")
    assert out.loc[IDS[1], ["lon", "lat"]].isna().all()       # approximate refusé -> pas de point
    assert out.loc[IDS[1], "location_method"] == "none"
    assert out.loc[IDS[3], ["lon", "lat"]].isna().all()       # unmatched -> pas de point, jamais de centroïde
    assert out.loc[IDS[0], "location_method"] == "mission1_name"


def test_arabic_names_survive_staging(tmp_path):
    dp, mp = _write_fake_mission1(tmp_path)
    cfg = load_config()
    st = ingest.stage_douars(ingest.read_douars_mission1(dp, mp, ["probable"]), cfg)
    assert (st["name_normalized"].str.len() > 0).all()        # pas vidé par la normalisation ASCII


def test_duplicate_matching_rows_rejected(tmp_path):
    dp, mp = _write_fake_mission1(tmp_path)
    m = pd.read_csv(mp, dtype={"douar_id": str})
    pd.concat([m, m.iloc[[0]]]).to_csv(mp, index=False)
    with pytest.raises(ValueError, match="plusieurs lignes"):
        ingest.read_douars_mission1(dp, mp, ["probable"])


def test_real_mode_end_to_end_with_mission1(tmp_path):
    """Mode real complet : douars fictifs au format Mission 1, routes/établissements synthétiques."""
    cfg = load_config()
    _write_fake_mission1(tmp_path)
    synthetic.generate(cfg, tmp_path / "osm", seed=3)
    # emprise polygonale fictive qui laisse IDS[4] (-5.23, 35.17) dehors
    gpd.GeoDataFrame(geometry=[box(-5.30, 35.10, -5.235, 35.165)], crs="EPSG:4326").to_file(
        tmp_path / "area.gpkg", driver="GPKG")
    cfg_real = {k: v for k, v in cfg.items() if k != "_root"}
    cfg_real["data_mode"] = "real"
    cfg_real["paths"] = {k: f"out/{k}" for k in cfg["paths"]}
    cfg_real["real"] = {"study_area": "area.gpkg", "douars_source": "mission1",
                        "mission1": {"douars_csv": "douars.csv", "matching_csv": "douar_matching.csv",
                                     "accepted_match_status": ["probable", "approximate"]},
                        "roads": "osm/roads.gpkg", "facilities": "osm/facilities.gpkg"}
    cp = tmp_path / "config.yaml"
    cp.write_text(yaml.safe_dump(cfg_real, allow_unicode=True), encoding="utf-8")

    res = run(cp)
    assert res["meta"]["data_mode"] == "REEL"
    assert res["meta"]["accepted_match_status"] == ["probable", "approximate"]
    keys = set(res["accessibility"]["douar_key"])
    assert IDS[3] not in keys                                  # unmatched : aucune distance
    assert IDS[4] not in keys                                  # hors emprise : signalé, pas analysé
    assert {IDS[0], IDS[1], IDS[2]} <= keys
    q = res["quality"].set_index("check")
    assert q.loc["statut de localisation (Mission 1)", "n_issues"] == 1
    assert q.loc["dans l'emprise d'étude", "n_issues"] == 1
    assert len(res["staged"]) == 5                             # aucune ligne supprimée en staging
    assert (tmp_path / "out" / "core_dir" / "dim_douar.gpkg").exists()
