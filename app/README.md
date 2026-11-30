# Application RifAccess

L’application se lance depuis la racine du dépôt. FastAPI sert à la fois les routes `/api/…` et l’interface HTML/JavaScript sur le même port. Le navigateur utilise MapLibre GL JS. Les fichiers CSS et JavaScript sont servis directement, sans compilation npm. PostGIS est facultatif pour cet usage.

## Ouvrir la version locale

Dans PowerShell, depuis `RifAccess_1`, avec l’environnement Python du projet installé :

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.api.main:app --host 127.0.0.1 --port 8000
```

Ouvrir [le tableau de bord](http://127.0.0.1:8000/) puis [les métadonnées](http://127.0.0.1:8000/api/meta). Le champ `run.data_mode` indique l’origine du **dernier calcul chargé**. Sur ce poste, le pilote actif charge 149 douars HCP de Tanger-Assilah depuis le dossier privé. Vérifier `run.dataset = tanger-assilah` et `run.data_mode = REEL`. L’activation locale est enregistrée par le fichier vide `data/confidential/tanger_assilah_pilot/dashboard.enabled`. Sur une autre machine, un démarrage sans marqueur utilise les sorties standard. La variable PowerShell `$env:RIFACCESS_DATASET = "standard"` ou `"tanger-assilah"` permet de sélectionner explicitement le jeu au prochain démarrage. Le champ `engine` suit la préparation du moteur de résilience en arrière-plan.

Un clone Git seul ne contient pas les sorties privées. Sur un poste autorisé, le pilote attend son dossier complet sous `data/confidential/tanger_assilah_pilot/`, dont sa configuration et les tables générées, ainsi que le dépôt externe `morocco-communes`.

## Où intervenir

| Pour modifier… | Ouvrir |
| --- | --- |
| Navigation, panneaux, structure de page | [web/index.html](web/index.html) |
| Filtres, couches, sélection d’un douar, appels API et affichage des résultats | [web/js/app.js](web/js/app.js) |
| Mise en page, couleurs, typographie et logos | [web/css](web/css) et [web/branding](web/branding) |
| Chargement des GeoPackages et des CSV, rapprochements entre tables, agrégats | [api/store.py](api/store.py) |
| Routes HTTP, GeoJSON, cache et initialisation de l’application | [api/main.py](api/main.py) |
| Calcul d’un itinéraire après fermeture d’un tronçon | [moteur de résilience](../rifaccess/resilience.py) |

## Ce qu’on peut explorer

| Écran | Fonction | Données ou routes utiles |
| --- | --- | --- |
| Vue régionale et Carte | Comparer les communes, chercher un douar, afficher routes et établissements, consulter une fiche | `/api/communes`, `/api/search`, `/api/douars/{key}`, `/api/facilities` |
| Accessibilité | Examiner la distance directe et par réseau vers l’école ou les soins, selon un seuil | `fact_accessibility.csv`, `/api/route/{key}` |
| Résilience | Fermer un tronçon et examiner les douars affectés et les trajets alternatifs | `POST /api/resilience`, moteur prêt dans `/api/meta` |
| Données | Contrôler la couverture, les anomalies et les sources du calcul chargé | `/api/quality`, `/api/meta` |
| Simulation et Optimisation | Écrans réservés à des développements futurs | L’interface affiche « Module non disponible ». |

## Suivre une donnée jusqu’à l’écran

Pour un douar, le pipeline écrit les distances dans `data/analytics/fact_accessibility.csv`. Le magasin de données les rattache à la géométrie de `data/core/dim_douar.gpkg` par `douar_key`. En mode réel, les attributs administratifs et les distances déclarées du HCP proviennent de Mission 1. La route de détail sérialise ces valeurs et le JavaScript les affiche dans la fiche. Le RAI Proxy est un indicateur territorial. Les itinéraires sont exprimés en distance.

Au démarrage, le magasin en mode standard lit les répertoires `data/processed/`, `data/core/`, `data/analytics/` et les limites du dépôt externe `morocco-communes`. Déposer un classeur dans le projet ne change aucun indicateur à l’écran. Après une régénération des sorties destinées à l’application, redémarrer l’API pour recharger les fichiers et son cache. Les fonds Esri et les bibliothèques cartographiques chargées par CDN demandent une connexion réseau.

Pour reprendre le frontend, ouvrir une fiche depuis la carte et comparer ses valeurs à la réponse de `/api/douars/{key}`. Si une valeur diffère, commencer par le code d’affichage. Si l’API renvoie déjà la valeur en cause, remonter au magasin puis au fichier analytique. [Guide des données](../data/README.md) · [Vue d’ensemble](../README.md)
