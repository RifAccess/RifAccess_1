# Données RifAccess · Sources, calcul et vérification

## Calcul de référence

Calcul du 8 décembre 2026 sur toute la région Tanger-Tétouan-Al Hoceïma. Les métadonnées portent les mentions `REEL` et `mission1` : 3 017 douars recensés, 2 237 localisés par un point candidat. Le graphe compte 2 029 802 sommets, 2 069 307 arêtes et 103 composantes connexes en EPSG:32630. Le calcul prend moins d’une minute sur un poste courant.

## Entrées

| Fichier ou dossier sous `data/` | Origine | Dans Git |
| --- | --- | --- |
| `processed/douars.csv`, `douar_matching.csv`, `douars.gpkg`, `communes.gpkg`, `hcp_declared_distances.csv`, `qa_report.md` | Registre Mission 1 : classeur RGPH 2024 du HCP, points candidats OSM et GeoNames, limites communales | Oui |
| `raw/osm/overpass_tta_20261208.json.gz` | Collecte Overpass du 8 décembre 2026, instance maps.mail.ru, base OSM de 00:39 à 01:37 UTC : 74 079 voies, 1 453 écoles, 99 établissements de santé. SHA-256 `68530fbd…6fbc29` | Oui |
| `raw/official_services/schools_official.csv`, `health_official.csv` | Listes officielles de la province de Chefchaouen publiées sur data.gov.ma, placées grâce à OSM par Mission 2 : 207 écoles dont 155 placées, 56 établissements de santé dont 40 placés | Oui |
| `external/morocco-communes/` | Dépôt tiers, commit `4ec3633` : limites communales et références de codes | Non, à cloner |
| `confidential/` | Classeur RGPH 2024 du HCP et coordonnées officielles de Tanger-Assilah | Jamais |

Le classeur RGPH 2024 contient 3 017 lignes identifiées dans ses feuilles population et ménages ; le préfixe de son empreinte SHA-256 est `9602db7adcc69c3c`. Le registre traité en est déjà tiré : le classeur ne sert qu’à reconstruire `processed/`.

## Du brut au tableau de bord

Depuis la racine du dépôt, environnement Python activé :

```bash
python ingestion/osm/from_overpass.py data/raw/osm/overpass_tta_20261208.json.gz
python ingestion/services/merge_official.py
python -m rifaccess.pipeline
python scripts/03_synthese_resultats.py
```

1. **Registre.** Déjà fourni dans `processed/`. Pour le reconstruire à partir du classeur, suivre le [guide de préparation du registre](../docs/README_member1.md) : [01_build_douars.py](../scripts/01_build_douars.py) puis [02_communes_and_spatial_check.py](../scripts/02_communes_and_spatial_check.py).
2. **Routes et établissements OSM.** [from_overpass.py](../ingestion/osm/from_overpass.py) écrit `raw/osm/roads.gpkg`, `raw/osm/facilities.gpkg` et `raw/osm/osm_extract_metadata.json` sur les communes et une marge de 5 km. Pour une collecte plus récente, [collect_overpass.py](../ingestion/osm/collect_overpass.py) interroge l’API Overpass tuile par tuile ; [extract_osm.py](../ingestion/osm/extract_osm.py) lit un extrait Geofabrik à la place.
3. **Listes officielles.** [merge_official.py](../ingestion/services/merge_official.py) remplace à Chefchaouen les établissements OSM par les listes officielles placées et écrit `raw/services/facilities.gpkg`.
4. **Calcul.** [Le pipeline](../rifaccess/pipeline.py) lit les chemins de [config.yaml](../config.yaml) et écrit `staging/`, `core/` et `analytics/`. Il s’arrête si une entrée manque.
5. **Synthèse.** [03_synthese_resultats.py](../scripts/03_synthese_resultats.py) écrit les agrégats publiables dans `results/`.
6. **Affichage.** L’[application](../app/README.md) lit ces sorties au démarrage.

`staging/`, `core/`, `analytics/` et les fichiers produits sous `raw/` sont recalculés à chaque exécution et restent hors de Git.

## Dictionnaire des résultats

| Fichier | Unité d’observation | Usage |
| --- | --- | --- |
| `results/communes_acces.csv` | Une commune | Effectifs, médianes des distances par la route, population au-delà des seuils et indicateurs déclarés au RGPH 2024. |
| `results/provinces_acces.csv` | Une province ou préfecture, plus la région | Mêmes colonnes, agrégées. |
| `results/validation_hcp.csv` | Une province et un couple de distances | Distance par la route comparée à la distance déclarée : nombre de douars, corrélation de Spearman, médianes. |
| `results/LISEZMOI.json` | Le calcul | Date, sources, unités et définition de chaque colonne. |
| `staging/stg_douars.csv` | Un douar du registre préparé | Clés, population et drapeaux de qualité avant le calcul spatial. |
| `core/dim_douar.gpkg` | Un douar | `douar_key`, population, géométrie et statut `analysable`. |
| `core/dim_road.gpkg`, `core/dim_facility.gpkg` | Un tronçon ou un établissement | Voies éligibles et destinations par service, avec leur source. |
| `analytics/fact_accessibility.csv` | Un douar localisé et un service | Distances directe et par la route, établissement le plus proche. Ici 2 237 × 2 = 4 474 lignes. |
| `analytics/fact_distance_to_road.csv` | Un douar localisé | Distance directe à la voie éligible la plus proche. |
| `analytics/fact_exposed_population.csv` | Un service et son seuil | Population au-delà du seuil, dénominateur valide, douars sans distance. |
| `analytics/fact_rai_proxy.csv` | Un seuil de proximité routière | Part de la population localisée à moins du seuil d’une voie éligible. |
| `analytics/quality_report.csv`, `analytics/run_metadata.json` | Un contrôle ou le calcul | Anomalies, date, projection, paramètres, entrées et connectivité du graphe. |

