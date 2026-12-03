# RifAccess · L’accès aux écoles et aux soins dans les douars de Tanger-Assilah

Une école peut sembler proche sur une carte alors que la route impose un long détour. RifAccess mesure cet écart pour les douars ruraux de Tanger-Tétouan-Al Hoceïma, au Maroc. Le tableau de bord permet de repérer les communes les moins bien desservies, de suivre le trajet d’un douar jusqu’à un service et d’examiner les conséquences de la fermeture d’un tronçon routier.

![Vue régionale de RifAccess avec les distances médianes vers les écoles sur la carte et le classement des communes dans le panneau latéral](docs/images/regionale.png)

*Vue du pilote réel de Tanger-Assilah. À Dar Chaoui, la distance médiane à l’école atteint 8,2 km, contre 3,6 km sur l’ensemble du pilote. La couleur représente la distance routière médiane jusqu’à une école pour les douars localisés de chaque commune. Les hachures signalent une donnée indisponible. Fonds cartographiques Esri.*

## Résultats du pilote de Tanger-Assilah

Le registre régional issu du **Recensement général de la population et de l’habitat 2024** du Haut-Commissariat au Plan (HCP) recense **3 017 douars dans 129 communes et 8 provinces ou préfectures**. Le premier calcul avec coordonnées officielles porte sur les **9 communes rurales de Tanger-Assilah**.

| Résultat du pilote | Ce que couvre le chiffre |
| --- | --- |
| **149 douars** | Tous les codes du fichier de coordonnées fourni par le HCP ont été retrouvés dans le registre régional. |
| **89 346 habitants** | Population recensée dans ces 149 douars. |
| **298 distances routières** | Pour chacun des 149 douars, un calcul vers une école et un vers un établissement de santé. |

Les itinéraires empruntent le réseau issu d’OpenStreetMap. Ils mesurent une distance en kilomètres. Leur interprétation sur le terrain dépend de la praticabilité des voies et de l’activité des établissements. Deux points officiels se trouvent légèrement hors des limites communales de la couche externe. Le pilote conserve le rattachement du HCP et documente ces écarts. [Données et contrôles du pilote](data/README.md)

### À quelle distance se trouvent les services ?

Sur les 149 douars, la distance médiane par le réseau est de **3,55 km vers une école** et de **14,54 km vers un établissement de santé**. Chaque douar compte une fois dans ces médianes. Pour mesurer combien de personnes sont concernées, RifAccess additionne ensuite la population recensée des douars au-delà d’un seuil.

| Service et seuil de lecture | Douars au-delà du seuil | Habitants de ces douars |
| --- | ---: | ---: |
| École à plus de 3 km | 85 sur 149 | 41 256 |
| École à plus de 5 km | 51 sur 149 | 17 691 |
| Soins à plus de 5 km | 146 sur 149 | 80 241 |

Les trois lignes décrivent des sélections qui se recoupent. Le seuil de 5 km permet ici de comparer les deux services à distance égale. L’unité de départ est le point de référence du douar fourni par le HCP. Les distances individuelles depuis chaque foyer peuvent varier.

## Explorer le tableau de bord

| Écran | Question à explorer |
| --- | --- |
| **Vue régionale** | Quelles communes cumulent les plus longues distances vers l’école ou les soins ? Comparer les médianes et vérifier la couverture géographique. |
| **Carte** | Quel établissement dessert un douar selon le réseau modélisé ? Rechercher le douar, ouvrir sa fiche, afficher le trajet et consulter les distances déclarées par le HCP lorsqu’elles sont disponibles. |
| **Accessibilité** | Combien de douars et d’habitants se trouvent au-delà d’un seuil choisi ? Sélectionner un service, comparer le réseau routier au vol d’oiseau et consulter la liste des douars concernés. |
| **Résilience** | Que se passe-t-il si un tronçon ferme ? Sélectionner le tronçon et examiner les douars affectés ainsi que les itinéraires alternatifs calculés. |
| **Données** | Sur quelles sources repose l’analyse ? Consulter le mode de calcul chargé, la couverture et les anomalies recensées. |

![Écran Accessibilité avec le service Éducation, la distance par réseau routier et un seuil de cinq kilomètres](docs/images/accessibilite.png)

*Écran Accessibilité du pilote réel. Sélectionner **Éducation → Réseau routier → 5 km** fait ressortir 51 douars. Leurs 17 691 habitants représentent 19,8 % de la population du pilote.*

