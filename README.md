# RifAccess · L’accès aux routes, aux écoles et aux soins dans les douars de Tanger-Tétouan-Al Hoceïma

RifAccess mesure l’enclavement des 3 017 douars ruraux de la région Tanger-Tétouan-Al Hoceïma recensés au RGPH 2024. Le projet part de l’indice d’accès rural, le RAI de l’ODD 9.1.1, calculé sur les distances déclarées au recensement, puis ajoute ce que cet indice ne mesure pas : la distance par la route jusqu’à l’école et jusqu’aux soins. Le tableau de bord classe les communes, trace l’itinéraire d’un douar, simule la fermeture d’une route et chiffre l’effet d’une nouvelle liaison.

Thématique 09 du Datathon Data-Territoires 2026 du Haut-Commissariat au Plan.

![Vue régionale de RifAccess : part de la population à moins de 2 km d’une route goudronnée, par commune et par province](docs/images/regionale.png)

*Vue régionale. Part de la population rurale à moins de 2 km d’une route goudronnée selon les distances déclarées au RGPH 2024 : 69,7 % pour la région, 48,7 % à Chefchaouen, 96,9 % à Tanger-Assilah. Les hachures signalent une donnée indisponible.*

## Résultats

### Sept ruraux sur dix à moins de 2 km d’une route goudronnée

Le RAI rapporte la population rurale qui vit à moins de 2 km d’une route praticable toute l’année à la population rurale totale. Appliqué aux distances moyennes vers une route goudronnée déclarées au RGPH 2024, il atteint **69,7 %** dans la région. Le calcul porte sur les 2 430 douars dont le profil est publié ; les 587 autres relèvent du secret statistique.

Le même seuil appliqué à OpenStreetMap, en comptant toute voie carrossable et les pistes, donne **99,96 %**. La quasi-totalité de la population localisée a une voie à moins de 2 km ; près d’un tiers n’a pas de route goudronnée à cette distance.

| Province ou préfecture | Douars | Population | Route goudronnée à 2 km ou moins | Centre de santé à plus de 5 km | Centre de santé à plus de 10 km |
| --- | ---: | ---: | ---: | ---: | ---: |
| Chefchaouen | 792 | 349 519 | 48,7 % | 72,1 % | 41,2 % |
| Al Hoceïma | 559 | 232 362 | 57,2 % | 67,4 % | 36,9 % |
| M’diq-Fnideq | 18 | 12 702 | 76,0 % | 38,7 % | 22,0 % |
| Ouezzane | 509 | 197 964 | 79,3 % | 68,4 % | 31,6 % |
| Tétouan | 406 | 171 854 | 79,4 % | 53,8 % | 30,2 % |
| Larache | 439 | 233 041 | 79,5 % | 71,1 % | 37,2 % |
| Fahs-Anjra | 145 | 95 675 | 88,0 % | 62,5 % | 26,9 % |
| Tanger-Assilah | 149 | 89 346 | 96,9 % | 55,5 % | 14,4 % |
| **Région** | **3 017** | **1 382 463** | **69,7 %** | **66,3 %** | **34,1 %** |

*Parts de la population des douars au profil publié, d’après les distances moyennes déclarées au RGPH 2024. Population : ensemble des douars ruraux. Détail par commune : [communes_acces.csv](data/results/communes_acces.csv).*

### Un tiers de la population rurale à plus de 10 km d’un centre de santé

D’après les mêmes distances, 34,1 % de la population rurale vit à plus de 10 km d’un centre de santé et 66,3 % à plus de 5 km. Les communes les plus éloignées des soins sont M’tioua à Chefchaouen, avec 94,2 % de sa population au-delà de 10 km, Bni Bouchibet à Al Hoceïma, 82,7 %, et Souk L’qolla à Larache, 74,7 %. Pour la route goudronnée, les moins couvertes sont Ouaouzgane, 11,5 %, Issaguen, 11,7 %, et Iounane, 12,5 %.

### Par la route, à Chefchaouen

À Chefchaouen, les écoles et les établissements de santé viennent des listes officielles publiées sur data.gov.ma, placées grâce à OpenStreetMap. La distance calculée par la route y suit l’ordre des distances déclarées au recensement, avec une corrélation de rang de 0,54 sur 481 douars pour la santé. Au seuil de 5 km, **442 des 603 douars localisés**, soit **181 821 habitants**, sont plus loin d’un établissement de santé par la route : 67,1 % de la population localisée, pour 72,1 % au-delà de 5 km selon le RGPH 2024.

![Écran Accessibilité : douars de Chefchaouen à plus de 5 km d’un établissement de santé par la route](docs/images/accessibilite.png)

*Écran Accessibilité : Santé, Réseau routier, 5 km, province de Chefchaouen. Le douar le plus éloigné, الهوتة dans la commune de Tanaqoub, est à 37,8 km.*

Le douar **إغران**, commune de Tamorot, compte 1 243 habitants. Une voie carrossable passe à 70 m de son point, mais le centre de santé rural de Tamorot est à **9,04 km** par la route. Le RGPH 2024 déclare 12,0 km jusqu’au centre de santé et 4,0 km jusqu’à la route goudronnée. Être près d’une voie et être près d’un service sont deux mesures différentes.

