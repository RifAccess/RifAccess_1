# Données

Données d'entrée et résultats de RifAccess.

## Organisation

```
data/
├── processed/      registre des douars (RGPH 2024), positions, limites communales, distances déclarées
├── raw/            entrées publiques : collecte OpenStreetMap, listes officielles
├── results/        résultats agrégés par commune et par province
├── review/         douars à vérifier dans QGIS
├── external/       dépôt morocco-communes (à cloner, non versionné)
├── staging/, core/, analytics/   sorties du pipeline (non versionnées)
└── confidential/   fichiers du HCP (non versionnés)
```

## Sources

| Fichier | Contenu | Source |
| --- | --- | --- |
| `processed/douars.csv` | 3 017 douars : population, ménages, rattachement administratif | HCP, RGPH 2024 |
| `processed/hcp_declared_distances.csv` | distances moyennes déclarées (route goudronnée, route carrossable, écoles, santé) pour 2 430 douars | HCP, RGPH 2024 |
| `processed/douar_matching.csv`, `douars.gpkg` | positions candidates des douars et statut d'appariement | OpenStreetMap, GeoNames |
| `processed/communes.gpkg` | limites des 129 communes rurales | morocco-communes |
| `raw/osm/overpass_tta_20261208.json.gz` | 74 079 voies, 1 453 écoles et 99 établissements de santé (collecte Overpass du 8 décembre 2026) | OpenStreetMap |
| `raw/official_services/*.csv` | 207 écoles et 56 établissements de santé de Chefchaouen, dont 155 et 40 géolocalisés | data.gov.ma |

Le registre (`processed/`) est construit à partir du classeur du HCP avec `scripts/01_build_douars.py` et `scripts/02_communes_and_spatial_check.py`. Voir [docs/README_member1.md](../docs/README_member1.md).

## Reproduire le calcul

Depuis la racine du dépôt :

```bash
python ingestion/osm/from_overpass.py data/raw/osm/overpass_tta_20261208.json.gz
python ingestion/services/merge_official.py
python -m rifaccess.pipeline
python scripts/03_synthese_resultats.py
```

| Étape | Sortie |
| --- | --- |
| `from_overpass.py` | `raw/osm/roads.gpkg`, `raw/osm/facilities.gpkg` |
| `merge_official.py` | `raw/services/facilities.gpkg` (listes officielles à Chefchaouen, OpenStreetMap ailleurs) |
| `rifaccess.pipeline` | `staging/`, `core/`, `analytics/` |
| `03_synthese_resultats.py` | `results/` |

Pour une collecte OpenStreetMap plus récente :

```bash
python ingestion/osm/collect_overpass.py --out data/raw/osm/overpass_tta_AAAAMMJJ.json.gz
```

Ou, à partir d'un extrait Geofabrik du Maroc : `python ingestion/osm/extract_osm.py morocco-latest.osm.pbf`.

## Résultats

| Fichier | Contenu |
| --- | --- |
| `results/communes_acces.csv` | indicateurs par commune |
| `results/provinces_acces.csv` | indicateurs par province et pour la région |
| `results/validation_hcp.csv` | distances calculées comparées aux distances déclarées, par province |
| `results/LISEZMOI.json` | date du calcul, sources, définition des colonnes |
| `analytics/fact_accessibility.csv` | distance de chaque douar à l'école et à la santé, directe et par la route |
| `analytics/fact_distance_to_road.csv` | distance de chaque douar à la voie la plus proche |
| `analytics/fact_exposed_population.csv` | population au-delà des seuils |
| `analytics/fact_rai_proxy.csv` | RAI calculé avec OpenStreetMap |
| `analytics/quality_report.csv` | contrôles qualité |
| `analytics/run_metadata.json` | paramètres et métadonnées du calcul |
| `core/*.gpkg` | couches des douars, routes et établissements utilisées par l'API |

- La clé de jointure est `douar_id` (13 caractères, zéros initiaux conservés).
- `network_status` vaut `ok`, `no_road_within_tolerance` (douar à plus de 3 km du réseau) ou `unreachable` (aucun établissement joignable). Une distance manquante n'est comptée ni comme bonne ni comme mauvaise.
- Les distances sont en mètres dans `analytics/` et en kilomètres dans `results/`.

## Valeurs de contrôle

| Contrôle | Valeur attendue |
| --- | --- |
| `run_metadata.json` | `data_mode: REEL`, `coordinates_source: mission1` |
| Douars localisés | 2 237 sur 3 017 |
| Distances valides | 2 236 pour l'école, 2 235 pour la santé |
| Population à plus de 3 km d'une école par la route | 674 023 |
| Population à plus de 5 km d'un établissement de santé par la route | 912 735 (surestimé hors Chefchaouen) |
| Route goudronnée à moins de 2 km (RGPH) | 69,7 % |

## Pilote Tanger-Assilah

Le HCP a transmis pour le datathon les coordonnées des 149 douars de Tanger-Assilah. Ces fichiers sont confidentiels et restent en local dans `data/confidential/tanger_assilah_pilot/`.

```powershell
$p = "data/confidential/tanger_assilah_pilot"
python "$p/prepare.py"
python ingestion/osm/extract_osm.py "$p/osm/morocco-261128.osm.pbf" --area "$p/communes.gpkg" --out "$p/osm"
python -m rifaccess.pipeline --config "$p/config.yaml"
```

Le calcul du 30 novembre 2026 utilise l'extrait Geofabrik du 28 novembre (MD5 `216ba7cae25142c06a352baf4c145e0a`). Pour l'afficher dans l'application, lancer l'API avec `RIFACCESS_DATASET=tanger-assilah`.

Attention : la population à plus de 5 km d'un établissement de santé y est surestimée (80 241 habitants, alors que le RGPH donne 55,5 % de la population), car OpenStreetMap ne recense pas tous les centres de santé de la préfecture.

## Confidentialité

- Les coordonnées officielles des douars ne sont jamais versionnées (voir `.gitignore`).
- `processed/` contient la population par douar issue du RGPH 2024 : le dépôt doit rester privé tant que le HCP n'a pas validé sa diffusion.
- Ne publier que des résultats agrégés, par commune ou plus.