### Du classement à l’itinéraire d’un douar

Dans le classement précédent, ouvrir **بني حكيم**, dans la commune de **Dar Chaoui**, puis choisir **Analyser un itinéraire**. Le point du douar se situe à **0,29 km** à vol d’oiseau d’une voie éligible, pistes comprises. Il faut pourtant parcourir **12,51 km** selon le modèle pour atteindre une école et **26,20 km** pour rejoindre un établissement de santé. La proximité d’une voie et la proximité d’un service répondent à deux questions différentes.

![Fiche du douar بني حكيم à Dar Chaoui affichant la population et les distances routières vers l’école et les soins](docs/images/itineraire.png)

*La fiche associe les deux trajets aux 89 habitants et 22 ménages recensés dans ce douar.*

## Des sources à la carte

1. **Rapprocher les sources.** Le code HCP identifie chaque douar dans le registre RGPH 2024 et dans le fichier de positions officielles. Cette jointure préserve les identités même lorsque deux noms se ressemblent. Un contrôle spatial compare ensuite le point à la limite externe de sa commune. Les deux écarts observés sont documentés.
2. **Préparer le réseau et les destinations.** Le pipeline travaille en coordonnées métriques. Il retient les routes éligibles et les établissements OSM dans l’emprise du pilote, élargie de 5 km pour inclure des services accessibles au-delà d’une limite communale. Chaque paire de sommets successifs d’une route forme une arête pondérée par sa longueur.
3. **Trouver un service accessible.** Douars et établissements sont raccordés aux sommets du graphe. Pour chaque catégorie, l’algorithme de Dijkstra cherche la destination accessible qui minimise la longueur totale : raccordement du douar + parcours sur les voies + raccordement au service. Le calcul à vol d’oiseau recherche séparément l’établissement géographiquement le plus proche. Les deux méthodes peuvent désigner des établissements différents. [Moteur réseau](rifaccess/network.py) · [Calcul des distances](rifaccess/accessibility.py)
4. **Passer des trajets aux indicateurs.** Chaque couple douar–service produit une ligne de résultat avec les deux distances, les destinations retenues et le statut du calcul. Les médianes décrivent les douars ; la population au-delà d’un seuil additionne les habitants. Le **RAI Proxy** mesure la part de la population analysable vivant dans un douar dont le point est proche d’une voie éligible à vol d’oiseau. Dans le pilote, il atteint **100 % à 2 km**, alors que 146 douars se situent à plus de 5 km des soins par le réseau. [Indicateurs](rifaccess/indicators.py)
5. **Servir les résultats et explorer une fermeture.** FastAPI relie les tables de résultats aux géométries par identifiant. MapLibre affiche les couches et actualise les sélections par commune, service et seuil. Dans **Résilience**, choisir un tronçon permet de recalculer les distances après sa fermeture et de repérer les douars pour lesquels le trajet s’allonge ou l’accès disparaît. Les distances du pilote servent de référence pour cette comparaison. [API et interface](app/README.md) · [Moteur de résilience](rifaccess/resilience.py)

**Limites de lecture.** Les longueurs calculées dépendent de la continuité du réseau cartographié et des établissements recensés dans OSM. Le graphe utilisé est bidirectionnel. Estimer un temps de déplacement ou vérifier l’ouverture d’un service demanderait des informations complémentaires. Les contrôles de terrain restent à réaliser.

## Ouvrir le pilote réel

Sur un poste disposant du dossier préparé de Tanger-Assilah, lancer ces commandes depuis la racine du dépôt, après installation des [dépendances Python](requirements.txt) dans l’environnement du projet.

```powershell
$env:RIFACCESS_DATASET = "tanger-assilah"
.\.venv\Scripts\python.exe -m uvicorn app.api.main:app --host 127.0.0.1 --port 8000
```

