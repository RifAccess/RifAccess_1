# Données RifAccess · Sources, calcul et vérification

## Résultat du pilote Tanger-Assilah

Relevé du 30 novembre 2026. L’exécution privée porte les mentions `REEL` et `official_coordinates`. Les 149 douars ont chacun un trajet calculé vers une école et un service de santé. Deux points HCP se trouvent à environ 60 m et 392 m du polygone externe de leur commune. Le pilote conserve les coordonnées et rattachements officiels du HCP. Les données OSM proviennent de l’extrait Geofabrik du 28 novembre. La zone de recherche couvre les neuf communes rurales et une marge de 5 km.

Sur le poste de travail, ouvrir `data/confidential/tanger_assilah_pilot/itineraire.html` pour voir un trajet scolaire avec ses raccordements. Le GeoPackage `analytics/route_samples.gpkg` de ce même dossier contient 15 exemples pour QGIS. La couche `exceptions` de `review.gpkg` documente les deux écarts de limites cartographiques. Les fichiers détaillés restent locaux et exclus de Git.

Avant une présentation, contrôler quelques parcours et l’activité des établissements. Le tableau de bord local affiche ces résultats sous le libellé « Pilote Tanger-Assilah ». Pour étendre le calcul à la région, compléter les coordonnées et extraire le réseau et les services sur la nouvelle emprise. Les sections suivantes documentent les entrées et l’état initial.

Le dossier standard et le dossier pilote peuvent coexister sur le même poste. Pour identifier le calcul affiché, vérifier le jeu et le mode dans les métadonnées de l’application.

## Les classeurs récemment déposés

| Source locale dans `data/confidential/` | Vérification | Conséquence pour la reprise |
| --- | --- | --- |
| Classeur « Population et ménages par douar » du RGPH 2024 | Les feuilles population et ménages contiennent chacune 3 017 lignes identifiées. Le préfixe SHA-256 correspond à celui du rapport Mission 1 (`9602db7adcc69c3c`). | Le registre traité existe déjà dans `processed/douars.csv`. On peut utiliser le classeur comme source de reproduction. |
| `XY_Douars_Tanger Assilah.xlsx` | 149 codes distincts lus, tous présents dans le registre régional. Le rapport Mission 1 recense 149 douars pour Tanger-Assilah. | Lot intégré au pilote en WGS84. Les 149 codes ont une position officielle et deux écarts aux polygones externes sont documentés. |

Les fichiers bruts et les coordonnées officielles restent locaux. Les noms de dossiers sont importants : les classeurs sont actuellement dans `data/confidential/`, tandis que plusieurs exemples historiques utilisent `data/raw/`. Le premier script accepte le chemin du classeur via `--xlsx`.

## Structure des données

**Dans le dépôt public**, les fichiers suivants permettent de retrouver le registre régional, ses contrôles et les cas à revoir.

```text
data/
├── processed/
│   ├── douars.csv                   Registre régional de population
│   ├── douar_matching.csv           Correspondances et statuts des points candidats
│   ├── douars.gpkg                  Géométries des points candidats retenus
│   ├── communes.gpkg                Limites administratives
│   ├── hcp_declared_distances.csv   Distances déclarées dans la source HCP
│   └── qa_report.md                 Bilan des contrôles du registre
├── review/
│   └── douar_review.csv             Cas de rapprochement à examiner
└── README.md                        Sources, reproduction et vérification des calculs
```

**Sur le poste pilote**, les classeurs bruts restent dans `data/confidential/`. L’arborescence ci-dessous situe les principaux fichiers du calcul réel. Pour vérifier une valeur affichée par le tableau de bord de Tanger-Assilah, utiliser le dossier `analytics/` de cette exécution.

