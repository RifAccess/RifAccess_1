# Application RifAccess · Guide du tableau de bord

Le tableau de bord permet de partir d’une commune, de repérer les douars éloignés des écoles ou des soins, puis d’examiner leur itinéraire. **Le pilote de Tanger-Assilah couvre 149 douars et 89 346 habitants.** Ce guide explique comment ouvrir le bon jeu de données, retrouver un résultat à l’écran et déterminer où intervenir si une valeur paraît incohérente. [Présentation du projet](../README.md) · [Sources et méthode](../data/README.md)

## Structure de l’application

```text
app/
├── api/
│   ├── main.py             Point d’entrée FastAPI, routes HTTP et démarrage du moteur réseau
│   └── store.py            Chargement du jeu actif et jointures entre douars et indicateurs
├── web/
│   ├── index.html          Navigation et structure des écrans
│   ├── js/app.js           Carte, filtres, fiches douars et appels à l’API
│   ├── css/
│   │   ├── app.css         Mise en page et composants du tableau de bord
│   │   └── brand.css       Styles de marque appliqués à l’interface
│   └── branding/
│       ├── tokens.css      Variables de style et déclarations des polices
│       ├── assets/         Logo et icônes
│       └── fonts/          Polices et notices de licence
└── README.md               Guide de démarrage, parcours utilisateur et diagnostic
```

Pour suivre une valeur de la carte jusqu’à sa source, partir du panneau dans [app.js](web/js/app.js), retrouver sa route dans [main.py](api/main.py), puis la table chargée dans [store.py](api/store.py). Le calcul en amont se trouve dans le [paquet Python rifaccess](../rifaccess/).

## Démarrer le pilote sur un poste équipé

