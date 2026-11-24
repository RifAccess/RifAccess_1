"""Charge les sorties du pipeline dans PostGIS (schémas staging, core, analytics).

    python -m rifaccess.pipeline        # produit data/staging, data/core, data/analytics
    python -m rifaccess.load_postgis    # les copie dans la base Docker (identifiants : .env)

Chaque table est remplacée à chaque chargement : relancer ne duplique pas de lignes.
"""
import json
import os

import geopandas as gpd
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

from .config import ROOT, load_config, resolve

CORE_LAYERS = ["dim_douar", "dim_facility", "dim_road"]
ANALYTICS_CSV = ["fact_accessibility", "fact_distance_to_road", "fact_rai_proxy",
                 "fact_exposed_population", "quality_report"]


def read_env(path=ROOT / ".env"):
    env = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    env.update({k: v for k, v in os.environ.items() if k.startswith("POSTGRES_")})
    return env


def engine_from_env(env=None):
    e = env or read_env()
    return create_engine(URL.create("postgresql+psycopg", username=e["POSTGRES_USER"],
                                    password=e["POSTGRES_PASSWORD"], host="127.0.0.1",  # = port publié par docker-compose ; « localhost » tente d'abord ::1 sous Windows
                                    port=int(e.get("POSTGRES_PORT", 5432)), database=e["POSTGRES_DB"]),
                         connect_args={"connect_timeout": 5})   # base locale : échouer vite si Docker est arrêté


def load(config_path=None, engine=None, schema_prefix=""):
    """Renvoie {schéma.table: nombre de lignes chargées}."""
    cfg = load_config(config_path)
    engine = engine or engine_from_env()
    d = {k: resolve(cfg, cfg["paths"][k]) for k in ["staging_dir", "core_dir", "analytics_dir"]}
    sch = {s: schema_prefix + s for s in ["staging", "core", "analytics"]}
    with engine.begin() as con:
        for s in sch.values():
            con.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{s}"'))

    loaded = {}
    stg = pd.read_csv(d["staging_dir"] / "stg_douars.csv", dtype={"douar_id": str})
    stg.to_sql("stg_douars", engine, schema=sch["staging"], if_exists="replace", index=False)
    loaded[f"{sch['staging']}.stg_douars"] = len(stg)

    for name in CORE_LAYERS:
        g = gpd.read_file(d["core_dir"] / f"{name}.gpkg")
        g.to_postgis(name, engine, schema=sch["core"], if_exists="replace", index=False)
        loaded[f"{sch['core']}.{name}"] = len(g)

    a = d["analytics_dir"]
    for name in ANALYTICS_CSV:
        df = pd.read_csv(a / f"{name}.csv", dtype={"douar_key": str})
        df.to_sql(name, engine, schema=sch["analytics"], if_exists="replace", index=False)
        loaded[f"{sch['analytics']}.{name}"] = len(df)
    meta = json.loads((a / "run_metadata.json").read_text(encoding="utf-8"))
    pd.DataFrame([{"data_mode": meta.get("data_mode"), "run_at_utc": meta.get("run_at_utc"),
                   "metadata": json.dumps(meta, ensure_ascii=False)}]).to_sql(
        "run_metadata", engine, schema=sch["analytics"], if_exists="replace", index=False)
    loaded[f"{sch['analytics']}.run_metadata"] = 1
    return loaded


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=None)
    for table, n in load(ap.parse_args().config).items():
        print(f"{table}: {n} lignes")
