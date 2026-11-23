"""Graphe routier + raccordement des points au réseau.

Hypothèse : les lignes sont « nodées » (les jonctions partagent un sommet). Sans cela,
deux routes qui se croisent sans sommet commun ne seraient pas connectées — à vérifier
sur les données OSM réelles (connectivité du graphe).
"""
import networkx as nx
import numpy as np
from scipy.spatial import cKDTree


class RoadNetwork:
    def __init__(self, roads, precision=2):
        self.G = nx.Graph()
        self._key = lambda x, y: (round(x, precision), round(y, precision))
        for geom in roads.geometry:
            coords = list(geom.coords)
            for (x0, y0), (x1, y1) in zip(coords[:-1], coords[1:]):
                a, b = self._key(x0, y0), self._key(x1, y1)
                if a == b:
                    continue
                w = float(np.hypot(x1 - x0, y1 - y0))
                if self.G.has_edge(a, b):
                    w = min(w, self.G[a][b]["weight"])
                self.G.add_edge(a, b, weight=w)
        self.nodes = list(self.G.nodes)
        self._tree = cKDTree(np.array(self.nodes)) if self.nodes else None

    def snap(self, points):
        """Renvoie (nœud, distance de raccordement en m) pour chaque point."""
        xy = np.array([(p.x, p.y) for p in points])
        dist, idx = self._tree.query(xy)
        return [self.nodes[i] for i in idx], dist

    def n_components(self):
        return nx.number_connected_components(self.G)

    def distances_to_nearest(self, fac_nodes, fac_offsets, fac_ids):
        """Dijkstra multi-sources avec décalage de raccordement par établissement.
        Renvoie {nœud: (distance, facility_id le plus proche)}."""
        H = self.G.copy()
        src = "__SRC__"
        for node, off, fid in zip(fac_nodes, fac_offsets, fac_ids):
            vf = ("__F__", fid)
            H.add_edge(vf, node, weight=float(off))
            H.add_edge(src, vf, weight=0.0)
        dist, paths = nx.single_source_dijkstra(H, src, weight="weight")
        return {n: (d, paths[n][1][1]) for n, d in dist.items()
                if not (isinstance(n, tuple) and n and n[0] == "__F__") and n != src}
