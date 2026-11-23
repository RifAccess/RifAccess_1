"""Distances directe / réseau, écart et ratio de détour (cf. documentation §5.2-5.4)."""
import numpy as np
import pandas as pd
import geopandas as gpd
from .network import RoadNetwork

EPS_DIRECT_M = 1.0  # en dessous, le ratio de détour est indéfini


def _min_distance_and_id(points, targets, id_col):
    j = gpd.sjoin_nearest(points[["douar_key", "geometry"]], targets[[id_col, "geometry"]],
                          how="left", distance_col="d")
    j = j.drop_duplicates("douar_key")
    return j.set_index("douar_key")["d"], j.set_index("douar_key")[id_col]


def compute_accessibility(dim_douar, dim_facility, dim_road, cfg):
    douars = dim_douar[dim_douar["analysable"]].copy()
    roads_ok = dim_road[dim_road["eligible"]]
    tol = cfg["snap_tolerance_m"]
    net = RoadNetwork(roads_ok)
    d_nodes, d_off = net.snap(list(douars.geometry))
    douars["snap_node"], douars["snap_off"] = d_nodes, d_off

    out = []
    for service in ["school", "health"]:
        fac = dim_facility[dim_facility["facility_type"] == service].reset_index(drop=True)
        if fac.empty:
            continue
        direct, nearest_direct = _min_distance_and_id(douars, fac, "facility_id")
        f_nodes, f_off = net.snap(list(fac.geometry))
        ok = f_off <= tol
        reach = net.distances_to_nearest([n for n, k in zip(f_nodes, ok) if k],
                                         [o for o, k in zip(f_off, ok) if k],
                                         [i for i, k in zip(fac["facility_id"], ok) if k])
        for row in douars.itertuples():
            rec = {"douar_key": row.douar_key, "service_type": service,
                   "straight_distance_m": direct.get(row.douar_key), "network_distance_m": np.nan,
                   "nearest_facility_direct": nearest_direct.get(row.douar_key),
                   "nearest_facility_network": None, "network_status": "ok"}
            if row.snap_off > tol:
                rec["network_status"] = "no_road_within_tolerance"
            elif row.snap_node not in reach:
                rec["network_status"] = "unreachable"
            else:
                d, fid = reach[row.snap_node]
                rec["network_distance_m"] = d + row.snap_off
                rec["nearest_facility_network"] = fid
            out.append(rec)

    fa = pd.DataFrame(out)
    fa["gap_m"] = fa["network_distance_m"] - fa["straight_distance_m"]
    fa["detour_ratio"] = np.where(fa["straight_distance_m"] > EPS_DIRECT_M,
                                  fa["network_distance_m"] / fa["straight_distance_m"], np.nan)
    # distance directe à la route éligible la plus proche (pour le RAI Proxy)
    dist_road, _ = _min_distance_and_id(douars.assign(), roads_ok.reset_index().rename(columns={"index": "road_id"}), "road_id")
    return fa, dist_road.rename("distance_to_road_m").reset_index(), net
