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

Le pilote de Tanger-Assilah et les cinq écrans décrits ci-dessus sont réalisés. La prochaine étape de validation porte sur un échantillon de trajets et d’établissements. L’extension aux autres provinces dépend de la disponibilité des coordonnées et des données routières et de services sur chaque territoire. **Simulation** permet également de tester une liaison entre deux sommets routiers. **Optimisation** reste à développer.

Ce README présente le projet et son fonctionnement. Le **rapport final** détaillera la méthode, les résultats et leurs limites. La **présentation de soutenance** illustrera le parcours d’analyse à partir d’un cas. Ces deux livrables sont en préparation.

<details>
<summary>Reproduction technique · PostGIS, contrôles des itinéraires et préparation des sources</summary>

## Démarrage rapide

```bash
python -m venv .venv && .venv\Scripts\activate          # Windows (Linux/macOS : source .venv/bin/activate)
pip install -r requirements.txt
git clone --depth 1 https://github.com/zkousama/morocco-communes.git data/external/morocco-communes
pytest -q                                                  # 22 tests sur données fictives (le test PostGIS est sauté sans base)
```

Chaîne complète sur données réelles (fichiers sources locaux, non versionnés) :

```bash
# 1. Douars et limites communales (classeur HCP dans data/raw/population/)
python scripts/01_build_douars.py --xlsx data/raw/population/<classeur>.xlsx \
  --places data/external/morocco-communes/api/data/douar-places.json \
  --repo-douars data/external/morocco-communes/data/v1/douars/douars.csv --out data/processed
python scripts/02_communes_and_spatial_check.py --topojson data/external/morocco-communes/data/v1/geometry/01.topojson
# 2. Routes et établissements OSM (extrait Geofabrik Maroc)
python ingestion/osm/extract_osm.py data/raw/osm/<maroc>.osm.pbf
# 3. Listes officielles (Mission 2) + OSM ailleurs
python ingestion/services/merge_official.py
# 4. Indicateurs (config avec data_mode: real)
python -m rifaccess.pipeline --config <config real>
# 5. Application
uvicorn app.api.main:app --host 127.0.0.1 --port 8000     # http://127.0.0.1:8000
```

Base PostGIS facultative : `cp .env.example .env`, `docker compose up -d`, puis `python -m rifaccess.load_postgis`.

## Contenu du dépôt

Le paquet `rifaccess/` enchaîne Raw → Staging → Core → Analytics : distance directe et réseau, écart et ratio de détour vers écoles et santé, RAI Proxy (non officiel), population exposée, rapport qualité. Paramètres dans `config.yaml` (hypothèses de travail, pas des normes).

```bash
python -m rifaccess.pipeline     # mode synthetic par défaut
pytest -q                        # le test PostGIS est sauté si la base ne répond pas
```
RifAccess/
├── app/                     Application
│   ├── api/                 API FastAPI : données, synthèses, itinéraires, résilience, surface d'accessibilité
│   └── web/                 Interface MapLibre GL JS sans build (index.html, css/, js/)
├── rifaccess/               Pipeline d'accessibilité (paquet Python)
│   ├── pipeline.py          Raw → Staging → Core → Analytics (modes synthetic / real)
│   ├── ingest.py            Lecture, adaptateur Mission 1, coordonnées officielles, emprise
│   ├── network.py           Graphe routier et plus courts chemins (scipy)
│   ├── accessibility.py     Distances directe / réseau, écart, ratio de détour
│   ├── indicators.py        RAI Proxy, population exposée
│   ├── quality.py           Contrôles qualité (anomalies signalées, jamais supprimées)
│   ├── resilience.py        Fermeture de tronçons, recalcul exact, surface d'accessibilité
│   ├── load_postgis.py      Chargement dans PostGIS (staging, core, analytics)
│   ├── route_samples.py     Échantillon d'itinéraires à contrôler dans QGIS
│   └── synthetic.py         Données fictives pour les tests
├── scripts/                 Mission 1 : 01 douars et points candidats, 02 limites et test point → commune
├── ingestion/               hcp/ profilage du classeur · osm/ extraction · services/ fusion listes officielles + OSM
├── data/processed/          Sorties Mission 1 versionnées : douars.csv, douar_matching.csv, douars.gpkg, communes.gpkg,
│                            hcp_declared_distances.csv, qa_report.md
├── data/review/             Fichier de revue manuelle des douars (QGIS)
├── tests/                   22 tests pytest (cas à réponse connue, défauts signalés, cohérence moteur / pipeline…)
├── docs/README_member1.md   Méthode et dictionnaire de la Mission 1
├── config.yaml              Paramètres (hypothèses de travail, pas des normes)
├── docker-compose.yml       PostgreSQL 16 + PostGIS 3.4 en local · .env.example
└── requirements.txt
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

