"""Graphe routier + raccordement des points au réseau.

Hypothèse : les lignes sont « nodées » (les jonctions partagent un sommet). Sans cela,
deux routes qui se croisent sans sommet commun ne seraient pas connectées — à vérifier
sur les données OSM réelles (connectivité du graphe).
"""
import networkx as nx
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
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
        Renvoie {nœud: (distance, facility_id le plus proche)}.
        Chaque établissement devient un nœud virtuel relié à son nœud de raccordement ;
        scipy (min_only) donne la distance et la source la plus proche sans construire les chemins."""
        n, k = len(self.nodes), len(fac_ids)
        idx = {node: i for i, node in enumerate(self.nodes)}
        rows, cols, w = [], [], []
        for a, b, d in self.G.edges(data="weight"):
            rows.append(idx[a]); cols.append(idx[b]); w.append(d)
        for j, (node, off) in enumerate(zip(fac_nodes, fac_offsets)):
            # un poids nul serait lu comme « pas d'arête » par la matrice creuse
            rows.append(n + j); cols.append(idx[node]); w.append(max(float(off), 1e-9))
        mat = csr_matrix((w, (rows, cols)), shape=(n + k, n + k))
        dist, _, src = dijkstra(mat, directed=False, indices=np.arange(n, n + k),
                                min_only=True, return_predecessors=True)
        return {self.nodes[i]: (float(dist[i]), fac_ids[src[i] - n])
                for i in range(n) if np.isfinite(dist[i])}