![Fiche du douar إغران et itinéraire par la route jusqu’au centre de santé de Tamorot](docs/images/itineraire.png)

*Carte, fiche du douar et itinéraire vers les soins. Les établissements officiels de Tamorot sont placés au centre de la localité, d’où la même distance vers le lycée et vers le centre de santé.*

## Scénarios

**Fermer une route.** Dans **Résilience**, la fermeture de la RP4111, route goudronnée de 16,0 km qui dessert la commune de Bni Selmane à Chefchaouen, touche **13 858 habitants** pour l’accès aux soins. Seize douars, 5 825 habitants, n’ont plus aucun chemin vers un établissement de santé dans le réseau cartographié ; quinze voient leur trajet s’allonger de 11,3 km en moyenne.

![Résilience : fermeture de la RP4111 et douars qui perdent l’accès aux soins](docs/images/resilience-coupure.png)

**Ajouter une liaison.** Dans **Simulation**, une liaison de **2,50 km** entre إغران et la route située à l’est raccourcit le trajet vers les soins pour 4 douars, 5 336 habitants. إغران passe sous le seuil de 5 km : 1 243 habitants de plus à moins de 5 km d’un établissement de santé par la route. Le relief et le coût de construction restent à étudier.

![Simulation : liaison proposée près d’إغران et effet sur l’accès aux soins](docs/images/simulation-liaison.png)

## Validation

Chaque distance calculée par la route est comparée à la distance moyenne déclarée au RGPH 2024 pour le même douar. [validation_hcp.csv](data/results/validation_hcp.csv) donne la corrélation de rang de Spearman et les médianes par province.

| Contrôle | Résultat | Conséquence |
| --- | --- | --- |
| Santé à Chefchaouen, listes officielles | Spearman 0,54 sur 481 douars ; médianes 8,3 km par la route et 10,0 km déclarés | La distance par la route classe les douars comme le recensement. |
| Santé dans les sept autres provinces, OpenStreetMap seul | Spearman de −0,09 à 0,36 ; médianes 1,8 à 3,3 fois plus longues que les distances déclarées | OpenStreetMap recense 85 établissements de santé hors Chefchaouen, pour sept provinces ; la liste officielle de Chefchaouen en compte 56. Hors Chefchaouen, la distance par la route est un majorant : l’indicateur Santé HCP fait référence. |
| École primaire, région | Spearman 0,02 sur 1 825 douars ; médianes 5,4 km par la route et 1,4 km déclarés | Les unités satellites du primaire ne figurent ni dans OpenStreetMap ni dans les listes publiées. La distance déclarée reste la référence pour le primaire. |
| Positions des douars, Tanger-Assilah | Médianes de 3,64 km vers l’école et 14,57 km vers la santé avec 133 douars localisés par leur nom ; 3,55 km et 14,54 km avec les coordonnées officielles des 149 douars | Les positions candidates conviennent aux agrégats par commune. Un douar isolé peut être décalé. |
| Moteur de l’application | Écart maximal de 0 m entre les distances du moteur et celles du calcul, sur les 2 237 douars localisés | Fermetures et liaisons partent des mêmes distances que les tableaux de résultats. |

L’application affiche ces réserves à côté des chiffres concernés.

## Méthode

1. **Registre.** Le classeur RGPH 2024 du HCP donne la population, les ménages et les distances déclarées de 3 017 douars, identifiés par un code de 13 caractères. [Préparation du registre](docs/README_member1.md)
2. **Positions.** 2 237 douars, 77 % de la population, ont un point candidat issu d’OpenStreetMap ou de GeoNames : 2 020 retrouvés par leur nom, 217 placés de façon approximative. Les autres restent sans point et sont comptés ; aucun douar n’est placé au centre de sa commune.
3. **Réseau.** Les voies d’OpenStreetMap ont été collectées le 8 décembre 2026 par l’API Overpass sur la région et une marge de 5 km : 74 079 voies. Le graphe retient les classes de `trunk` à `track` et compte 2 029 802 sommets et 2 069 307 arêtes, en projection UTM 30N. Un douar ou un établissement se raccorde au sommet le plus proche, à 3 km au plus. [Graphe routier](rifaccess/network.py)
4. **Destinations.** À Chefchaouen, 155 écoles et 40 établissements de santé des listes officielles sont placés ; ailleurs, 1 216 écoles et 85 établissements de santé viennent d’OpenStreetMap. [Fusion des sources](ingestion/services/merge_official.py)
5. **Distances et indicateurs.** L’algorithme de Dijkstra donne, pour chaque douar, la plus courte distance par la route jusqu’à l’établissement le plus proche de chaque service. Les résultats sont agrégés par commune et par province ; aucun résultat publié ne descend au douar. [Distances](rifaccess/accessibility.py) · [Indicateurs](rifaccess/indicators.py) · [Synthèse](scripts/03_synthese_resultats.py)
6. **Scénarios.** Une fermeture retire des tronçons du graphe ; une liaison y ajoute une arête droite à double sens. Les distances sont recalculées exactement pour tous les douars. [Moteur de scénarios](rifaccess/resilience.py)