```text
data/confidential/tanger_assilah_pilot/
├── config.yaml          Paramètres et chemins propres au pilote
├── prepare.py           Préparation du lot Tanger-Assilah
├── register.csv         Registre des 149 douars du périmètre
├── osm/                 Réseau et établissements extraits d’OpenStreetMap
├── staging/             Tables intermédiaires de préparation
├── core/                Couches géographiques des douars, voies et établissements
├── analytics/           Distances calculées, indicateurs, contrôles et métadonnées
├── review.gpkg          Contrôle spatial des positions officielles
└── itineraire.html      Exemple de parcours consultable localement
```

## Que contient chaque dossier ?

| Dossier sous `data/` | Présence et usage |
| --- | --- |
| `confidential/` | Les deux classeurs bruts ci-dessus, ignorés par Git. |
| `external/morocco-communes/` | Copie locale du dépôt tiers. Il fournit les limites communales, des références de codes et les points candidats issus d’OSM/GeoNames. |
| `processed/` | Livrables Mission 1 suivis par Git. `douars.csv` est le registre de population. `douar_matching.csv` contient les correspondances et leur statut. `douars.gpkg` contient les points candidats exploitables. `communes.gpkg` fournit les polygones. `hcp_declared_distances.csv` contient les distances déclarées par le HCP. `qa_report.md` résume les contrôles. |
| `review/` | `douar_review.csv` rassemble les cas à examiner dans QGIS. |
| `raw/` | Emplacements attendus pour les entrées du réseau et des établissements. Ce dossier est absent de cette copie à la date du relevé. |
| `synthetic/` | Entrées de démonstration générées pour exercer le pipeline. |
| `staging/` | Table intermédiaire `stg_douars.csv`. |
| `core/` | Tables géographiques utilisées par l’API : `dim_douar.gpkg`, `dim_facility.gpkg`, `dim_road.gpkg`. |
| `analytics/` | Distances aux services et aux routes, population exposée, RAI Proxy, `quality_report.csv` et `run_metadata.json`. Le mode est enregistré dans `run_metadata.json`. Les résultats de Tanger-Assilah se trouvent dans le dossier analytique du pilote. |

## Quelle couverture est déjà disponible ?

Le registre couvre **3 017 douars, 129 communes et 8 provinces ou préfectures** de Tanger-Tétouan-Al Hoceïma. Sur ces 3 017 douars, Mission 1 a retenu 2 237 points candidats (2 020 probables et 217 approximatifs). Les 780 autres sont sans point retenu. Les distances déclarées par le HCP sont disponibles pour 2 430 douars. Ces chiffres décrivent Mission 1, avant intégration du fichier XY. [Rapport qualité régional](processed/qa_report.md)

La jointure de population se fait par `douar_id` sur **13 caractères**, en conservant les zéros initiaux. Le code communal du registre est `commune_code_7`. Un rapprochement sur le nom peut confondre des douars homonymes.

## Du brut au tableau de bord

1. **Registre et géométrie.** [01_build_douars.py](../scripts/01_build_douars.py) lit le classeur HCP et les points candidats. [02_communes_and_spatial_check.py](../scripts/02_communes_and_spatial_check.py) prépare les limites et contrôle l’appartenance des points aux communes. Les commandes et les paramètres figurent dans le [guide Mission 1](../docs/README_member1.md).
2. **Routes et services.** [extract_osm.py](../ingestion/osm/extract_osm.py) transforme l’extrait OSM du Maroc en `raw/osm/roads.gpkg` et `raw/osm/facilities.gpkg`. [merge_official.py](../ingestion/services/merge_official.py) rapproche les établissements OSM des listes officielles disponibles pour Chefchaouen et écrit `raw/services/facilities.gpkg`. Ces chemins concernent le calcul régional. Le pilote dispose de son propre extrait OSM et de ses GeoPackages dans son dossier privé.
3. **Calcul.** [Le pipeline](../rifaccess/pipeline.py) lit les chemins et le mode de [config.yaml](../config.yaml), prépare les tables géographiques puis les indicateurs. Une exécution réécrit les sorties du mode précédent si les chemins sont identiques. Vérifier le mode dans les métadonnées de l’exécution et la couverture dans le rapport qualité.
4. **Affichage.** L’[application](../app/README.md) lit les sorties sur disque au démarrage. Les fichiers privés restent hors du répertoire web.

