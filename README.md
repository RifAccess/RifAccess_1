# RifAccess

**Accès des douars ruraux aux routes, aux écoles et aux centres de santé — région Tanger-Tétouan-Al Hoceïma.**
Datathon Data-Territoires 2026 (HCP), thématique 09 · équipe **WDM** : Taoufiq Elmahrouk (chef d'équipe), Zakaria Lechguer, Ahmed Ait Bargach.

Le RAI (ODD 9.1.1) mesure la proximité d'une route, pas l'accès aux services. RifAccess le complète : distances (et, dans l'analyse pilote, temps de marche) depuis chaque douar vers l'école et l'établissement de santé les plus proches, agrégées par commune, avec une application cartographique d'aide à la décision.

> **Résultats provisoires.** Les points des douars sont des candidats (appariement de noms, non validés) ; les établissements viennent des listes officielles à Chefchaouen et d'OpenStreetMap ailleurs. Aucun chiffre de ce dépôt n'est un résultat de terrain validé.

## État d'avancement (30 novembre 2026)

| Composante | État |
|---|---|
| Base douars RGPH 2024 (8 provinces, **3 017 douars, 1 382 463 habitants**) | fait |
| Localisation des douars : **2 237 / 3 017** (74 %, 77 % de la population) par appariement de noms OSM / GeoNames ; 780 sans point | fait (provisoire) |
| Réseau routier OSM, écoles et santé (listes officielles à Chefchaouen, OSM ailleurs) | fait |
| Pipeline reproductible Raw → Staging → Core → Analytics, 22 tests, PostGIS | fait |
| Indicateurs : distance directe / réseau, détour, RAI Proxy, population exposée, surface d'accessibilité | fait |
| Application : vue régionale, carte, accessibilité, résilience (calcul réel), données | fait |
| Coordonnées officielles (Tanger-Assilah) | branchement prêt, à alimenter |
| RAI sur « route revêtue » dans l'application (aujourd'hui pistes comprises) | à faire |
| Temps de marche (MNT Copernicus 30 m), scénarios d'implantation dans l'application | à faire |
| Simulation et optimisation dans l'application | écrans présents, non calculés |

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

Non versionnés (`.gitignore`) : `data/raw/` (classeur HCP, coordonnées confidentielles, extrait OSM), `data/external/`, sorties `data/staging`, `data/core`, `data/analytics`, `.env`.

## Application

| Page | Contenu |
|---|---|
| Vue régionale | 4 indicateurs (population des douars, douars, RAI Proxy, couverture), carte par commune avec un indicateur à la fois (éducation, santé, route, population, couverture), comparaison par province, 5 communes les moins bien desservies |
| Carte | Région → province → commune → douar ; couches éducation, santé, douars, routes (selon le zoom), accessibilité (points et surface continue), relief, limites ; fiche douar (distances HCP déclarées et calculées, itinéraire réseau) ; fiche établissement |
| Accessibilité | Service (éducation, santé, route), méthode (vol d'oiseau / réseau), seuil ; douars au-delà du seuil, population concernée, 5 pires douars, table paginée |
| Résilience | Fermeture simulée d'un tronçon : population affectée, douars déconnectés, allongement, itinéraire alternatif par douar |
| Données | Couverture, anomalies (paginées), sources, méthodologie, contrôles du pipeline |
| Simulation, Optimisation | Étapes présentées, **non calculées** (aucun résultat fictif) |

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

## Limites connues

- 26 % des douars sans localisation ; points candidats non validés (aucune revue QGIS « confirmed »).
- Positions des établissements officiels surtout « approximatif » (lieu du douar cité) ; listes officielles seulement à Chefchaouen, OSM incomplet ailleurs (santé surtout).
- Deux niveaux de données aux limites de Chefchaouen (officiel d'un côté, OSM de l'autre).
- Pas encore de temps de trajet dans l'application (vitesses non documentées) ; MNT pilote provisoire (~60 m).
- Les unités scolaires satellites ne sont pas en open data : l'accès à l'école primaire est surestimé.

## Prochaines étapes (d'ici le 4 décembre 2026)

1. Produire tous les résultats régionaux avec une seule chaîne de calcul ; aligner l'application sur « route revêtue ».
2. Intégrer les coordonnées officielles (Tanger-Assilah) et les scénarios d'implantation de centres de santé dans l'application.
3. Recalculer les temps de marche avec le MNT Copernicus 30 m ; analyse de sensibilité ; validation avec les distances HCP.
4. Rapport final, dépôt documenté, support de présentation.

## Sources et licences

- HCP — RGPH 2024, population et ménages par douar (région TTA) : conditions de réutilisation à confirmer.
- OpenStreetMap (Geofabrik, Overpass) : © contributeurs OpenStreetMap, ODbL.
- GeoNames : CC BY 4.0 · limites communales et points candidats : dépôt `zkousama/morocco-communes` (ODbL / CC BY).
- Listes officielles des établissements scolaires et de santé : data.gov.ma (ODbL).
- Fonds de carte : Esri (attribution affichée) ; relief : AWS Terrain Tiles.
- Code : aucune licence n'est encore définie dans ce dépôt (à décider par l'équipe).

Documentation détaillée : [docs/README_member1.md](docs/README_member1.md) · contrôles qualité : [data/processed/qa_report.md](data/processed/qa_report.md).