## Application

| Page | Contenu |
|---|---|
| Vue régionale | 4 indicateurs (population des douars, douars, RAI Proxy, couverture), carte par commune avec un indicateur à la fois (éducation, santé, route, population, couverture), comparaison par province, 5 communes les moins bien desservies |
| Carte | Région → province → commune → douar ; couches éducation, santé, douars, routes (selon le zoom), accessibilité (points et surface continue), relief, limites ; fiche douar (distances HCP déclarées et calculées, itinéraire réseau) ; fiche établissement |
| Accessibilité | Service (éducation, santé, route), méthode (vol d'oiseau / réseau), seuil ; douars au-delà du seuil, population concernée, 5 pires douars, table paginée |
| Résilience | Fermeture simulée d'un tronçon : population affectée, douars déconnectés, allongement, itinéraire alternatif par douar |
| Données | Couverture, anomalies (paginées), sources, méthodologie, contrôles du pipeline |
| Simulation | Proposition de liaison routière, distances avant/après et habitants nouvellement à portée du service choisi |
| Optimisation | Module prévu pour une phase ultérieure |

Fonds : imagerie et cartes Esri, relief et vue 3D AWS Terrain Tiles. Serveur local (`127.0.0.1`).

## Indicateurs et méthode

- **Distance HCP (déclarée)** : distances du RGPH 2024 par douar (méthode non documentée dans le classeur).
- **Distance réseau** : raccordement du point du douar au sommet routier le plus proche (≤ 3 km), puis plus court chemin sur les routes éligibles jusqu'à l'établissement le plus proche. Mode route, sentiers exclus.
- **Vol d'oiseau** : ligne droite vers l'établissement ou la route éligible la plus proche.
- **RAI Proxy** : part de la population des douars localisés à moins de 2 km d'une route éligible. Indicateur territorial, **non officiel** ; pas de score par douar. L'application compte actuellement les pistes (≈ 100 %) ; la définition « route revêtue » doit la remplacer (analyse pilote à Chefchaouen : 57 % selon OSM ; 49 % selon les distances déclarées au HCP, recalculé ici : 48,7 %).
- **Surface d'accessibilité** : même règle appliquée à chaque cellule (~330 m) ; ce n'est pas une population.
- **Résilience** : retrait d'un tronçon et recalcul exact ; le moteur reproduit les distances du pipeline (écart 0 m vérifié sur la région).
- **Seuils** 3 km (école) et 5 km (santé) : paramètres d'analyse, pas des normes.

## Données et confidentialité

- Les coordonnées officielles des douars sont confidentielles : uniquement en local dans `data/raw/confidential/` ; le pipeline les lit via `real.mission1.official_coordinates` (CRS configurable, arrêt si CRS faux ou codes absents, messages sans valeurs).
- Un douar sans coordonnées n'est **jamais** placé sur un centroïde de commune : il est exclu et compté.
- Publication proposée : résultats **agrégés par commune** uniquement.
- Avant tout push : `git status`, jamais de `git add -f` sur `data/`.

## Profilage du classeur HCP (local)

- HCP — RGPH 2024, population et ménages par douar (région TTA) : conditions de réutilisation à confirmer.
- OpenStreetMap (Geofabrik, Overpass) : © contributeurs OpenStreetMap, ODbL.
- GeoNames : CC BY 4.0 · limites communales et points candidats : dépôt `zkousama/morocco-communes` (ODbL / CC BY).
- Listes officielles des établissements scolaires et de santé : data.gov.ma (ODbL).
- Fonds de carte : Esri (attribution affichée) ; relief : AWS Terrain Tiles.
- Code : aucune licence n'est encore définie dans ce dépôt (à décider par l'équipe).

Écrit `docs/hcp_data_profile.generated.md` (ignoré par Git) : feuilles, ligne d'en-tête détectée (hypothèse à vérifier), colonnes, types, nuls, doublons, lignes de total, clés candidates, colonnes évoquant des coordonnées, SHA-256 du fichier. **Aucune valeur de cellule** par défaut (`--examples N` pour en ajouter). Le classeur n'est jamais modifié. Relire le rapport avant de le partager : noms de colonnes et totaux y figurent.

</details>
