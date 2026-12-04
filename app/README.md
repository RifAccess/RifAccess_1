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

FastAPI sert l’interface et l’API sur le même port. Aucun build npm n’est nécessaire. PostGIS est facultatif pour consulter le tableau de bord. Les bibliothèques cartographiques et les fonds de carte utilisent une connexion Internet.

## Parcours de lecture sur le pilote réel

1. **Vue régionale.** Choisir **Éducation**. La carte colore les communes selon la distance médiane par le réseau vers une école. Dar Chaoui atteint **8,2 km**. Le panneau agrège les douars du territoire sélectionné.
2. **Accessibilité.** Choisir **Éducation**, **Réseau routier** et **5 km**. Avec toutes les communes sélectionnées, le panneau indique **51 douars** et **17 691 habitants**, soit **19,8 % de la population localisée**. Changer de commune modifie aussi le dénominateur.
3. **Fiche douar.** Ouvrir **بني حكيم** à Dar Chaoui. Le panneau donne **12,51 km** vers une école et **26,20 km** vers un établissement de santé. **Analyser un itinéraire** demande les chemins au serveur. Le bleu correspond à l’école et le rouge aux soins.
4. **Résilience.** Sélectionner un tronçon éligible et simuler sa fermeture. Lire séparément le nombre de douars dont le trajet s’allonge et le nombre qui perdent tout chemin vers le service. Un tronçon peut fermer sans affecter les plus courts chemins étudiés.
5. **Données.** Consulter les sources, les anomalies et la couverture avant d’interpréter une différence entre communes. **Optimisation** reste à développer.

![Analyse réelle des douars situés à plus de cinq kilomètres d’une école par la route](../docs/images/accessibilite.png)

## Tester une liaison routière proposée

Sur les cartes **Simulation** et **Résilience**, les douars sont accompagnés de leur population en habitants. Zoomez pour séparer les libellés et les pictogrammes des écoles et des établissements de santé. Survolez un point pour afficher ses détails. Un clic conserve sa fonction de placement ou de sélection du tronçon.

Ouvrir **Simulation**, zoomer et cliquer sur le départ puis sur la route à rejoindre. Choisir **Santé** ou **Éducation**, sélectionner un seuil et appuyer sur **Calculer l’effet**. La carte affiche le segment entre les deux sommets retenus. Le panneau précise l’écart entre chaque clic et son sommet et donne les distances avant et après par douar concerné.

Le moteur ajoute une liaison droite à double sens à une copie logique du graphe pour cette requête. Seules les extrémités créent une connexion. Les raccordements des douars et des services restent ceux de référence. Les deux extrémités doivent rejoindre des sommets distincts dans la tolérance de raccordement du jeu actif. La comparaison porte sur tout le jeu chargé. Un trajet raccourci, un premier trajet disponible et un passage sous le seuil décrivent des effets différents ; leurs populations peuvent se recouper.

`POST /api/simulation/road` reçoit deux couples longitude/latitude dans `endpoints`, un `service` (`school` ou `health`) et un `threshold_km`. Le serveur renvoie les sommets retenus en coordonnées géographiques, les distances en mètres et les effectifs. Le calcul est indépendant pour chaque demande et utilise les distances non arrondies.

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
| Le badge affiche « Démo » | Lire `/api/meta`, choisir explicitement le jeu pilote et relancer Uvicorn dans la même session PowerShell. |
| Échec au démarrage, fichier introuvable | Lire le chemin dans l’erreur. Vérifier le lot pilote, les livrables régionaux et le dossier des limites externes. Un classeur déposé seul ne génère pas les tables. |
| Le fond reste vide | Vérifier la connexion aux fonds Esri et aux bibliothèques cartographiques. Tester séparément `/api/meta` pour savoir si le serveur répond. |
| Un itinéraire renvoie HTTP 503 | Consulter `engine` et `engine_error` dans les métadonnées. Attendre si le moteur se prépare ; examiner l’erreur si sa construction a échoué. |
| Le trajet alternatif renvoie HTTP 409 | Lancer d’abord une fermeture sur le même serveur puis demander le trajet pour le service étudié. |
| Un chiffre diffère du CSV | Comparer jeu actif, filtre, service, seuil et unités. Après un nouveau calcul, redémarrer l’API pour recharger les tables et le cache. |

## Repères pour reprendre le développement

La [structure HTML](web/index.html) définit navigation et panneaux. Les [styles](web/css/) et [ressources de marque](web/branding/) gèrent leur présentation. Les calculs de fermeture sont isolés dans [resilience.py](../rifaccess/resilience.py). Pour vérifier une modification liée aux données, commencer par les [tests du magasin et de l’API sur données synthétiques](../tests/test_app_synthetic.py), puis refaire le parcours de lecture ci-dessus sur le poste pilote.

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_app_synthetic.py tests/test_resilience.py
```
