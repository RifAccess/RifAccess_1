"""Génération de données FICTIVES pour développer le pipeline.

Rien ici ne représente le terrain réel : positions, populations et routes sont
tirées au hasard. Les sorties ne doivent jamais être présentées comme des résultats.
Des défauts de qualité sont injectés volontairement pour exercer les contrôles.
"""
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import LineString, Point

SYN_NOTICE = "DONNÉES SYNTHÉTIQUES — aucun résultat réel"


def _jittered_grid(rng, nx, ny, spacing, jitter, origin):
    nodes = {}
    for i in range(nx):
        for j in range(ny):
            nodes[(i, j)] = (
                origin[0] + i * spacing + rng.uniform(-jitter, jitter),
                origin[1] + j * spacing + rng.uniform(-jitter, jitter),
            )
    return nodes


def generate(cfg, out_dir, seed=42, n_douars=60):
    """Écrit douars.csv, roads.gpkg, facilities.gpkg dans out_dir (EPSG:4326)."""
    rng = np.random.default_rng(seed)
    crs_w, crs_g = cfg["crs_work"], cfg["crs_geo"]

    lon0, lat0, lon1, lat1 = cfg["study_bbox"]
    center = gpd.GeoSeries([Point((lon0 + lon1) / 2, (lat0 + lat1) / 2)], crs=crs_g).to_crs(crs_w).iloc[0]
    nx_, ny_, spacing = 7, 6, 6000.0
    origin = (center.x - (nx_ - 1) * spacing / 2, center.y - (ny_ - 1) * spacing / 2)
    nodes = _jittered_grid(rng, nx_, ny_, spacing, 1200.0, origin)

    # arêtes de grille ; on retire ~25 % en gardant un arbre couvrant => réseau connexe
    edges = [((i, j), (i + 1, j)) for i in range(nx_ - 1) for j in range(ny_)]
    edges += [((i, j), (i, j + 1)) for i in range(nx_) for j in range(ny_ - 1)]
    rng.shuffle(edges)
    parent = {k: k for k in nodes}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    kept = []
    for a, b in edges:
        if find(a) != find(b):
            parent[find(a)] = find(b)
            kept.append((a, b))
        elif rng.random() > 0.35:
            kept.append((a, b))

    classes = ["primary", "secondary", "tertiary", "unclassified", "track"]
    probs = [0.1, 0.2, 0.25, 0.25, 0.2]
    road_rows = []
    for a, b in kept:
        pa, pb = np.array(nodes[a]), np.array(nodes[b])
        mid = (pa + pb) / 2 + rng.normal(0, 400, 2)   # un coude pour le réalisme
        road_rows.append({"highway": rng.choice(classes, p=probs),
                          "geometry": LineString([tuple(pa), tuple(mid), tuple(pb)])})
    roads = gpd.GeoDataFrame(road_rows, crs=crs_w)
    minx, miny, maxx, maxy = roads.total_bounds

    # douars : points aléatoires, plus ou moins loin des routes
    xs = rng.uniform(minx - 1500, maxx + 1500, n_douars)
    ys = rng.uniform(miny - 1500, maxy + 1500, n_douars)
    douars = gpd.GeoDataFrame(
        {"douar_id": [f"SYN-D{idx:03d}" for idx in range(n_douars)],
         "name": [f"Douar fictif {idx}" for idx in range(n_douars)],
         "population": rng.integers(40, 900, n_douars).astype("float"),
         "geometry": [Point(x, y) for x, y in zip(xs, ys)]}, crs=crs_w).to_crs(crs_g)
    d = pd.DataFrame({"douar_id": douars.douar_id, "name": douars.name,
                      "population": douars.population,
                      "lon": douars.geometry.x, "lat": douars.geometry.y})
    # un douar volontairement isolé (hors tolérance de raccordement)
    d.loc[3, ["lon", "lat"]] = gpd.GeoSeries([Point(minx - 9000, miny - 9000)], crs=crs_w).to_crs(crs_g).iloc[0].coords[0]

    # défauts injectés (pour tester les contrôles qualité)
    d.loc[5, ["lon", "lat"]] = np.nan                 # coordonnées manquantes
    d.loc[8, "population"] = np.nan                   # population manquante
    d = pd.concat([d, d.iloc[[10]]], ignore_index=True)  # identifiant dupliqué

    # établissements : proches de nœuds du réseau, avec un petit décalage
    node_list = list(nodes.values())
    pick = rng.choice(len(node_list), size=12, replace=False)
    fac_rows = []
    for k, idx in enumerate(pick):
        x, y = node_list[idx]
        ftype = "school" if k < 8 else "health"
        fac_rows.append({"facility_id": f"SYN-F{k:02d}", "facility_type": ftype,
                         "name": f"{ftype} fictif {k}",
                         "geometry": Point(x + rng.normal(0, 150), y + rng.normal(0, 150))})
    facilities = gpd.GeoDataFrame(fac_rows, crs=crs_w)

    from pathlib import Path
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    d.to_csv(out / "douars.csv", index=False)
    roads.to_crs(crs_g).to_file(out / "roads.gpkg", driver="GPKG")
    facilities.to_crs(crs_g).to_file(out / "facilities.gpkg", driver="GPKG")
    return {"douars": out / "douars.csv", "roads": out / "roads.gpkg", "facilities": out / "facilities.gpkg"}