## Reproduire le calcul du pilote

Pour consulter des résultats déjà préparés, passer directement au [démarrage de l’application](../app/README.md). Pour les recalculer, travailler depuis la racine du dépôt avec l’environnement Python installé. Les commandes ci-dessous reprennent les entrées du calcul du **30 novembre 2026**. Elles nécessitent le lot local du pilote, son script de préparation, les classeurs sources, les références régionales et l’extrait OSM correspondant. Les scripts placés dans le dossier privé accompagnent ce lot. Les étapes de calcul réécrivent ses sorties.

```powershell
$p = "data/confidential/tanger_assilah_pilot"
$py = ".\.venv\Scripts\python.exe"
& $py "$p/prepare.py"
& $py ingestion/osm/extract_osm.py "$p/osm/morocco-261128.osm.pbf" --area "$p/communes.gpkg" --out "$p/osm"
& $py -m rifaccess.pipeline --config "$p/config.yaml"
& $py -m rifaccess.route_samples --config "$p/config.yaml" --service school --n 5
& $py "$p/render_example.py"
```

Le script de préparation constitue le registre pilote et les couches de contrôle. L’extraction sélectionne les voies et établissements dans les neuf communes avec une marge de 5 km. Le pipeline construit les tables géographiques et analytiques. Les deux dernières commandes préparent une revue visuelle dans QGIS et un exemple HTML local. Après régénération, relancer l’API pour charger ce calcul. Pour retracer la source routière de référence, le MD5 de l’extrait Geofabrik du 28 novembre est `216ba7cae25142c06a352baf4c145e0a`.

## Dictionnaire des résultats

Les chemins suivants sont relatifs au dossier de l’exécution choisie. Pour le pilote réel, le préfixe est `data/confidential/tanger_assilah_pilot/`.

| Fichier | Unité d’observation | Usage |
| --- | --- | --- |
| `staging/stg_douars.csv` | Une ligne par douar du registre préparé | Examiner les clés, la population et les drapeaux de qualité avant le calcul spatial. |
| `core/dim_douar.gpkg` | Un douar | Relier `douar_key`, population, géométrie et statut `analysable`. |
| `core/dim_road.gpkg` et `core/dim_facility.gpkg` | Un tronçon ou un établissement | Identifier les voies éligibles et les destinations par type de service. |
| `analytics/fact_accessibility.csv` | Un couple douar analysable–type de service étudié | Comparer les distances et les établissements les plus proches. Dans ce pilote, 149 × 2 = 298 lignes. |
| `analytics/fact_distance_to_road.csv` | Un douar analysable | Mesurer la distance directe à la géométrie de la voie éligible la plus proche. |
| `analytics/fact_exposed_population.csv` | Un service et son seuil configuré | Lire la population au-delà du seuil, le dénominateur valide et les effectifs sans distance. |
| `analytics/fact_rai_proxy.csv` | Un seuil de proximité routière | Lire le pourcentage, la population au dénominateur et sa couverture. |
| `analytics/quality_report.csv` et `analytics/run_metadata.json` | Un contrôle ou une exécution | Identifier les anomalies, la date, la projection, les paramètres et la connectivité du graphe. |

### Lire une ligne d’accessibilité

- `straight_distance_m` mesure la distance directe vers la destination géographiquement la plus proche. `network_distance_m` additionne le raccordement du douar, le chemin sur le réseau et le raccordement au service. Les colonnes `nearest_facility_direct` et `nearest_facility_network` permettent de vérifier si les destinations coïncident.
- `gap_m` est la différence réseau moins distance directe. `detour_ratio` est le quotient réseau/direct. Le pilote calcule ce ratio pour une distance directe d’au moins **500 m** afin de limiter l’effet des très petits dénominateurs.
- `network_status` vaut `ok` si un chemin existe, `no_road_within_tolerance` si le douar dépasse la tolérance de raccordement, ou `unreachable` si aucun service admissible n’est joignable depuis son sommet. Une distance absente reste inconnue. Le calcul de population exposée retient les distances valides strictement supérieures au seuil.

