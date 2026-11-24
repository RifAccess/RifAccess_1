"""Échantillon d'itinéraires à vérifier à la main dans QGIS (critère d'acceptation Phase 3).

    python -m rifaccess.route_samples            # après python -m rifaccess.pipeline

Écrit data/analytics/route_samples.gpkg, couches :
  douars (points échantillonnés + raison du choix), facilities, routes (chemin réseau),
  connectors (raccordements douar/établissement -> route), straight (ligne droite).
Vérifie aussi que longueur du chemin + raccordements = network_distance_m du pipeline.
"""
import argparse

import geopandas as gpd
import networkx as nx
import pandas as pd
from shapely.geometry import LineString

from .config import load_config, resolve
from .network import RoadNetwork


def sample(fa, n, seed):
    ok = fa[fa["network_status"] == "ok"]
    picks = [ok.nlargest(n, "detour_ratio").assign(reason="détour max"),
             ok.nlargest(n, "network_distance_m").assign(reason="distance réseau max")]
    rest = ok[~ok["douar_key"].isin(pd.concat(picks)["douar_key"])]
    picks.append(rest.sample(min(n, len(rest)), random_state=seed).assign(reason="aléatoire"))
    return pd.concat(picks).drop_duplicates("douar_key")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=None)
    ap.add_argument("--service", default="school", choices=["school", "health"])
    ap.add_argument("--n", type=int, default=5, help="douars par critère (détour max, distance max, aléatoire)")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    cfg = load_config(a.config)
    core, ana = resolve(cfg, cfg["paths"]["core_dir"]), resolve(cfg, cfg["paths"]["analytics_dir"])
    W = cfg["crs_work"]

    fa = pd.read_csv(ana / "fact_accessibility.csv", dtype={"douar_key": str})
    fa = fa[fa["service_type"] == a.service]
    sel = sample(fa, a.n, a.seed)
    douars = gpd.read_file(core / "dim_douar.gpkg").to_crs(W)
    douars["douar_key"] = douars["douar_key"].astype(str)
    fac = gpd.read_file(core / "dim_facility.gpkg").to_crs(W).set_index("facility_id")
    roads = gpd.read_file(core / "dim_road.gpkg").to_crs(W)
    net = RoadNetwork(roads[roads["eligible"].astype(bool)])

    d = douars.set_index("douar_key").loc[sel["douar_key"]]
    d_nodes, d_off = net.snap(list(d.geometry))
    f_geoms = fac.loc[sel["nearest_facility_network"]].geometry
    f_nodes, f_off = net.snap(list(f_geoms))

    routes, conns, straight, checks = [], [], [], []
    for row, dg, dn, do, fg, fn, fo in zip(sel.itertuples(), d.geometry, d_nodes, d_off, f_geoms, f_nodes, f_off):
        length, path = nx.bidirectional_dijkstra(net.G, dn, fn, weight="weight")
        total = length + do + fo
        checks.append(abs(total - row.network_distance_m))
        attrs = {"douar_key": row.douar_key, "facility_id": row.nearest_facility_network, "reason": row.reason}
        routes.append({**attrs, "path_m": length, "network_distance_m": row.network_distance_m,
                       "geometry": LineString(path) if len(path) > 1 else None})
        conns.append({**attrs, "end": "douar", "length_m": do, "geometry": LineString([dg.coords[0], dn])})
        conns.append({**attrs, "end": "facility", "length_m": fo, "geometry": LineString([fn, fg.coords[0]])})
        straight.append({**attrs, "straight_distance_m": row.straight_distance_m,
                         "geometry": LineString([dg.coords[0], fac.loc[row.nearest_facility_direct].geometry.coords[0]])})

    out = ana / "route_samples.gpkg"
    out.unlink(missing_ok=True)
    keep = ["name_original", "population", "location_method", "match_status"]
    pts = d[[c for c in keep if c in d.columns] + ["geometry"]].reset_index()
    pts = pts.merge(sel[["douar_key", "reason", "straight_distance_m", "network_distance_m", "detour_ratio"]], on="douar_key")
    pts.to_file(out, layer="douars", driver="GPKG")
    fac.loc[sel["nearest_facility_network"].unique()].reset_index().to_file(out, layer="facilities", driver="GPKG")
    for name, rows in [("routes", routes), ("connectors", conns), ("straight", straight)]:
        gpd.GeoDataFrame(rows, crs=W).to_file(out, layer=name, driver="GPKG")

    print(f"{len(sel)} itinéraires ({a.service}) -> {out}")
    print(f"Écart max chemin+raccordements vs network_distance_m : {max(checks):.3f} m")
    print(sel[["douar_key", "reason", "straight_distance_m", "network_distance_m", "detour_ratio"]]
          .round(2).to_string(index=False))


if __name__ == "__main__":
    main()
