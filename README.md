# RifAccess

Mesure de l'accès des douars ruraux de la région Tanger-Tétouan-Al Hoceïma aux routes, aux écoles et aux centres de santé.

Projet réalisé pour le Datathon Data-Territoires 2026 du HCP, thématique 09 (indice d'accès rural).

Le rapport (10 pages) et la présentation (10 slides) sont dans [`livrables/`](livrables/). L'application est en ligne sur https://rifaccess.com.

![Vue régionale](docs/images/regionale.png)

## À propos

L'indice d'accès rural (RAI, ODD 9.1.1) mesure la part de la population rurale qui vit à moins de 2 km d'une route praticable toute l'année. Il ne dit rien de l'accès aux services. RifAccess calcule le RAI à partir des distances déclarées au RGPH 2024, puis ajoute pour chaque douar la distance par la route jusqu'à l'école et au centre de santé les plus proches, à partir d'OpenStreetMap.

Le projet comprend un pipeline de calcul en Python et un tableau de bord web pour explorer les résultats et tester des scénarios.

## Fonctionnalités

- **Vue régionale** : indicateurs par commune et par province (route goudronnée, distance aux soins, population, couverture des données)
- **Carte** : recherche d'un douar, fiche détaillée, itinéraire vers l'école et le centre de santé les plus proches
- **Accessibilité** : douars et population au-delà d'un seuil de distance, par la route ou à vol d'oiseau
- **Simulation** : effet d'une nouvelle liaison routière sur l'accès aux services
- **Résilience** : conséquences de la fermeture d'une route
- **Données** : couverture, anomalies, sources et méthode

| Accessibilité | Itinéraire |
| --- | --- |
| ![Accessibilité](docs/images/accessibilite.png) | ![Itinéraire](docs/images/itineraire.png) |
| **Résilience** | **Simulation** |
| ![Résilience](docs/images/resilience-coupure.png) | ![Simulation](docs/images/simulation-liaison.png) |

## Résultats

Calcul du 8 décembre 2026 sur les 3 017 douars ruraux de la région (1 382 463 habitants).

| Province | Douars | Population | Route goudronnée à moins de 2 km | Centre de santé à plus de 5 km | Centre de santé à plus de 10 km |
| --- | ---: | ---: | ---: | ---: | ---: |
| Chefchaouen | 792 | 349 519 | 48,7 % | 72,1 % | 41,2 % |
| Al Hoceïma | 559 | 232 362 | 57,2 % | 67,4 % | 36,9 % |
| M'diq-Fnideq | 18 | 12 702 | 76,0 % | 38,7 % | 22,0 % |
| Ouezzane | 509 | 197 964 | 79,3 % | 68,4 % | 31,6 % |
| Tétouan | 406 | 171 854 | 79,4 % | 53,8 % | 30,2 % |
| Larache | 439 | 233 041 | 79,5 % | 71,1 % | 37,2 % |
| Fahs-Anjra | 145 | 95 675 | 88,0 % | 62,5 % | 26,9 % |
| Tanger-Assilah | 149 | 89 346 | 96,9 % | 55,5 % | 14,4 % |
| **Région** | **3 017** | **1 382 463** | **69,7 %** | **66,3 %** | **34,1 %** |

Parts de population calculées sur les distances déclarées au RGPH 2024 (2 430 douars dont les données ménages sont publiées). Détail par commune : [communes_acces.csv](data/results/communes_acces.csv).

- Le RAI de la région est de 69,7 %. Calculé avec OpenStreetMap en comptant les pistes, il monte à 99,96 % : presque tous les douars ont une voie à proximité, mais elle n'est pas forcément goudronnée.
- Communes les moins desservies par une route goudronnée : Ouaouzgane (11,5 %), Issaguen (11,7 %) et Iounane (12,5 %).
- Communes les plus éloignées d'un centre de santé : M'tioua (94,2 % de la population à plus de 10 km), Bni Bouchibet (82,7 %) et Souk L'qolla (74,7 %).

Exemples tirés du tableau de bord :

- Le douar إغران (Tamorot, 1 243 habitants) est à 70 m d'une voie carrossable, mais à 9 km par la route du centre de santé de Tamorot.
- Fermer la RP4111 (16 km, commune de Bni Selmane) touche 13 858 habitants : 16 douars n'ont plus d'accès aux soins et 15 voient leur trajet s'allonger de 11,3 km en moyenne.
- Une liaison de 2,5 km près d'إغران rapproche 4 douars (5 336 habitants) d'un centre de santé.

## Installation

Prérequis : Python 3.11 ou plus récent, Git.

```bash
git clone https://github.com/RifAccess/RifAccess_1.git
cd RifAccess_1
python -m venv .venv
source .venv/bin/activate          # Windows : .venv\Scripts\activate
pip install -r requirements.txt

# limites communales (dépôt externe)
git clone https://github.com/zkousama/morocco-communes.git data/external/morocco-communes
git -C data/external/morocco-communes checkout 4ec3633
```

## Utilisation

Calculer les indicateurs (environ une minute) :

```bash
python ingestion/osm/from_overpass.py data/raw/osm/overpass_tta_20261208.json.gz
python ingestion/services/merge_official.py
python -m rifaccess.pipeline
python scripts/03_synthese_resultats.py
```

Lancer le tableau de bord :

```bash
python -m uvicorn app.api.main:app --port 8000
```

L'application est disponible sur http://127.0.0.1:8000. Le détail des écrans et de l'API est dans [app/README.md](app/README.md).

Lancer les tests :

```bash
pytest -q
```

### Déployer sur Vercel

Importer le dépôt dans Vercel, sans autre réglage. `pyproject.toml` indique le point d'entrée FastAPI et les dépendances de l'application ; pendant le build, `scripts/vercel_build.py` télécharge les limites communales et recalcule les indicateurs avec les commandes ci-dessus, en un peu plus d'une minute. Au premier appel, le moteur de scénarios se prépare en une dizaine de secondes.

## Données

| Données | Source | Licence |
| --- | --- | --- |
| Population, ménages et distances déclarées par douar | HCP, RGPH 2024 | À confirmer avec le HCP |
| Routes, écoles, établissements de santé | OpenStreetMap, collecte Overpass du 8 décembre 2026 | ODbL |
| Écoles et établissements de santé de Chefchaouen | data.gov.ma (listes MENPS 2026 et MSPS 2025) | ODbL |
| Limites communales, positions des douars | morocco-communes, GeoNames | ODbL, CC BY 4.0 |

Toutes les données du calcul sont dans le dépôt, sauf les limites communales (dépôt externe, voir [Installation](#installation)). Les coordonnées officielles des douars de Tanger-Assilah transmises par le HCP sont confidentielles et ne sont pas versionnées. Plus de détails dans [data/README.md](data/README.md).

## Méthode

1. **Positions des douars** : 2 237 douars sur 3 017 (77 % de la population) sont placés grâce à un lieu OpenStreetMap ou GeoNames de même nom dans la même commune. Les autres ne sont pas localisés.
2. **Réseau routier** : les voies OpenStreetMap, de `trunk` à `track`, forment un graphe d'environ 2 millions de sommets.
3. **Distances** : pour chaque douar, plus court chemin (Dijkstra) jusqu'à l'école et à l'établissement de santé les plus proches.
4. **Agrégation** : résultats par commune et par province, comparés aux distances déclarées au RGPH 2024.
5. **Scénarios** : fermeture d'un tronçon ou ajout d'une liaison, avec recalcul des distances de tous les douars.

## Validation

Comparaison douar par douar entre la distance calculée et la distance déclarée au RGPH 2024 ([validation_hcp.csv](data/results/validation_hcp.csv)) :

| Comparaison | Douars | Spearman | Médiane calculée | Médiane RGPH |
| --- | ---: | ---: | ---: | ---: |
| Santé, Chefchaouen | 481 | 0,54 | 8,3 km | 10,0 km |
| Santé, autres provinces | 1 344 | -0,09 à 0,36 | 13,1 à 24,3 km | 5,9 à 8,1 km |
| École primaire, région | 1 825 | 0,02 | 5,4 km | 1,4 km |
| Collège, région | 1 825 | 0,42 | 5,4 km | 7,9 km |

- À Chefchaouen, où les listes officielles d'établissements sont disponibles, les distances calculées sont cohérentes avec celles du recensement.
- Ailleurs, OpenStreetMap ne contient qu'une partie des centres de santé, donc les distances calculées sont surestimées. Pour la santé, on garde la distance déclarée au RGPH comme référence (indicateur « Santé HCP » dans l'application).
- Les unités satellites des écoles primaires ne figurent dans aucune source ouverte, d'où l'écart sur le primaire.
- Sur Tanger-Assilah, nos positions donnent des médianes proches de celles obtenues avec les coordonnées officielles du HCP : 3,64 km contre 3,55 km pour l'école, 14,57 km contre 14,54 km pour la santé.

## Limites

- Les résultats sont des distances, pas des temps de trajet : les vitesses et la pente ne sont pas prises en compte.
- Les positions des douars sont approximatives et restent à confirmer.
- Toutes les voies retenues sont considérées praticables toute l'année.
- L'ouverture et la capacité des établissements ne sont pas vérifiées.

## Structure du dépôt

```
app/          tableau de bord (API FastAPI + interface MapLibre)
rifaccess/    pipeline : graphe routier, distances, indicateurs, scénarios
ingestion/    préparation des sources (HCP, OpenStreetMap, listes officielles)
scripts/      registre des douars, limites communales, synthèse des résultats
data/         données d'entrée et résultats
docs/         documentation et captures d'écran
livrables/    rapport et présentation du datathon (PDF)
tests/        tests (pytest)
config.yaml   paramètres du calcul
```

## Technologies

Python (pandas, GeoPandas, Shapely, SciPy, NetworkX), FastAPI, MapLibre GL JS. Pas de build front-end. PostGIS en option (`docker-compose.yml`).

## Licence

Pas encore de licence pour le code. Données OpenStreetMap © contributeurs OpenStreetMap, sous licence ODbL. Fonds de carte Esri, relief AWS Terrain Tiles. MapLibre GL JS (BSD-3), polices IBM Plex (SIL OFL).
