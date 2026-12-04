"""Résilience du réseau : fermeture simulée d'un ou plusieurs tronçons et recalcul des distances réseau.

Même graphe et mêmes règles que le pipeline (rifaccess.network / accessibility) : sommets arrondis
(précision 2 en EPSG:32630), poids = longueur, raccordement au sommet le plus proche avec tolérance,
plus court chemin multi-sources vers l'établissement le plus proche. Chaque arête garde l'indice du
tronçon qui la porte, ce qui permet de retirer un tronçon sans reconstruire le graphe.

Il s'agit d'une simulation de vulnérabilité du réseau, pas d'une prédiction d'événement.
"""
import numpy as np
import shapely
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree


class ResilienceEngine:
    def __init__(self, roads, douars, facilities, snap_tolerance_m, precision=2):
        """roads : GeoDataFrame (CRS métrique) des routes éligibles, index = identifiant du tronçon ;
        douars : GeoDataFrame avec douar_key, population ; facilities : avec facility_id, facility_type."""
        self.segment_ids = list(roads.index)
        parts = roads.geometry.reset_index(drop=True).explode(index_parts=False)   # une ligne par partie
        xy, part = shapely.get_coordinates(parts.values, return_index=True)
        seg_of_part = parts.index.to_numpy()                                   # partie -> indice du tronçon
        nodes, inv = np.unique(np.round(xy, precision), axis=0, return_inverse=True)
        inv = inv.ravel()
        same = part[1:] == part[:-1]                                           # sommets consécutifs d'une même ligne
        ia, ib = inv[:-1][same], inv[1:][same]
        w = np.hypot(*(xy[1:][same] - xy[:-1][same]).T)
        s = seg_of_part[part[:-1][same]]
        keep = ia != ib
        self.node_xy = nodes
        self.a, self.b = np.minimum(ia, ib)[keep], np.maximum(ia, ib)[keep]
        self.w, self.seg = w[keep], s[keep]
        self.n = len(self.node_xy)
        self.tol = snap_tolerance_m
        self._tree = cKDTree(self.node_xy)

        self.douar_keys = list(douars["douar_key"])
        self.population = np.asarray(douars["population"], dtype=float)
        self.d_off, self.d_node = self._tree.query(np.c_[douars.geometry.x, douars.geometry.y])
        self.fac = {}
        for t in ("school", "health"):
            f = facilities[facilities["facility_type"] == t]
            off, node = self._tree.query(np.c_[f.geometry.x, f.geometry.y])
            ok = off <= self.tol
            self.fac[t] = (node[ok], off[ok], np.asarray(f["facility_id"])[ok])
        self.baseline = {t: self.distances(t) for t in self.fac}

    def _matrix(self, closed=(), link=None):
        keep = ~np.isin(self.seg, list(closed)) if len(closed) else np.ones(len(self.seg), bool)
        a, b, w = self.a[keep], self.b[keep], self.w[keep]
        if link is not None:
            start, end, length = link
            a, b, w = np.r_[a, min(start, end)], np.r_[b, max(start, end)], np.r_[w, length]
        if len(a) == 0:
            return a, b, w
        order = np.lexsort((w, b, a))                     # plusieurs tronçons sur la même arête : garder le plus court
        a, b, w = a[order], b[order], w[order]
        first = np.r_[True, (a[1:] != a[:-1]) | (b[1:] != b[:-1])]
        return a[first], b[first], w[first]

    def distances(self, service, closed=(), link=None):
        """Renvoie dict : dist_m (NaN si pas de distance), facility (id), status, pred, src, base_offset."""
        a, b, w = self._matrix(closed, link)
        nodes, offs, ids = self.fac[service]
        k = len(nodes)
        rows = np.r_[a, np.arange(self.n, self.n + k)]
        cols = np.r_[b, nodes]
        vals = np.r_[w, np.maximum(offs, 1e-9)]           # un poids nul serait lu comme « pas d'arête »
        mat = csr_matrix((vals, (rows, cols)), shape=(self.n + k, self.n + k))
        dist, pred, src = dijkstra(mat, directed=False, indices=np.arange(self.n, self.n + k),
                                   min_only=True, return_predecessors=True)
        dn = dist[self.d_node]
        out = dn + self.d_off
        status = np.where(self.d_off > self.tol, "no_road_within_tolerance", np.where(np.isfinite(dn), "ok", "unreachable"))
        out = np.where(status == "ok", out, np.nan)
        fac = np.where(status == "ok", ids[np.clip(src[self.d_node] - self.n, 0, k - 1)], None)
        return {"dist_m": out, "facility": fac, "status": status, "pred": pred, "n_nodes": self.n,
                "node_dist_m": dist[:self.n]}           # distance réseau de chaque sommet (surface d'accessibilité)

    def surface(self, service, x, y):
        """Distance réseau estimée depuis des points quelconques (CRS métrique) : raccordement au sommet le plus
        proche + distance réseau de ce sommet, comme pour un douar. NaN au-delà de la tolérance ou si non relié."""
        off, node = self._tree.query(np.c_[x, y])
        d = self.baseline[service]["node_dist_m"][node] + off
        return np.where((off <= self.tol) & np.isfinite(d), d, np.nan)

    def path(self, result, douar_index):
        """Coordonnées (CRS métrique) du chemin réseau d'un douar vers son établissement le plus proche."""
        pred, node = result["pred"], self.d_node[douar_index]
        pts = []
        while 0 <= node < self.n:
            pts.append(self.node_xy[node])
            node = pred[node]
        return np.array(pts)

    def propose_link(self, endpoints, service, threshold_m):
        """Ajoute une liaison droite entre deux sommets pour ce calcul uniquement."""
        offsets, nodes = self._tree.query(endpoints)
        if any(offsets > self.tol):
            raise ValueError("Une extrémité est trop éloignée du réseau éligible. Rapprochez-la d’une route.")
        if nodes[0] == nodes[1]:
            raise ValueError("Les deux points correspondent au même sommet routier.")
        xy = self.node_xy[nodes]
        length = float(np.linalg.norm(xy[1] - xy[0]))
        before = self.baseline[service]["dist_m"]
        after = self.distances(service, link=(*nodes, length))["dist_m"]
        shorter = np.isfinite(before) & (after < before - 1e-6)
        connected = ~np.isfinite(before) & np.isfinite(after)
        # Les raccordements virtuels de longueur nulle portent un poids de 1e-9 m.
        inclusive_limit = threshold_m + 1e-7
        within_before = before <= inclusive_limit
        within_after = after <= inclusive_limit
        crossed = within_after & ~within_before

        def counts(mask):
            return {"douars": int(mask.sum()), "population": int(np.nansum(self.population[mask]))}

        changes = []
        for i in np.flatnonzero(shorter | connected | crossed):
            changes.append({"key": self.douar_keys[i],
                            "before_m": float(before[i]) if np.isfinite(before[i]) else None,
                            "after_m": float(after[i])})
        return {"length_m": length, "endpoints_xy": xy.tolist(), "snap_offsets_m": offsets.tolist(),
                "threshold_m": threshold_m, "shorter": counts(shorter), "connected": counts(connected),
                "within_before": counts(within_before), "within_after": counts(within_after),
                "crossed": counts(crossed), "changes": changes}

    def close(self, closed):
        """Simule la fermeture des tronçons (indices) et compare à la situation de référence."""
        report = {}
        for t in self.fac:
            base, new = self.baseline[t], self.distances(t, closed)
            lost = (base["status"] == "ok") & (new["status"] != "ok")
            longer = (base["status"] == "ok") & (new["status"] == "ok") & (new["dist_m"] > base["dist_m"] + 1.0)
            report[t] = {"base": base, "new": new, "lost": lost, "longer": longer,
                         "extra_m": np.where(longer, new["dist_m"] - base["dist_m"], 0.0)}
        return report