Depuis la racine du dépôt, disposer de Python avec les dépendances de [requirements.txt](../requirements.txt), des fichiers préparés sous `data/confidential/tanger_assilah_pilot/`, des tables régionales sous `data/processed/` et des limites externes `data/external/morocco-communes/`. Sur un nouveau poste, le clone fournit le code, les tables régionales et les captures. Pour faire fonctionner le pilote interactif, il faut aussi récupérer le lot de travail auprès de l’équipe. [Préparation du lot pilote](../data/README.md#reproduire-le-calcul-du-pilote)

Dans PowerShell, créer l’environnement s’il manque, puis installer les dépendances.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Lancer le serveur depuis la même racine.

```powershell
$env:RIFACCESS_DATASET = "tanger-assilah"
.\.venv\Scripts\python.exe -m uvicorn app.api.main:app --host 127.0.0.1 --port 8000
```

Ouvrir [le tableau de bord](http://127.0.0.1:8000/). Le badge **Pilote Tanger-Assilah** identifie la bonne exécution. Pour vérifier ce que le serveur a réellement chargé, ouvrir une deuxième fenêtre PowerShell.

```powershell
$m = Invoke-RestMethod 'http://127.0.0.1:8000/api/meta'
$m.run | Select-Object dataset, data_mode, coordinates_source, run_at_utc
$m.region | Select-Object n_douars, n_located, population
$m.engine
```

Pour l’exécution de référence du 30 novembre 2026, attendre `tanger-assilah`, `REEL`, `official_coordinates`, puis **149 recensés, 149 localisés et 89 346 habitants**. Le moteur réseau se prépare en arrière-plan. L’état `prêt` permet de demander des itinéraires et de tester une fermeture. Pour arrêter le serveur, utiliser **Ctrl+C** dans sa fenêtre.

### Comment le jeu actif est choisi

| Situation au démarrage | Fichiers chargés |
| --- | --- |
| `RIFACCESS_DATASET=tanger-assilah` | Configuration, couches et indicateurs du pilote. L’application vérifie le mode réel et l’origine officielle des positions. |
| `RIFACCESS_DATASET=standard` | Configuration à la racine et dernières sorties des répertoires standard. Lire `run.data_mode` pour connaître leur origine. |
| Variable absente | Le marqueur local `data/confidential/tanger_assilah_pilot/dashboard.enabled` active le pilote lorsqu’il existe. Sinon, le serveur charge le jeu standard. |

FastAPI sert l’interface et l’API sur le même port. Aucun build npm n’est nécessaire. PostGIS est facultatif pour consulter le tableau de bord. MapLibre GL JS, les polices et les glyphes de la carte sont fournis dans `web/vendor/` et `web/branding/` : sans connexion, la carte reste utilisable sur un fond uni. Seuls les fonds Esri et le relief (AWS Terrain Tiles) demandent Internet.

## Guide des fonctionnalités

| Si vous cherchez à… | Écran à ouvrir |
| --- | --- |
| Comparer les communes selon l’éducation, la santé, les routes ou la population | [Vue régionale](#vue-régionale) |
| Retrouver un douar, un établissement ou un tronçon et ouvrir sa fiche | [Carte](#carte) |
| Compter les douars et les habitants au-delà d’une distance choisie | [Accessibilité](#accessibilité) |
| Mesurer le gain d’une nouvelle liaison entre deux points du réseau | [Simulation](#tester-une-liaison-routière-proposée) |
| Mesurer les conséquences de la fermeture d’une route existante | [Résilience](#résilience) |
| Vérifier la couverture, les anomalies et les sources des résultats | [Données](#données) |

### Vue régionale

Les quatre compteurs en tête d’écran décrivent le **jeu chargé** : population rurale des douars, douars localisés (avec la part de population qu’ils représentent), part de la population à moins de 2 km d’une route goudronnée selon les distances déclarées au RGPH 2024 (la définition du RAI, ODD 9.1.1, appliquée aux données officielles) et RAI proxy calculé sur OpenStreetMap, pistes comprises. L’écart entre les deux derniers montre ce que la seule présence d’une voie ne dit pas. Survoler un compteur affiche sa définition.

Choisir **Éducation**, **Santé**, **Route**, **Population** ou **Couverture** pour changer la couleur des communes et le classement du panneau latéral. Pour l’école et les soins, la couleur représente la médiane des distances routières des douars localisés. Pour la route, elle représente la distance directe médiane à une voie éligible. Lire la légende après chaque changement : les unités et les classes varient selon l’indicateur.

Cliquer sur une commune, sur une ligne du classement ou sur une barre provinciale pour cadrer le territoire. **Retour à la région** rétablit la vue d’ensemble. Sur le pilote, sélectionner **Éducation**, puis **Dar Chaoui**, permet de retrouver sa médiane communale de **8,2 km**.

### Carte

**Trouver un lieu.** Utiliser les listes province et commune pour cadrer la carte. La recherche propose des douars dès deux caractères à partir d’un nom de douar, d’un nom de commune ou d’un code HCP. Les suggestions affichent le territoire pour distinguer les homonymes. Ouvrir une suggestion affiche sa fiche.

**Composer la carte.** Ouvrir **Couches**, puis les options d’une couche pour choisir les catégories d’écoles, de services de santé ou de routes. Les routes locales et les pistes deviennent plus lisibles en zoomant. La taille des points des douars varie avec leur population. Un clic sur un groupe d’établissements rapproche la vue pour les distinguer.

**Filtrer les douars.** Dans **Filtres avancés**, régler la population minimale et la distance au-delà de laquelle examiner les douars. L’indicateur de distance se choisit dans **Couches → Accessibilité**. Pour visualiser une estimation entre les points habités, activer **Surface continue** avec la distance réseau vers l’école ou la santé, puis ajuster son opacité. La couleur d’une cellule représente une distance estimée ; les populations sont rattachées aux douars. **Réinitialiser** permet de repartir des filtres par défaut.

| Objet sélectionné | Informations et actions |
| --- | --- |
| **Douar → Accès** | Consulter population, ménages, distance directe à la voie éligible et distances routières vers les services. Déplier la comparaison avec les distances déclarées par le HCP lorsqu’elles existent. Afficher les services à proximité ou choisir **Analyser un itinéraire** pour tracer les chemins vers l’école (violet) et les soins (vert). |
| **Douar → Détails** | Lire le code, la fraction, le type d’habitat, la position et sa provenance. Les ratios de détour école et santé permettent d’examiner l’écart entre distance réseau et distance directe. |
| **École ou établissement de santé** | Lire sa catégorie, sa source et son statut de localisation. Voir combien de douars ont cet établissement comme destination la plus proche par le réseau, ainsi que leur population cumulée. Cette population décrit une desserte modélisée ; la fréquentation et la capacité d’accueil nécessitent d’autres données. |
| **Tronçon routier** | Consulter référence OSM, catégorie, longueur, revêtement renseigné et inclusion dans le réseau de calcul. **Simuler sa fermeture** transfère un tronçon éligible à l’écran Résilience. |

**Se repérer.** Les fonds **Standard**, **Satellite** et **Relief**, les boutons **+** et **−**, **3D** (vue inclinée sur le relief) et **Écran** (plein écran) servent à inspecter un lieu. **Réglages** permet d’afficher les noms, d’atténuer l’extérieur de la région et d’afficher la carte de situation ; **Sombre** / **Clair** change de thème. **Région** recentre la carte. Sur petit écran, la liste en haut remplace les onglets et la barre d’outils peut défiler horizontalement.

### Accessibilité

1. Choisir **Éducation**, **Santé** ou **Route**, puis filtrer éventuellement par province et commune. Pour l’école et les soins, comparer **Vol d’oiseau** et **Réseau routier**. Pour **Route**, la mesure disponible est la distance directe à la voie éligible la plus proche.
2. Déplacer le **seuil de 0,5 à 30 km**, par pas de 0,5 km. Les points au-delà du seuil ressortent sur la carte. Le panneau donne leur nombre, leur population, la médiane des distances et l’effectif sans distance calculée.
3. Examiner les cinq douars les plus éloignés parmi ceux au-delà du seuil. **Voir tous les résultats** ouvre la liste paginée, triable par population ou par distance. Sélectionner une ligne pour ouvrir la fiche du douar.

Sur le pilote entier, **Éducation → Réseau routier → 5 km** donne **51 douars et 17 691 habitants**. Le pourcentage affiché, **19,8 %**, se rapporte à la population localisée du territoire sélectionné. Dans la fiche de **بني حكيم** à Dar Chaoui, les trajets atteignent **12,51 km** vers une école et **26,20 km** vers les soins.

![Analyse réelle des douars situés à plus de cinq kilomètres d’une école par la route](../docs/images/accessibilite.png)

## Tester une liaison routière proposée

Sur les cartes **Simulation** et **Résilience**, les douars sont accompagnés de leur population en habitants. Zoomez pour séparer les libellés et les symboles des écoles (carrés violets) et des établissements de santé (ronds verts). Survolez un point pour afficher ses détails. Un clic conserve sa fonction de placement ou de sélection du tronçon.

Ouvrir **Simulation**, zoomer et cliquer sur le départ puis sur la route à rejoindre. Choisir **Santé** ou **Éducation**, sélectionner un seuil et appuyer sur **Calculer l’effet**. La carte affiche le segment entre les deux sommets retenus. Le panneau précise l’écart entre chaque clic et son sommet et donne les distances avant et après par douar concerné.

Le moteur ajoute une liaison droite à double sens à une copie logique du graphe pour cette requête. Seules les extrémités créent une connexion. Les raccordements des douars et des services restent ceux de référence. Les deux extrémités doivent rejoindre des sommets distincts dans la tolérance de raccordement du jeu actif. La comparaison porte sur tout le jeu chargé. Un trajet raccourci, un premier trajet disponible et un passage sous le seuil décrivent des effets différents ; leurs populations peuvent se recouper.

`POST /api/simulation/road` reçoit deux couples longitude/latitude dans `endpoints`, un `service` (`school` ou `health`) et un `threshold_km`. Le serveur renvoie les sommets retenus en coordonnées géographiques, les distances en mètres et les effectifs. Le calcul est indépendant pour chaque demande et utilise les distances non arrondies.

Dans la barre d’outils, les seuils proposés sont **2, 3, 5 et 10 km**. Pour comparer les deux services sur la même liaison, conserver les points, changer le service et relancer le calcul. **Distances par douar** détaille les parcours modifiés en kilomètres avant et après intervention. **Replacer les points** efface la proposition et permet de tester un autre tracé.

### Résilience

1. Cliquer sur un tronçon éligible dans **Résilience**, ou utiliser **Simuler sa fermeture** depuis la fiche du tronçon dans **Carte**. Les symboles des douars, des écoles et des soins aident à situer le tronçon dans son environnement.
2. Choisir **Santé** ou **Éducation**, puis **Simuler la fermeture**. Le moteur retire le tronçon pour ce calcul. Pour changer de service suivi, sélectionner le service et relancer le calcul.
3. Lire **Population affectée**, **Douars déconnectés** et **Allongement moyen**. La population affectée comprend les douars dont le trajet s’allonge et ceux qui perdent tout chemin vers le service. L’allongement moyen concerne les douars disposant encore d’un trajet plus long.
4. Sélectionner un douar affecté dans la liste ou sur la carte pour comparer le chemin de référence et le chemin alternatif lorsqu’il existe. La légende distingue tronçon fermé, détour et perte d’accès. **Réinitialiser** efface la sélection et le résultat à l’écran.

Les itinéraires alternatifs dépendent de la dernière fermeture traitée par le serveur. Si plusieurs personnes utilisent la même instance, une autre fermeture peut remplacer ce scénario avant la consultation du détail.

### Données

| Onglet | Comment l’utiliser |
| --- | --- |
| **Couverture** | Comparer les douars recensés et géolocalisés, les coordonnées officielles ou validées, les positions manquantes et la couverture pondérée. Examiner la répartition des points par statut et par source, ainsi que les établissements par catégorie et provenance. |
| **Anomalies** | Parcourir les signaux de qualité : point partagé, éloignement de la fraction, sortie d’emprise ou écart à la commune déclarée. Cliquer sur une ligne ouvre la fiche dans **Carte**. Pour examiner les deux écarts du pilote HCP, conserver **Toutes les sources** et choisir **Hors commune déclarée**. |
| **Sources** | Retrouver les producteurs, dates et indications de licence, les fournisseurs de fonds cartographiques, le mode de données, la date du calcul et le système de coordonnées. |
| **Méthodologie** | Relire les définitions des distances, du RAI Proxy et de la surface d’accessibilité. La table des contrôles indique le statut et le nombre de cas signalés pour chaque vérification du pipeline. |

## Tests sur le pilote de Tanger-Assilah

### Simulation · Une liaison améliore-t-elle l’accès à l’école ?

Dans **Simulation**, choisir **Éducation** et un seuil de **5 km**. La liaison testée relie les sommets proches de `(−5,78403 ; 35,62181)` et `(−5,79282 ; 35,65754)` (longitude, latitude). Après les deux clics, sélectionner **Calculer l’effet**. La ligne violette indique la liaison hypothétique de **4,04 km**. Les cercles portent la population des douars et les pictogrammes bleus situent les écoles.

![Simulation à Tanger-Assilah : liaison proposée en violet et comparaison de l’accès à l’école avant et après son ajout](../docs/images/simulation-liaison.png)

**Résultat vérifié.** Le trajet scolaire raccourcit pour **3 douars (1 161 habitants)**. Parmi eux, **2 douars (520 habitants)** entrent dans le rayon de desserte de 5 km par la route. La population à portée de l’école passe de **71 655 à 72 175 habitants**. Le troisième douar bénéficie d’un trajet plus court qui reste supérieur au seuil.

### Résilience · Que se passe-t-il si la piste ferme à Al Manzla ?

Dans **Résilience**, choisir **Santé**, zoomer près de `(−5,83678 ; 35,50140)` et sélectionner la piste OSM `way/733538829`. Cliquer sur **Simuler la fermeture**. La carte montre en rouge le tronçon fermé et le douar affecté à son extrémité.

![Résilience à Al Manzla : piste fermée en rouge et panneau indiquant un douar déconnecté de 60 habitants](../docs/images/resilience-coupure.png)

**Résultat vérifié.** Pour **1 douar de 60 habitants**, le modèle ne trouve plus de chemin vers un établissement de santé. Le panneau indique **« Itinéraire alternatif : Aucun »**. Il s’agit de l’effet de la fermeture hypothétique sur le réseau cartographié.

## De la requête au chiffre affiché

Le [magasin de données](api/store.py) lit les GeoPackages et les CSV au démarrage. Il relie la géométrie de chaque douar aux distances calculées par `douar_key`, puis aux attributs du registre HCP par `douar_id`. Les [routes FastAPI](api/main.py) exposent les indicateurs et les géométries. Dans le navigateur, [app.js](web/js/app.js) applique les filtres et construit les panneaux. Les distances analytiques sont enregistrées en mètres et présentées en kilomètres.

| Besoin | Route et mode d’emploi |
| --- | --- |
| Identifier l’exécution et le périmètre | `GET /api/meta` donne notamment le jeu, le mode, la date et l’état du moteur. `GET /api/summary` donne les effectifs et la population, avec filtres facultatifs `province` et `commune`. |
| Charger les couches | `GET /api/region`, `/api/provinces`, `/api/communes`, `/api/douars`, `/api/facilities` et `/api/roads` alimentent la carte. |
| Retrouver une fiche | `GET /api/search?q=Dar%20Chaoui` recherche à partir de deux caractères. Le champ `k` d’un résultat donne la clé à passer à `GET /api/douars/{key}`. |
| Vérifier un trajet | `GET /api/route/{key}?service=school` ou `service=health` renvoie le statut et, si accessible, la distance `network_km`, la destination et le chemin en longitude/latitude. |
| Consulter les contrôles | `GET /api/quality` expose les contrôles du jeu actif. Les métadonnées et l’image d’une surface de distance sont servies par `/api/surface/{service}/meta` et `/api/surface/{service}.png`. |
| Comparer avant et après fermeture | `POST /api/resilience` reçoit `segments` (liste d’identifiants entiers de tronçons) et `service`. `GET /api/resilience/route/{key}` renvoie le trajet du dernier scénario en mémoire pour le service demandé. Une nouvelle fermeture remplace ce scénario pour les utilisateurs du même processus. |

## Diagnostic rapide

| Symptôme | Vérification |
| --- | --- |
| Échec au démarrage, fichier introuvable | Lire le chemin dans l’erreur. Vérifier le lot pilote, les livrables régionaux et le dossier des limites externes. Un classeur déposé seul ne génère pas les tables. |
| Le fond reste uni | Les fonds Esri et le relief demandent une connexion ; les couches RifAccess restent affichées sans elle. Tester séparément `/api/meta` pour savoir si le serveur répond. |
| Un itinéraire renvoie HTTP 503 | Consulter `engine` et `engine_error` dans les métadonnées. Attendre si le moteur se prépare ; examiner l’erreur si sa construction a échoué. |
| Le trajet alternatif renvoie HTTP 409 | Lancer d’abord une fermeture sur le même serveur puis demander le trajet pour le service étudié. |
| Un chiffre diffère du CSV | Comparer jeu actif, filtre, service, seuil et unités. Après un nouveau calcul, redémarrer l’API pour recharger les tables et le cache. |

## Repères pour reprendre le développement

La [structure HTML](web/index.html) définit navigation et panneaux. Les [styles](web/css/) et [ressources de marque](web/branding/) gèrent leur présentation. Les calculs de fermeture sont isolés dans [resilience.py](../rifaccess/resilience.py). Pour vérifier une modification liée aux données, commencer par les [tests du magasin et de l’API](../tests/test_app_store.py) (jeu de test fictif réservé aux tests, jamais chargé par l’application), puis refaire le parcours de lecture ci-dessus sur les données réelles.

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_app_store.py tests/test_resilience.py
```
