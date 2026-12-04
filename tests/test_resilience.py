"""Moteur de résilience : cohérence avec le pipeline et cas à réponse connue (données FICTIVES)."""
import geopandas as gpd
import numpy as np
import pandas as pd
import yaml
from shapely.geometry import LineString, Point

from rifaccess.config import load_config
from rifaccess.pipeline import run
from rifaccess.resilience import ResilienceEngine

CRS = "EPSG:32630"


def _loop():
    """Douar en (0,0), école en (1000,0). Route directe (1000 m) + détour par (500,500) (2·707,1 m)."""
    roads = gpd.GeoDataFrame({"highway": ["primary", "track", "track"]}, geometry=[
        LineString([(0, 0), (1000, 0)]), LineString([(0, 0), (500, 500)]), LineString([(500, 500), (1000, 0)])], crs=CRS)
    douars = gpd.GeoDataFrame({"douar_key": ["D1"], "population": [100]}, geometry=[Point(0, 0)], crs=CRS)
    fac = gpd.GeoDataFrame({"facility_id": ["S1", "H1"], "facility_type": ["school", "health"]},
                           geometry=[Point(1000, 0), Point(1000, 0)], crs=CRS)
    return ResilienceEngine(roads, douars, fac, snap_tolerance_m=3000)


def test_closing_direct_road_uses_detour():
    eng = _loop()
    assert abs(eng.baseline["school"]["dist_m"][0] - 1000) < 1e-6
    rep = eng.close([0])                                    # fermeture de la route directe
    assert abs(rep["school"]["new"]["dist_m"][0] - 2 * np.hypot(500, 500)) < 1e-6
    assert rep["school"]["longer"][0] and not rep["school"]["lost"][0]
    path = eng.path(rep["school"]["new"], 0)
    assert len(path) == 3                                   # douar -> (500,500) -> école


def test_surface_matches_douar_rule():
    """Un point placé sur le douar donne la même distance que le douar ; au-delà de la tolérance : NaN."""
    eng = _loop()
    v = eng.surface("school", np.array([0.0, 900.0, 50_000.0]), np.array([0.0, 0.0, 50_000.0]))
    assert abs(v[0] - eng.baseline["school"]["dist_m"][0]) < 1e-6
    assert abs(v[1] - 100) < 1e-6          # sommet le plus proche = école (1000,0), à 100 m
    assert np.isnan(v[2])


def test_closing_everything_disconnects():
    rep = _loop().close([0, 1, 2])
    assert rep["health"]["lost"][0]
    assert np.isnan(rep["health"]["new"]["dist_m"][0])


def test_baseline_matches_pipeline(tmp_path):
    """Sans fermeture, le moteur retrouve exactement les distances réseau du pipeline (synthétique)."""
    cfg = {k: v for k, v in load_config().items() if k != "_root"}
    cfg.update(data_mode="synthetic", paths={k: str(tmp_path / k) for k in cfg["paths"]})
    cp = tmp_path / "config.yaml"
    cp.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    res = run(cp, seed=1)
    core = tmp_path / "core_dir"
    dd = gpd.read_file(core / "dim_douar.gpkg")
    dd = dd[dd["analysable"].astype(bool)]
    roads = gpd.read_file(core / "dim_road.gpkg")
    roads = roads[roads["eligible"].astype(bool)]
    eng = ResilienceEngine(roads, dd, gpd.read_file(core / "dim_facility.gpkg"), cfg["snap_tolerance_m"])
    fa = res["accessibility"]
    for t in ("school", "health"):
        ref = fa[fa.service_type == t].set_index("douar_key").reindex(dd["douar_key"])
        got = pd.Series(eng.baseline[t]["dist_m"], index=dd["douar_key"])
        np.testing.assert_allclose(got.values, ref["network_distance_m"].values, rtol=0, atol=1e-6, equal_nan=True)
        assert list(eng.baseline[t]["status"]) == list(ref["network_status"])

def test_proposed_link_crosses_threshold_without_changing_baseline():
    roads = gpd.GeoDataFrame(geometry=[LineString([(0, 0), (500, 500), (1000, 0)])], crs=CRS)
    douars = gpd.GeoDataFrame({"douar_key": ["D"], "population": [80]}, geometry=[Point(0, 0)], crs=CRS)
    facilities = gpd.GeoDataFrame({"facility_id": ["S", "H"], "facility_type": ["school", "health"]},
                                  geometry=[Point(1000, 0), Point(0, 0)], crs=CRS)
    eng = ResilienceEngine(roads, douars, facilities, 100)
    ends = [(0, 2), (1000, 0)]
    report = eng.propose_link(ends, "school", 1000)
    assert report["crossed"] == report["shorter"] == {"douars": 1, "population": 80}
    np.testing.assert_allclose(report["changes"][0]["after_m"], 1000, rtol=0, atol=1e-7)
    assert report["snap_offsets_m"] == [2, 0]
    assert eng.propose_link(ends, "health", 1000)["changes"] == []
    assert eng.baseline["school"]["dist_m"][0] > 1400
    for invalid in [[(0, 0), (1, 0)], [(10000, 0), (0, 0)]]:
        with np.testing.assert_raises(ValueError):
            eng.propose_link(invalid, "school", 1000)