Ouvrir [le tableau de bord](http://127.0.0.1:8000/) et vérifier le badge **Pilote Tanger-Assilah**. Les [métadonnées](http://127.0.0.1:8000/api/meta) indiquent `run.dataset = tanger-assilah` et `run.data_mode = REEL`. Le clone public donne accès aux captures et aux résultats présentés ici. L’exécution interactive du pilote nécessite aussi les fichiers préparés décrits dans le [guide de l’application](app/README.md).

## Structure du projet

```text
RifAccess_1/
├── app/                 Tableau de bord
│   ├── api/             Serveur FastAPI et lecture des résultats
│   └── web/             Pages, carte interactive, styles et ressources graphiques
├── data/                Données et guide de leur provenance
│   ├── processed/       Registre régional traité, limites et contrôles qualité
│   └── review/          Cas de rapprochement géographique à examiner
├── ingestion/           Préparation des sources HCP, OpenStreetMap et établissements
├── scripts/             Construction du registre et contrôle des limites communales
├── rifaccess/           Calcul des distances, indicateurs et scénarios de fermeture
├── tests/               Tests du pipeline, de l’application et de la résilience
├── docs/                Documentation de la préparation du registre régional
│   └── images/          Captures du pilote réel utilisées dans ce README
├── config.yaml          Paramètres par défaut du pipeline
├── requirements.txt     Dépendances Python
└── docker-compose.yml   Base PostGIS facultative pour les analyses locales
```

Pour reprendre **l’interface ou l’API**, commencer par le [guide de l’application](app/README.md). Pour **retrouver l’origine d’un chiffre ou reproduire le calcul**, suivre le [guide des données](data/README.md). Il décrit aussi les dossiers locaux absents de l’arborescence publique, dont le lot de travail de Tanger-Assilah et ses fichiers sources bruts.

## Choix techniques

| Composant | Technologies | Où lire le code |
| --- | --- | --- |
| Interface cartographique | HTML, CSS et JavaScript servis directement par FastAPI, MapLibre GL JS pour les couches et fonds de carte | [Interface](app/web/) |
| API | Python, FastAPI et Uvicorn pour servir les indicateurs, les géométries GeoJSON et les résultats de routage | [API](app/api/) |
| Traitement géographique | pandas, GeoPandas, Shapely et pyproj pour joindre les sources, projeter les géométries et vérifier les positions | [Ingestion](ingestion/) · [Préparation du registre](scripts/) |
| Calcul d’accessibilité | NetworkX et SciPy pour les calculs sur le réseau et les recherches spatiales | [Moteur Python](rifaccess/) |
| Stockage et contrôle | CSV et GeoPackage pour les calculs locaux, PostgreSQL/PostGIS en option via Docker, pytest pour les tests | [Guide des données](data/README.md) · [Configuration Docker](docker-compose.yml) · [Tests](tests/) |

**Sources.** Population et coordonnées du pilote fournies par le HCP. Routes et services du pilote issus de © OpenStreetMap contributors (ODbL), extrait Geofabrik du 28 novembre 2026. Les cartes, captures et résultats dérivés présentés ici proviennent du pilote réel. Les fichiers sources bruts du HCP restent hors du dépôt public. [Mission de préparation des données](docs/README_member1.md)

## État du projet et livrables

Le pilote de Tanger-Assilah et les cinq écrans décrits ci-dessus sont réalisés. La prochaine étape de validation porte sur un échantillon de trajets et d’établissements. L’extension aux autres provinces dépend de la disponibilité des coordonnées et des données routières et de services sur chaque territoire. Les modules **Simulation** et **Optimisation** sont prévus pour une phase ultérieure.

Ce README présente le projet et son fonctionnement. Le **rapport final** détaillera la méthode, les résultats et leurs limites. La **présentation de soutenance** illustrera le parcours d’analyse à partir d’un cas. Ces deux livrables sont en préparation.

<details>
<summary>Reproduction technique · PostGIS, contrôles des itinéraires et préparation des sources</summary>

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
- Avant tout push : vérifier `git status`, ne jamais faire `git add -f` sur `data/`. Publier les résultats préparés en conservant les fichiers sources bruts hors du dépôt.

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

## Profilage du classeur HCP (local)

```bash
python ingestion/hcp/profile_hcp.py data/raw/population/<classeur>.xlsx
```

Écrit `docs/hcp_data_profile.generated.md` (ignoré par Git) : feuilles, ligne d'en-tête détectée (hypothèse à vérifier), colonnes, types, nuls, doublons, lignes de total, clés candidates, colonnes évoquant des coordonnées, SHA-256 du fichier. **Aucune valeur de cellule** par défaut (`--examples N` pour en ajouter). Le classeur n'est jamais modifié. Relire le rapport avant de le partager : noms de colonnes et totaux y figurent.

</details>