**Limites.** RifAccess mesure des distances, pas des temps : ni vitesse ni pente ne sont modélisées. Toute voie retenue est supposée praticable dans les deux sens. L’ouverture et la capacité des établissements ne sont pas vérifiées. Les positions des douars restent à confirmer, ce que rappelle l’interface.

## Reproduire le calcul

Le dépôt contient toutes les entrées du calcul de référence : registre traité, collecte OpenStreetMap du 8 décembre 2026 et listes officielles. Depuis la racine, avec Python 3.11 ou plus récent :

```bash
python -m venv .venv
source .venv/bin/activate                     # Windows : .venv\Scripts\activate
pip install -r requirements.txt
git clone https://github.com/zkousama/morocco-communes.git data/external/morocco-communes
git -C data/external/morocco-communes checkout 4ec3633
python ingestion/osm/from_overpass.py data/raw/osm/overpass_tta_20261208.json.gz
python ingestion/services/merge_official.py
python -m rifaccess.pipeline
python scripts/03_synthese_resultats.py
python -m uvicorn app.api.main:app --host 127.0.0.1 --port 8000
```

L’ensemble prend environ une minute. Ouvrir ensuite [le tableau de bord](http://127.0.0.1:8000/) ; [les métadonnées](http://127.0.0.1:8000/api/meta) indiquent `run.data_mode = REEL`, 3 017 douars recensés et 2 237 localisés. `pytest -q` lance les tests ; le test PostGIS est sauté sans base.

Pour une collecte OpenStreetMap plus récente, `python ingestion/osm/collect_overpass.py --out data/raw/osm/overpass_tta_AAAAMMJJ.json.gz` interroge l’API Overpass tuile par tuile ; `ingestion/osm/extract_osm.py` lit un extrait Geofabrik du Maroc à la place. La reconstruction du registre à partir du classeur HCP, le pilote de Tanger-Assilah sur coordonnées officielles et le dictionnaire des fichiers sont décrits dans le [guide des données](data/README.md).

## Données et confidentialité

- Les coordonnées officielles des douars de Tanger-Assilah, transmises par le HCP pour le datathon, ne sont pas dans le dépôt. Les règles de [.gitignore](.gitignore) excluent tout fichier dont le nom contient `confidential`, `coordonnees` ou `coordinates`, ainsi que les classeurs Excel.
- Le registre traité de `data/processed` reprend la population et les distances déclarées du classeur RGPH 2024. Ses conditions de réutilisation sont à confirmer avec le HCP avant toute diffusion publique du dépôt.
- `data/results` ne contient que des agrégats par commune et par province.

## Structure du projet

```text
RifAccess_1/
├── app/                 Tableau de bord : API FastAPI, interface MapLibre sans build
├── rifaccess/           Calcul : graphe routier, distances, indicateurs, scénarios
├── ingestion/           Préparation des sources : classeur HCP, OpenStreetMap, listes officielles
├── scripts/             Registre des douars, limites communales, synthèse des résultats
├── data/
│   ├── processed/       Registre RGPH 2024 traité, positions candidates, limites, distances déclarées
│   ├── raw/             Entrées publiques du calcul de référence : collecte OSM, listes officielles
│   ├── results/         Agrégats par commune et par province, validation
│   └── review/          Douars à revoir dans QGIS
├── docs/                Préparation du registre, captures du README
├── tests/               Tests du calcul, de l’API et des scénarios
├── config.yaml          Paramètres du calcul
├── docker-compose.yml   Base PostGIS facultative
└── requirements.txt     Dépendances Python
```

[Guide de l’application](app/README.md) · [Guide des données](data/README.md)

| Composant | Technologies |
| --- | --- |
| Interface | HTML, CSS et JavaScript servis par FastAPI, MapLibre GL JS 4.7 fourni dans le dépôt, polices IBM Plex |
| API | Python, FastAPI, Uvicorn |
| Traitement géographique | pandas, GeoPandas, Shapely, pyproj, pyogrio |
| Réseau | SciPy pour les plus courts chemins, NetworkX pour la connectivité |
| Contrôle | pytest, PostgreSQL et PostGIS en option |

## Sources et licences

- HCP, RGPH 2024 : population et ménages par douar de la région Tanger-Tétouan-Al Hoceïma. Conditions de réutilisation à confirmer.
- OpenStreetMap, © contributeurs OpenStreetMap, ODbL 1.0 : routes, écoles et établissements de santé, collecte Overpass du 8 décembre 2026, base OSM de 00 h 39 à 01 h 37 UTC.
- data.gov.ma, ODbL : établissements scolaires publics, juillet 2026, et établissements de soins de santé primaires, fin 2025, pour la province de Chefchaouen.
- [morocco-communes](https://github.com/zkousama/morocco-communes), ODbL et CC BY : limites communales et points candidats ; GeoNames, CC BY 4.0.
- Fonds de carte Esri ; relief AWS Terrain Tiles.
- MapLibre GL JS, licence BSD-3 ; IBM Plex, SIL Open Font License.
- Code : aucune licence n’est encore définie.