Les coordonnées officielles d’entrée sont en WGS84. Le pilote projette les géométries en **EPSG:32630** pour calculer les longueurs en mètres. La tolérance maximale de raccordement à un sommet est de **3 000 m**. Elle est distincte du seuil d’accès à un service. Le graphe de référence compte **209 766 sommets, 221 721 arêtes et 25 composantes connexes**. Un réseau peut avoir plusieurs composantes tout en offrant un chemin vers chaque type de service pour tous les douars du pilote. [Calcul des distances](../rifaccess/accessibility.py) · [Graphe routier](../rifaccess/network.py)

## Vérifier les résultats avant une restitution

Depuis la racine, ces commandes PowerShell lisent uniquement les sorties préparées.

```powershell
$analytics = "data/confidential/tanger_assilah_pilot/analytics"
$run = Get-Content "$analytics/run_metadata.json" -Raw | ConvertFrom-Json
$run | Select-Object data_mode, coordinates_source, crs_work, graph_connected_components
$rows = Import-Csv "$analytics/fact_accessibility.csv"
$rows | Group-Object service_type, network_status | Select-Object Name, Count
Import-Csv "$analytics/fact_exposed_population.csv" |
    Select-Object service_type, threshold_m, exposed_population, n_douars_valid
```

| Contrôle sur le calcul de référence | Résultat attendu |
| --- | --- |
| Origine et positions | `REEL` et `official_coordinates` |
| Distances valides | 149 lignes `school, ok` et 149 lignes `health, ok` |
| Population au-delà de 3 km d’une école | 41 256 habitants, sur 149 douars avec distance valide |
| Population au-delà de 5 km des soins | 80 241 habitants, sur 149 douars avec distance valide |

Le seuil de **5 km pour l’école** utilisé dans la capture de l’application est un filtre interactif. Le CSV d’exposition enregistre le seuil scolaire configuré de **3 km**. Pour retrouver les **17 691 habitants** de la capture, retenir les lignes scolaires où `network_distance_m > 5000` et sommer la population des douars correspondants. Chaque douar compte une seule fois.

Pour une vérification cartographique, superposer dans QGIS les routes, les raccordements et les services de `analytics/route_samples.gpkg`. Consulter aussi la couche `exceptions` de `review.gpkg`. Les statuts historiques de rapprochement Mission 1 décrivent les **points candidats**. Pour évaluer les **points officiels** de Tanger-Assilah, utiliser le contrôle spatial du lot pilote. La présence d’un service dans OSM documente une destination cartographiée ; les horaires, la capacité et la praticabilité nécessitent une vérification de terrain.

## Préparer les éléments publics

Le registre régional traité, son rapport qualité, les agrégats du pilote et les captures du tableau de bord documentent le projet. Conserver les livraisons sources (classeurs HCP, fichiers XY bruts, extraits de travail) dans les emplacements locaux prévus. Pour partager un résultat, indiquer le territoire, la date du calcul, le service, l’unité et le seuil. Attribuer les routes et les services du pilote à © contributeurs OpenStreetMap, ODbL. [Règles d’exclusion Git](../.gitignore) · [Présentation des résultats](../README.md)

## Continuer après le pilote

Pour étendre le calcul, établir le registre du nouveau périmètre, obtenir les coordonnées officielles correspondantes et extraire ses routes et établissements. Le fichier XY de Tanger-Assilah couvre uniquement ses 149 douars. Donner à chaque calcul ses propres chemins de sortie et vérifier la couverture de population ainsi que la connectivité avant de comparer les territoires.

[Vue d’ensemble du projet](../README.md) · [Guide de l’application](../app/README.md)
