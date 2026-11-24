import numpy as np
import pandas as pd
import geopandas as gpd
import pytest
import yaml
from shapely.geometry import LineString, Point

from rifaccess.config import load_config
from rifaccess.network import RoadNetwork
from rifaccess.pipeline import run


@pytest.fixture
def make_config(tmp_path):
    """Config synthétique dont les sorties vont dans tmp_path (jamais dans data/)."""
    def _make(**overrides):
        cfg = {k: v for k, v in load_config().items() if k != "_root"}
        cfg.update(data_mode="synthetic", paths={k: str(tmp_path / k) for k in cfg["paths"]}, **overrides)
        cp = tmp_path / "config.yaml"
        cp.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
        return cp
    return _make


def test_network_known_answer():
    """Route en L : (0,0)->(1000,0)->(1000,500). Établissement à (1000,500), douar à (0,10)."""
    roads = gpd.GeoDataFrame(geometry=[LineString([(0, 0), (1000, 0), (1000, 500)])], crs="EPSG:32630")
    net = RoadNetwork(roads)
    (fnode,), (foff,) = net.snap([Point(1000, 500)])
    (dnode,), (doff,) = net.snap([Point(0, 10)])
    res = net.distances_to_nearest([fnode], [foff], ["F1"])
    total = res[dnode][0] + doff
    assert abs(total - 1510.0) < 1e-6          # 10 m d'accès + 1000 + 500
    assert res[dnode][1] == "F1"


def test_pipeline_end_to_end_synthetic(make_config):
    res = run(make_config(), seed=1)
    fa = res["accessibility"]
    assert res["meta"]["data_mode"] == "SYNTHETIQUE"
    # le réseau ne peut jamais être plus court que la ligne droite
    ok = fa.dropna(subset=["network_distance_m", "detour_ratio"])
    assert len(ok) > 0
    assert (ok["detour_ratio"] >= 1 - 1e-9).all()
    # RAI Proxy croissant avec le seuil, borné à [0, 100]
    rai = res["rai"].sort_values("threshold_m")["rai_proxy_pct"].to_numpy()
    assert (np.diff(rai) >= -1e-9).all() and rai.min() >= 0 and rai.max() <= 100


def test_defects_are_flagged_not_hidden(make_config):
    q = run(make_config(), seed=1)["quality"].set_index("check")
    assert q.loc["douar_id unique", "n_issues"] == 2             # doublon injecté
    assert q.loc["coordonnées présentes", "n_issues"] == 1       # coordonnées manquantes injectées
    assert q.loc["population renseignée", "n_issues"] == 1       # population nulle injectée


def test_missing_location_never_imputed(make_config):
    fa = run(make_config(), seed=1)["accessibility"]
    # le douar SYN-D005 n'a pas de coordonnées : il ne doit avoir aucune distance
    assert "SYN-D005" not in set(fa["douar_key"])


def test_isolated_douar_flagged_not_dropped(make_config):
    fa = run(make_config(), seed=1)["accessibility"]
    row = fa[(fa.douar_key == "SYN-D003") & (fa.service_type == "school")].iloc[0]
    assert row.network_status == "no_road_within_tolerance"
    assert np.isnan(row.network_distance_m)


def test_rerun_is_deterministic(make_config):
    a = run(make_config(), seed=7)["accessibility"].sort_values(["douar_key", "service_type"]).reset_index(drop=True)
    b = run(make_config(), seed=7)["accessibility"].sort_values(["douar_key", "service_type"]).reset_index(drop=True)
    pd.testing.assert_frame_equal(a, b)


def test_no_detour_ratio_below_threshold(make_config):
    """Sous detour_min_straight_m : pas de ratio, mais l'écart en mètres reste fourni."""
    fa = run(make_config(detour_min_straight_m=3000), seed=1)["accessibility"].dropna(subset=["network_distance_m"])
    short, long_ = fa[fa["straight_distance_m"] < 3000], fa[fa["straight_distance_m"] >= 3000]
    assert len(short) > 0 and len(long_) > 0
    assert short["detour_ratio"].isna().all() and short["gap_m"].notna().all()
    assert long_["detour_ratio"].notna().all()
