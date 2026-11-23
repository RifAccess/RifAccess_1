"""RAI Proxy et population exposée (cf. documentation §5.6-5.7). Proxy NON officiel."""
import pandas as pd


def rai_proxy(dim_douar, dist_road, thresholds):
    base = dim_douar[["douar_key", "population", "analysable"]].merge(dist_road, on="douar_key", how="left")
    total_pop_known = base["population"].sum()                        # tous les douars à population connue
    usable = base[base["analysable"] & base["population"].notna() & base["distance_to_road_m"].notna()]
    den = usable["population"].sum()
    rows = []
    for t in thresholds:
        num = usable.loc[usable["distance_to_road_m"] <= t, "population"].sum()
        rows.append({"threshold_m": t, "rai_proxy_pct": 100 * num / den if den else float("nan"),
                     "population_in_denominator": den,
                     "coverage_of_known_population_pct": 100 * den / total_pop_known if total_pop_known else float("nan"),
                     "n_douars_used": len(usable), "n_douars_total": len(base),
                     "label": "RAI Proxy (non officiel, distance directe à route éligible)"})
    return pd.DataFrame(rows)


def exposed_population(fa, dim_douar, service_thresholds):
    pop = dim_douar.set_index("douar_key")["population"]
    rows = []
    for service, T in service_thresholds.items():
        sub = fa[fa["service_type"] == service].copy()
        sub["pop"] = sub["douar_key"].map(pop)
        ok = sub[sub["network_distance_m"].notna() & sub["pop"].notna()]
        rows.append({"service_type": service, "threshold_m": T,
                     "exposed_population": ok.loc[ok["network_distance_m"] > T, "pop"].sum(),
                     "population_with_valid_network_distance": ok["pop"].sum(),
                     "n_douars_valid": len(ok), "n_douars_no_valid_distance": len(sub) - len(ok),
                     "note": "exclut les douars sans distance réseau valide (non assimilés à un bon ou mauvais accès)"})
    return pd.DataFrame(rows)
