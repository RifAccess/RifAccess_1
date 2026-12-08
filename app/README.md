# Application

Tableau de bord de RifAccess : une API FastAPI et une interface web (HTML, CSS, JavaScript, MapLibre GL JS), sans étape de build.

## Lancer l'application

Les indicateurs doivent avoir été calculés avant (voir [Utilisation](../README.md#utilisation)). Depuis la racine du dépôt :

```bash
python -m uvicorn app.api.main:app --port 8000
```

Ouvrir http://127.0.0.1:8000. Le moteur d'itinéraires se prépare en arrière-plan, en une dizaine de secondes.

Pour vérifier les données chargées, ouvrir http://127.0.0.1:8000/api/meta. Valeurs attendues : `dataset: standard`, `data_mode: REEL`, `n_douars: 3017`, `n_located: 2237`, `engine: prêt`.

### Choix du jeu de données

| `RIFACCESS_DATASET` | Données chargées |
| --- | --- |
| `standard` (par défaut) | calcul régional (`data/core`, `data/analytics`) |
| `tanger-assilah` | pilote sur coordonnées officielles (`data/confidential/tanger_assilah_pilot`) |

Si la variable n'est pas définie, le pilote est chargé quand le fichier `data/confidential/tanger_assilah_pilot/dashboard.enabled` existe.

MapLibre, les polices et les glyphes sont inclus dans le dépôt : hors connexion, la carte fonctionne sur un fond uni. Seuls les fonds Esri et le relief demandent Internet.

## Écrans

### Vue régionale

Indicateurs par commune et par province :

- **Route goudronnée** (affiché par défaut) : part de la population à moins de 2 km d'une route goudronnée, d'après le RGPH 2024
- **Santé HCP** : distance au centre de santé déclarée au RGPH 2024
- **École** et **Santé** : distance médiane par la route, calculée avec OpenStreetMap
- **Population** et **Couverture** (part des douars localisés)

Un clic sur une commune ou une province zoome dessus. Le survol d'un compteur affiche sa définition.

### Carte

- Recherche d'un douar par nom, commune ou code HCP
- Fiche douar : population, distances (calculées et déclarées au RGPH), itinéraire vers l'école et le centre de santé
- Fiche établissement : catégorie, source, nombre de douars desservis
- Fiche tronçon : catégorie, longueur, revêtement, et bouton pour simuler sa fermeture
- Couches, filtres (population, distance), surface d'accessibilité, fonds Standard, Satellite et Relief, vue 3D

### Accessibilité

Choisir un service (école, santé ou route), une méthode (par la route ou à vol d'oiseau) et un seuil entre 0,5 et 30 km. Le panneau donne le nombre de douars et la population au-delà du seuil, et liste les douars les plus éloignés.

Exemple : Santé, par la route, 5 km, province de Chefchaouen → 442 douars et 181 821 habitants (67,1 % de la population localisée).

### Simulation

Cliquer deux points sur la carte pour proposer une liaison, choisir le service et le seuil, puis **Calculer l'effet**. La liaison est ajoutée au graphe (ligne droite, double sens) et les distances de tous les douars sont recalculées.

Exemple : liaison de 2,50 km entre (-4,81198 ; 34,93050) et (-4,78562 ; 34,93650), santé, 5 km → 4 douars (5 336 habitants) ont un trajet plus court, et إغران (1 243 habitants) passe sous les 5 km.

### Résilience

Sélectionner un tronçon, choisir le service, puis **Simuler la fermeture**. Le panneau donne la population affectée, les douars déconnectés et l'allongement moyen des trajets. Un clic sur un douar affecté montre son itinéraire de remplacement.

Exemple : fermeture de la RP4111 (`way/136184192`, 16 km, commune de Bni Selmane), santé → 13 858 habitants affectés, 16 douars (5 825 habitants) sans accès, +11,3 km en moyenne pour les 15 autres.

Le serveur garde en mémoire la dernière fermeture : sur une instance partagée, la fermeture d'un autre utilisateur la remplace.

### Données

Couverture des positions, anomalies, sources et licences, méthode et contrôles du pipeline.

## API

| Route | Description |
| --- | --- |
| `GET /api/meta` | métadonnées du calcul et état du moteur |
| `GET /api/summary` | effectifs et population (filtres `province`, `commune`) |
| `GET /api/region`, `/api/provinces`, `/api/communes` | limites administratives et indicateurs |
| `GET /api/douars`, `/api/facilities`, `/api/roads` | couches de la carte |
| `GET /api/search?q=Tamorot` | recherche de douars (2 caractères minimum) |
| `GET /api/douars/{key}` | fiche d'un douar |
| `GET /api/roads/{i}` | fiche d'un tronçon |
| `GET /api/route/{key}?service=school` | itinéraire vers l'établissement le plus proche (`school` ou `health`) |
| `GET /api/quality` | contrôles qualité |
| `GET /api/surface/{service}.png` | surface d'accessibilité (métadonnées : `/api/surface/{service}/meta`) |
| `POST /api/simulation/road` | effet d'une nouvelle liaison (`endpoints`, `service`, `threshold_km`) |
| `POST /api/resilience` | effet d'une fermeture (`segments`, `service`) |
| `GET /api/resilience/route/{key}` | itinéraire de remplacement après la dernière fermeture |

## Structure

```
app/
├── api/
│   ├── main.py       routes FastAPI, moteur d'itinéraires
│   └── store.py      chargement des données et calcul des indicateurs
└── web/
    ├── index.html
    ├── js/app.js     carte, écrans, appels à l'API
    ├── css/          styles
    ├── branding/     logo, polices, couleurs
    └── vendor/       MapLibre GL JS, glyphes
```

## Dépannage

| Problème | Solution |
| --- | --- |
| Erreur au démarrage (fichier introuvable) | Lancer d'abord le calcul (voir le README principal) |
| Fond de carte vide | Pas de connexion : les fonds Esri ne se chargent pas, mais les données restent affichées |
| Erreur 503 sur un itinéraire | Le moteur se prépare encore : vérifier `engine` dans `/api/meta` |
| Erreur 409 sur un itinéraire de remplacement | Lancer d'abord une fermeture |
| Chiffres différents des CSV | Vérifier le filtre, le service et le seuil ; redémarrer l'API après un nouveau calcul |

## Tests

```bash
python -m pytest -q tests/test_app_store.py tests/test_resilience.py
```
