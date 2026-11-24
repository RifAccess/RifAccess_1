"""Chargement PostGIS sur données SYNTHÉTIQUES, dans des schémas test_* supprimés ensuite.
Sauté si la base Docker n'est pas joignable."""
import pytest
import yaml
from sqlalchemy import text

from rifaccess.config import load_config
from rifaccess.load_postgis import engine_from_env, load
from rifaccess.pipeline import run

PREFIX = "test_"


@pytest.fixture
def engine():
    try:
        eng = engine_from_env()
        with eng.connect() as con:
            con.execute(text("SELECT PostGIS_Version()"))
    except Exception:
        pytest.skip("base PostGIS non joignable (docker compose up -d)")
    yield eng
    with eng.begin() as con:
        for s in ["staging", "core", "analytics"]:
            con.execute(text(f'DROP SCHEMA IF EXISTS "{PREFIX}{s}" CASCADE'))


def test_load_is_complete_and_rerunnable(tmp_path, engine):
    cfg = {k: v for k, v in load_config().items() if k != "_root"}
    cfg["paths"] = {k: str(tmp_path / k) for k in cfg["paths"]}
    cp = tmp_path / "config.yaml"
    cp.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    res = run(cp, seed=1)

    first = load(cp, engine, PREFIX)
    second = load(cp, engine, PREFIX)                     # réexécution : remplace, ne duplique pas
    assert first == second
    with engine.connect() as con:
        n = con.execute(text(f"SELECT count(*) FROM {PREFIX}analytics.fact_accessibility")).scalar()
        srid = con.execute(text(f"SELECT DISTINCT ST_SRID(geometry) FROM {PREFIX}core.dim_road")).scalar()
        mode = con.execute(text(f"SELECT data_mode FROM {PREFIX}analytics.run_metadata")).scalar()
    assert n == len(res["accessibility"])
    assert srid == 32630
    assert mode == "SYNTHETIQUE"
