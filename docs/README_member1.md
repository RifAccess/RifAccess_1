# README — Mission 1 : population, douars, limites administratives

Zone : région Tanger-Tétouan-Al Hoceïma, 8 provinces (rural, hors nomades). Chefchaouen a servi de pilote ; `--province شفشاون` reproduit ce périmètre. Les chiffres de couverture et les contrôles sont dans `data/processed/qa_report.md` (généré par le script, donc toujours à jour).

## Contenu

| Fichier | Rôle |
|---|---|
| `scripts/01_build_douars.py` | Construit tout ce qui suit, de façon reproductible |
| `data/processed/douars.csv` | 1 ligne par douar : identité, hiérarchie, type, ménages, population. **Sans coordonnées** |
| `data/processed/douar_matching.csv` | 1 ligne par douar : point candidat, source, statut, justification, licence, signaux de revue |
| `data/processed/douars.gpkg` | Points candidats utilisables (WGS84, couche `douars`) |
| `data/processed/hcp_declared_distances.csv` | Distances moyennes **déclarées** par le HCP (référence de validation) |
| `data/processed/qa_report.md` | Contrôles qualité chiffrés |

## Lancer

```bash
pip install pandas openpyxl numpy geopandas pyogrio shapely
git clone --depth 1 https://github.com/zkousama/morocco-communes.git data/external/morocco-communes
python scripts/01_build_douars.py \
  --xlsx data/raw/population/population_et_menages_par_douar__de_la_region_tta_selon_le_rgph_2024.xlsx \
  --places data/external/morocco-communes/api/data/douar-places.json \
  --repo-douars data/external/morocco-communes/data/v1/douars/douars.csv \
  --out data/processed
```

Les deux options `--places` et `--repo-douars` sont facultatives. Sans elles, seuls `douars.csv`, `hcp_declared_distances.csv` et `qa_report.md` sont produits.

## Sources

| Source | Usage | Licence / conditions | État |
|---|---|---|---|
| HCP — classeur « Population et ménages par douar, région TTA, RGPH 2024 » (date de référence : 1er septembre 2024) | Population, ménages, hiérarchie, type de douar, distances déclarées | **À vérifier** sur le portail HCP. Le dépôt GitHub la décrit « CC BY 4.0 » : à confirmer à la source | Fichier original non modifié dans `data/raw/population/` |
| Dépôt `zkousama/morocco-communes`, fichier `api/data/douar-places.json` (commit `4ec3633`, 29 octobre 2026) | Points candidats et noms latins | Code MIT. Points issus de **GeoNames (CC BY 4.0)** et d'**OpenStreetMap (ODbL, partage à l'identique)** : attribution obligatoire | Points « candidats », non validés |
| Même dépôt, `data/v1/douars/douars.csv` | **Contrôle croisé uniquement** des ménages et de la population | Idem HCP | Aucun écart constaté (voir `qa_report.md`) |

**À renseigner :** date de téléchargement du classeur HCP (non connue du script) et URL exacte de la page de téléchargement.

## Méthode

1. Lecture des deux feuilles de données ; toute la région par défaut, ou une province avec `--province` (nom arabe).
2. Le code douar est stocké comme nombre dans le classeur : le zéro de tête est perdu pour certaines provinces. Il est **remis à 13 chiffres** (`zfill(13)`). C'est le cas des 559 douars d'Al Hoceïma (codes en `0…`).
3. Jointure entre feuilles et avec les points **sur le code uniquement**, jamais sur le nom.
4. Nom d'origine conservé (`source_name`), nom normalisé (`name_norm`) ajouté pour comparaison : diacritiques et tatweel retirés, formes d'alef, ya, ta marbuta unifiées.
5. `X` du HCP = donnée supprimée : jamais converti en zéro (`profile_suppressed = True`).
6. Statuts des points :
   - `probable` : le nom d'un lieu de la même commune concorde avec le douar (méthode `name`) ;
   - `approximate` : appariement par proximité aux douars déjà placés de la même fraction (méthode `near`) ;
   - `unmatched` : pas de point ;
   - **aucun `confirmed`** tant qu'une revue manuelle sous QGIS n'a pas eu lieu (colonnes `review_status`, `reviewed_by`, `reviewed_on` à remplir).
7. **Points d'origine `other` exclus.** Le dépôt indique qu'une partie de ses points vient d'un fichier acheté, non cité dans ses crédits. Leur redistribution n'est pas garantie : ni coordonnées ni nom latin ne sont conservés pour ces douars (`licence_status = unverified_excluded`).
8. Signaux de revue (rien n'est supprimé automatiquement) : point hors emprise grossière, point partagé par plusieurs douars, point éloigné de plus de 10 km de la médiane de sa fraction. Ce seuil de 10 km est une **heuristique de l'équipe**, pas une norme.

## Dictionnaire des champs principaux

| Champ | Description |
|---|---|
| `douar_id` | Code HCP à 13 chiffres (texte). Clé stable |
| `commune_code_7`, `fraction_code_10` | Préfixes du code (7 et 10 chiffres). Leur correspondance avec la commune et la fraction est vérifiée par le script (même nombre d'unités que les noms) |
| `source_name`, `name_norm` | Nom arabe d'origine ; nom normalisé |
| `douar_type` | `grouped`, `split` (éclaté, sous-douars parfois éloignés), `dispersed` |
| `households`, `population` | RGPH 2024 |
| `profile_suppressed` | Profil et distances supprimés par le HCP (moins de 30 ménages ou faible taux de déclaration) |
| `name_not_unique_in_province` | Le nom existe pour un autre douar de la province |
| `match_status`, `match_method`, `confidence_note` | Voir « Méthode », point 6 |
| `source_gps`, `source_place_id`, `attribution` | Origine du point (`osm` ou `geonames`) et mention à citer |
| `qa_*`, `dist_to_fraction_median_km` | Signaux de revue |

## Limites connues

- Les points viennent d'appariements **automatiques** par nom dans la même commune. Le dépôt annonce lui-même un taux de correspondances dues au hasard de 1,7 % et 4,0 % pour les passes sur cartes ouvertes : ce taux est mesuré sur l'ensemble du Maroc, pas dans la région.
- `name_not_unique_in_province` et le contrôle des doublons sont calculés **par province** : deux communes homonymes de provinces différentes ne sont pas des doublons.
- Un point de lieu (GeoNames/OSM) représente un village, pas forcément le centre de ses habitations. C'est plus incertain pour les douars `split` et `dispersed`.
- Les distances de `hcp_declared_distances.csv` sont déclaratives ; leur méthode n'est pas documentée dans le classeur.
- Le classeur ne couvre pas les centres urbains ni les nomades : la population totale n'est pas celle de toute la province.
- Pas de polygones de douars : on ne mesure pas des trajets individuels.

## Problèmes non résolus / prochaines actions

1. Revue sous QGIS des signaux `qa_*`, puis d'un échantillon des points `probable` ; passage éventuel en `confirmed` avec reviewer et date.
2. Géolocaliser les douars sans point (voir `qa_report.md`, couverture par commune), avec des sources vérifiables ; ne jamais utiliser le centroïde communal.
3. Récupérer les limites communales (`communes.gpkg`) et tester l'appartenance de chaque point à sa commune.
4. Confirmer la licence du classeur HCP et décider quoi publier dans le dépôt public (données brutes, points OSM sous ODbL).
5. Si le statut des points `other` doit être clarifié, poser la question à l'auteur du dépôt via son formulaire d'erreurs de données.
