# Données RifAccess

## Résultat du pilote Tanger-Assilah

Relevé du 30 novembre 2026. L’exécution privée porte les mentions `REEL` et `official_coordinates`. Les 149 douars ont chacun un trajet calculé vers une école et un service de santé. Deux points HCP se trouvent à environ 60 m et 392 m du polygone externe de leur commune. Le pilote conserve les coordonnées et rattachements officiels du HCP. Les données OSM proviennent de l’extrait Geofabrik du 28 novembre. La zone de recherche couvre les neuf communes rurales et une marge de 5 km.

Sur le poste de travail, ouvrir `data/confidential/tanger_assilah_pilot/itineraire.html` pour voir un trajet scolaire avec ses raccordements. Le GeoPackage `analytics/route_samples.gpkg` de ce même dossier contient 15 exemples pour QGIS. La couche `exceptions` de `review.gpkg` documente les deux écarts de limites cartographiques. Les fichiers détaillés restent locaux et exclus de Git.

Avant une présentation, contrôler quelques parcours et l’activité des établissements. Le tableau de bord local affiche ces résultats sous le libellé « Pilote Tanger-Assilah ». Pour étendre le calcul à la région, compléter les coordonnées et extraire le réseau et les services sur la nouvelle emprise. Les sections suivantes documentent les entrées et l’état initial.

**État local du 29 novembre 2026.** Trois ensembles coexistent dans ce dossier. Mission 1 a déjà produit le registre régional et les communes. Deux classeurs HCP sont disponibles en local. Les sorties actuellement chargées par l’application viennent d’une exécution de démonstration du 28 novembre.

## Les classeurs récemment déposés

| Source locale dans `data/confidential/` | Vérification | Conséquence pour la reprise |
| --- | --- | --- |
| Classeur « Population et ménages par douar » du RGPH 2024 | Les feuilles population et ménages contiennent chacune 3 017 lignes identifiées. Le préfixe SHA-256 correspond à celui du rapport Mission 1 (`9602db7adcc69c3c`). | Le registre traité existe déjà dans `processed/douars.csv`. On peut utiliser le classeur comme source de reproduction. |
| `XY_Douars_Tanger Assilah.xlsx` | 149 codes distincts lus, tous présents dans le registre régional. Le rapport Mission 1 recense 149 douars pour Tanger-Assilah. | Lot intégré au pilote en WGS84. Les 149 codes ont une position officielle et deux écarts aux polygones externes sont documentés. |

Les fichiers bruts et les coordonnées officielles restent locaux. Les noms de dossiers sont importants : les classeurs sont actuellement dans `data/confidential/`, tandis que plusieurs exemples historiques utilisent `data/raw/`. Le premier script accepte le chemin du classeur via `--xlsx`.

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
| `analytics/` | Distances aux services et aux routes, population exposée, RAI Proxy, `quality_report.csv` et `run_metadata.json`. Les sorties locales portent la mention `SYNTHETIQUE`. |

## Quelle couverture est déjà disponible ?

Le registre couvre **3 017 douars, 129 communes et 8 provinces ou préfectures** de Tanger-Tétouan-Al Hoceïma. Sur ces 3 017 douars, Mission 1 a retenu 2 237 points candidats (2 020 probables et 217 approximatifs). Les 780 autres sont sans point retenu. Les distances déclarées par le HCP sont disponibles pour 2 430 douars. Ces chiffres décrivent Mission 1, avant intégration du fichier XY. [Rapport qualité régional](processed/qa_report.md)

La jointure de population se fait par `douar_id` sur **13 caractères**, en conservant les zéros initiaux. Le code communal du registre est `commune_code_7`. Un rapprochement sur le nom peut confondre des douars homonymes.

## Du brut au tableau de bord

1. **Registre et géométrie.** [01_build_douars.py](../scripts/01_build_douars.py) lit le classeur HCP et les points candidats. [02_communes_and_spatial_check.py](../scripts/02_communes_and_spatial_check.py) prépare les limites et contrôle l’appartenance des points aux communes. Les commandes et les paramètres figurent dans le [guide Mission 1](../docs/README_member1.md).
2. **Routes et services.** [extract_osm.py](../ingestion/osm/extract_osm.py) transforme l’extrait OSM du Maroc en `raw/osm/roads.gpkg` et `raw/osm/facilities.gpkg`. [merge_official.py](../ingestion/services/merge_official.py) rapproche les établissements OSM des listes officielles disponibles pour Chefchaouen et écrit `raw/services/facilities.gpkg`. Ces chemins concernent le calcul régional. Le pilote dispose de son propre extrait OSM et de ses GeoPackages dans son dossier privé.
3. **Calcul.** [Le pipeline](../rifaccess/pipeline.py) lit les chemins et le mode de [config.yaml](../config.yaml), prépare les tables géographiques puis les indicateurs. Une exécution réécrit les sorties du mode précédent si les chemins sont identiques. Vérifier le mode dans les métadonnées de l’exécution et la couverture dans le rapport qualité.
4. **Affichage.** L’[application](../app/README.md) lit les sorties sur disque au démarrage. Les fichiers privés restent hors du répertoire web.

## Continuer après le pilote

Pour étendre le calcul, établir le registre du nouveau périmètre, obtenir les coordonnées officielles correspondantes et extraire ses routes et établissements. Le fichier XY de Tanger-Assilah couvre uniquement ses 149 douars. Donner à chaque calcul ses propres chemins de sortie et vérifier la couverture de population ainsi que la connectivité avant de comparer les territoires.

[Vue d’ensemble du projet](../README.md) · [Guide de l’application](../app/README.md)