La jointure de population se fait par `douar_id` sur **13 caractères**, zéros initiaux conservés. Le code communal du registre est `commune_code_7`. Un rapprochement sur le nom peut confondre des douars homonymes.

### Lire une ligne d’accessibilité

- `straight_distance_m` mesure la distance directe vers l’établissement géographiquement le plus proche. `network_distance_m` additionne le raccordement du douar, le chemin sur le réseau et le raccordement de l’établissement. `nearest_facility_direct` et `nearest_facility_network` montrent si les deux destinations coïncident.
- `gap_m` est l’écart entre distance par la route et distance directe ; `detour_ratio` leur quotient, calculé à partir de 500 m de distance directe.
- `network_status` vaut `ok` si un chemin existe, `no_road_within_tolerance` si le douar est à plus de 3 000 m d’un sommet du graphe, `unreachable` si aucun établissement du service n’est joignable. Une distance absente reste inconnue : elle n’est comptée ni comme bonne ni comme mauvaise.

## Vérifier les résultats

```bash
python -c "import json; m = json.load(open('data/analytics/run_metadata.json', encoding='utf-8')); print(m['data_mode'], m['coordinates_source'], m['graph_connected_components'])"
python -c "import pandas as pd; print(pd.read_csv('data/analytics/fact_accessibility.csv').groupby(['service_type', 'network_status']).size())"
python -c "import pandas as pd; print(pd.read_csv('data/analytics/fact_exposed_population.csv').iloc[:, :5])"
```

| Contrôle sur le calcul de référence | Résultat attendu |
| --- | --- |
| Origine et positions | `REEL`, `mission1`, 103 composantes |
| Distances valides | 2 236 lignes `school, ok` et 1 `unreachable` ; 2 235 lignes `health, ok` et 2 `unreachable` |
| Population au-delà de 3 km d’une école par la route | 674 023 habitants sur 2 236 douars |
| Population au-delà de 5 km d’un établissement de santé par la route | 912 735 habitants sur 2 235 douars, majorant hors Chefchaouen |
| Route goudronnée à moins de 2 km, distances déclarées | 69,7 % de la population des 2 430 douars au profil publié |

Hors Chefchaouen, OpenStreetMap ne recense qu’une partie des établissements de santé et aucune unité satellite du primaire : lire `results/validation_hcp.csv` avant toute comparaison entre territoires.

## Pilote Tanger-Assilah sur coordonnées officielles

Le HCP a transmis pour le datathon les coordonnées des 149 douars de Tanger-Assilah. Ce lot reste sur le poste de l’équipe, dans `data/confidential/tanger_assilah_pilot/`, et n’entre jamais dans Git.

```text
data/confidential/tanger_assilah_pilot/
├── config.yaml          Paramètres et chemins propres au pilote
├── prepare.py           Préparation du lot Tanger-Assilah
├── register.csv         Registre des 149 douars du périmètre
├── osm/                 Réseau et établissements extraits d’OpenStreetMap
├── staging/  core/  analytics/
├── review.gpkg          Contrôle spatial des positions officielles
└── itineraire.html      Exemple de parcours consultable localement
```

```powershell
$p = "data/confidential/tanger_assilah_pilot"
$py = ".\.venv\Scripts\python.exe"
& $py "$p/prepare.py"
& $py ingestion/osm/extract_osm.py "$p/osm/morocco-261128.osm.pbf" --area "$p/communes.gpkg" --out "$p/osm"
& $py -m rifaccess.pipeline --config "$p/config.yaml"
```

Le calcul pilote du 30 novembre 2026 porte les mentions `REEL` et `official_coordinates` ; il utilise l’extrait Geofabrik du 28 novembre, de MD5 `216ba7cae25142c06a352baf4c145e0a`. Les 149 douars ont une distance valide vers une école et vers un établissement de santé ; 41 256 habitants sont à plus de 3 km d’une école et 80 241 à plus de 5 km d’un établissement de santé par la route. Selon le RGPH 2024, 55,5 % de la population de Tanger-Assilah est à plus de 5 km d’un centre de santé : la distance par la route y est surestimée, faute d’établissements dans OSM. Pour afficher le pilote, démarrer l’API avec `RIFACCESS_DATASET=tanger-assilah`.

## Partager un résultat

Indiquer le territoire, la date du calcul, le service, l’unité et le seuil. Ne diffuser que des agrégats par commune ou plus larges. Attribuer les routes et les établissements à © contributeurs OpenStreetMap, ODbL. [Règles d’exclusion Git](../.gitignore) · [Présentation des résultats](../README.md)

[Vue d’ensemble du projet](../README.md) · [Guide de l’application](../app/README.md)
