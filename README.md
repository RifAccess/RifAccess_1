# RifAccess

Accessibilité des douars ruraux de la région Tanger-Tétouan-Al Hoceïma (8 provinces, 3 017 douars ; pilote initial : Chefchaouen), à partir du RGPH 2024 (HCP).

## État du projet au 30 novembre 2026

Le tableau de bord local affiche le **pilote réel de Tanger-Assilah**. Les 149 douars du registre HCP couvrent 9 communes et 89 346 habitants. Le pipeline a calculé pour chacun la distance par réseau vers une école et un service de santé, soit **298 résultats**. Deux points officiels présentent un écart avec les limites communales externes. Les coordonnées et le rattachement du HCP sont conservés.

| Périmètre | Livrable disponible | Guide |
| --- | --- | --- |
| Région Tanger-Tétouan-Al Hoceïma | Registre de 3 017 douars dans 129 communes. Mission 1 a retenu 2 237 points candidats. | [Données et scripts](data/README.md) |
| Pilote Tanger-Assilah | Coordonnées officielles HCP, routes OSM et 385 établissements OSM dans l’emprise d’extraction. | [Résultats du pilote](data/README.md#résultat-du-pilote-tanger-assilah) |
| Application | FastAPI et MapLibre affichent les résultats du jeu actif. Sur le poste pilote, les métadonnées indiquent `tanger-assilah` et `REEL`. | [Démarrer le tableau de bord](app/README.md) |

**Sur un nouveau poste**, le clone fournit le code, les guides et les données Mission 1 suivies par Git. Le dossier privé du pilote, son marqueur d’activation et les sorties de calcul sont locaux. Pour reproduire le pilote sur un poste autorisé, obtenir ce dossier auprès de l’équipe. Le guide de l’application décrit aussi le mode standard.

**Vérifié sur le poste pilote** : 23 tests Python réussis hors intégration PostGIS, réponse HTTP 200 de la page d’accueil, 149 fiches et 298 distances contrôlées, moteur réseau initialisé. Restent à vérifier les interactions sur ordinateur et mobile, l’intégration PostGIS et la praticabilité d’un échantillon de parcours. L’extension aux autres provinces nécessite leurs données. Les modules Simulation et Optimisation restent à développer.

## Arborescence

```
RifAccess/
├── scripts/                     Scripts du pipeline, à lancer dans l'ordre
│   ├── 01_build_douars.py       Douars, population, points candidats
│   └── 02_communes_and_spatial_check.py   Limites communales + test point → commune
├── data/
│   ├── raw/                     Données sources non modifiées (non versionnées)
│   ├── external/                Dépôts tiers clonés, ex. morocco-communes (non versionnés)
│   ├── processed/               Sorties générées par les scripts
│   └── review/                  Fichiers de revue manuelle (QGIS)
├── rifaccess/                   Pipeline d'accessibilité (paquet Python)
├── ingestion/hcp/profile_hcp.py Profilage local du classeur HCP
├── ingestion/osm/extract_osm.py Extraction OSM routes / écoles / santé
├── ingestion/services/merge_official.py Listes officielles (Chefchaouen) + OSM ailleurs
├── app/                         Application : API FastAPI (api/) + interface MapLibre (web/)
├── tests/                       Tests du pipeline (pytest)
├── config.yaml                  Paramètres du pipeline
├── docs/                        Documentation détaillée par mission
├── _archive/                    Anciens essais, gardés en local (non versionnés)
├── docker-compose.yml           Base PostgreSQL/PostGIS locale
├── .env.example                 Modèle des identifiants locaux (copier en .env)
└── requirements.txt             Dépendances Python
```

## Installation

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
git clone --depth 1 https://github.com/zkousama/morocco-communes.git data/external/morocco-communes
```

Les exemples de reproduction utilisent `data/raw/population/`. Dans cette copie, passer le classeur local de `data/confidential/` au script via `--xlsx`.

## Documentation

- Mission 1 (population, douars, limites administratives) : [docs/README_member1.md](docs/README_member1.md)
- Contrôles qualité : [data/processed/qa_report.md](data/processed/qa_report.md)

## Base PostgreSQL / PostGIS (Docker)

PostgreSQL 16 + PostGIS 3.4, en local uniquement (port lié à `127.0.0.1`). Prérequis : Docker Desktop démarré.

```bash
cp .env.example .env          # puis choisir un mot de passe local ; .env est ignoré par Git
docker compose up -d
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT PostGIS_Full_Version();"'
```

Les données de la base vivent dans le volume Docker `pgdata` (`docker compose down -v` les efface).

Chargement des sorties du pipeline (après `python -m rifaccess.pipeline`) :

```bash
python -m rifaccess.load_postgis      # option --config, comme le pipeline
```

Tables créées : `staging.stg_douars` ; `core.dim_douar`, `core.dim_facility`, `core.dim_road` (géométrie EPSG:32630, index spatial) ; `analytics.fact_*`, `analytics.quality_report`, `analytics.run_metadata` (colonne `data_mode` : `SYNTHETIQUE` ou `REEL`). Chaque chargement remplace les tables : pas de doublons. Les fichiers sources restent des fichiers (pas de schéma `raw`). Avec les coordonnées officielles, la base contient ces points : elle reste locale (port lié à `127.0.0.1`).

## Pipeline d'accessibilité (V0, données synthétiques)

Le paquet `rifaccess/` enchaîne Raw → Staging → Core → Analytics : distance directe et réseau, écart et ratio de détour vers écoles et santé, RAI Proxy (non officiel), population exposée, rapport qualité. Paramètres dans `config.yaml` (hypothèses de travail, pas des normes).

```bash
python -m rifaccess.pipeline     # mode synthetic par défaut
pytest -q                        # le test PostGIS est sauté si la base ne répond pas
```

> ⚠️ En mode `synthetic`, les données sont tirées au hasard et chaque sortie est étiquetée `SYNTHETIQUE`. Aucun chiffre produit ainsi n'est un résultat de terrain.

Sorties : `data/staging/`, `data/core/`, `data/analytics/` (dont `quality_report.csv` et `run_metadata.json`), non versionnées.

### Vérification manuelle des itinéraires

```bash
python -m rifaccess.route_samples     # options --service health, --n, --seed, --config
```

Écrit `data/analytics/route_samples.gpkg`, à ouvrir dans QGIS : couches `douars` (échantillon : détours max, distances max, tirage aléatoire), `facilities`, `routes` (chemin réseau), `connectors` (raccordements), `straight` (ligne droite). Le script vérifie que chemin + raccordements = `network_distance_m`.

### Données réelles et confidentialité

- Le fichier de coordonnées des douars est confidentiel : il reste en local dans `data/raw/confidential/` (ignoré par Git, comme tout nom contenant `confidential`, `coordonnees` ou `coordinates`).
- `data_mode: real` lit par défaut les sorties de la Mission 1 (`real.douars_source: mission1`) :
  - `data/processed/douars.csv` est la liste maîtresse (population HCP) ; `douar_matching.csv` apporte le point candidat, joint **sur `douar_id` uniquement** ;
  - seuls les statuts listés dans `real.mission1.accepted_match_status` reçoivent un point (hypothèse : `probable` et `approximate` tant qu'aucun point n'est `confirmed`). Les autres douars restent dans les tables, sans coordonnées, non analysables et comptés dans le rapport qualité ;
  - `match_status`, `location_method`, `licence_status` et les drapeaux `qa_*` sont reportés dans `dim_douar`.
- **Passage aux coordonnées officielles (confidentielles)** : placer le fichier dans `data/raw/confidential/`, puis renseigner `real.mission1.official_coordinates` (`csv`, `id_column`, `x_column`, `y_column`, `crs` : `EPSG:4326` pour lat/lon, `EPSG:26191` pour Lambert Nord Maroc). Ces points remplacent tous les points candidats ; un douar absent du fichier n'a pas de point. Le pipeline s'arrête si aucun code ne correspond ou si les points tombent hors du Maroc (CRS faux), avec des messages qui ne contiennent que des comptages. `run_metadata.json` indique `coordinates_source`. Les sorties dérivées (`data/staging`, `core`, `analytics`) restent locales.
- `real.douars_source: csv` lit à la place un fichier unique (ex. coordonnées reçues), via `real.column_map`.
- L'emprise d'étude est l'union des polygones de `real.study_area` (`data/processed/communes.gpkg`). Le rectangle `study_bbox` ne sert qu'au mode synthétique : il ne couvre pas toute la province.
- Routes et établissements attendus dans `data/raw/osm/roads.gpkg` et `facilities.gpkg` (Missions 2 et 3). Sans eux, le mode real s'arrête avec la liste des fichiers manquants. `crs_work` reste à confirmer.
- Lire `data/analytics/quality_report.csv` et `graph_connected_components` dans `run_metadata.json` avant toute analyse (le routage suppose des routes « nodées »).
- Avant tout push : vérifier `git status`, ne jamais faire `git add -f` sur `data/`. Les sorties dérivées ne se publient qu'avec l'accord de la source.

## Extraction OSM (routes, écoles, santé)

```bash
curl -L -o data/raw/osm/morocco-latest.osm.pbf https://download.geofabrik.de/africa/morocco-latest.osm.pbf
python ingestion/osm/extract_osm.py data/raw/osm/<fichier>.osm.pbf     # ~1 min
```

Écrit `data/raw/osm/roads.gpkg`, `facilities.gpkg` et `osm_extract_metadata.json` (fichier source, MD5, date, règles, comptages), non versionnés. Emprise : `communes.gpkg` + 5 km (`--buffer-m`) ; les routes qui touchent l'emprise sont gardées entières. Écoles : `amenity=school|college` ; santé : `amenity=hospital|clinic|doctors` ou `healthcare=hospital|clinic|centre|doctor` (choix de l'équipe, à valider). Tags d'origine conservés ; `validation_status = unverified` : présence dans OSM ≠ établissement ouvert. Attribution obligatoire : © OpenStreetMap contributors, ODbL.

## Établissements officiels (Mission 2)

Les listes officielles d'écoles et de santé (data.gov.ma, ODbL) viennent du dépôt d'équipe `RifAccess/RifAccess` et ne couvrent que Chefchaouen. Copie locale, puis fusion :

```bash
git remote add org https://github.com/RifAccess/RifAccess.git && git fetch org
git show org/main:data/processed/schools_official.csv > data/raw/official_services/schools_official.csv
git show org/main:data/processed/health_official.csv  > data/raw/official_services/health_official.csv
python ingestion/services/merge_official.py      # -> data/raw/services/facilities.gpkg (+ .json)
```

Dans la province couverte (toutes ses communes, urbaines comprises), les établissements OSM sont remplacés par les listes officielles ; ailleurs, OSM est gardé. Colonnes `source` (`official` / `osm`) et `geoloc_status` (`confirme`, `probable`, `approximatif` = position du lieu OSM du douar cité, `osm_unverified`). Les établissements officiels « non trouvé » ne sont pas placés (comptés dans le `.json`). Limite : deux niveaux de données coexistent ; les douars voisins de Chefchaouen peuvent avoir pour établissement le plus proche un établissement officiel alors que ceux de leur propre province viennent d'OSM.

## Application RifAccess (carte et aide à la décision)

```bash
python -m uvicorn app.api.main:app --host 127.0.0.1 --port 8000  # depuis la racine, environnement activé
```

API FastAPI (`app/api/`) + interface MapLibre GL JS sans étape de build (`app/web/`). Pages : **Carte** (territoire Région → Province → Commune → Douar, couches écoles / santé / douars / routes / limites, fiche douar avec distances déclarées HCP et calculées, itinéraire réseau, comparaison), **Vue régionale** (indicateurs par commune), **Accessibilité** (seuil, vol d'oiseau ou réseau, liste des douars les moins bien desservis), **Résilience** (fermeture simulée d'un tronçon, recalcul réel des distances, itinéraire alternatif), **Données** (qualité, anomalies, sources). **Simulation** et **Optimisation** : écrans présents, marqués « Non disponible » (aucun chiffre de démonstration).

- L’API lit les indicateurs de la dernière exécution sur disque. Le moteur de résilience (`rifaccess/resilience.py`) se construit en arrière-plan au démarrage. `/api/meta` indique son état et le mode du calcul chargé.
- Le RAI Proxy reste un indicateur territorial (non officiel) ; il n'y a pas de score par douar.
- Fonds de carte Esri (gris foncé / clair, imagerie, relief) ; serveur local (`127.0.0.1`).

## Profilage du classeur HCP (local)

```bash
python ingestion/hcp/profile_hcp.py data/raw/population/<classeur>.xlsx
```

Écrit `docs/hcp_data_profile.generated.md` (ignoré par Git) : feuilles, ligne d'en-tête détectée (hypothèse à vérifier), colonnes, types, nuls, doublons, lignes de total, clés candidates, colonnes évoquant des coordonnées, SHA-256 du fichier. **Aucune valeur de cellule** par défaut (`--examples N` pour en ajouter). Le classeur n'est jamais modifié. Relire le rapport avant de le partager : noms de colonnes et totaux y figurent.
