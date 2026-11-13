# Rapport qualité - mission 1 (généré)

- Classeur : `population_et_menages_par_douar__de_la_region_tta_selon_le_rgph_2024.xlsx` (sha256 `9602db7adcc69c3c…`)
- Lignes lues : feuille population 3017, feuille ménages 3017 (toutes provinces TTA)
- **Douars شفشاون** : 792 ; communes (code 7 chiffres) : 27 ; communes (noms) : 27 ; fractions (code 10 chiffres) : 147 ; fractions (noms) : 147
- Population (somme) : 349 519 ; ménages : 74 345
- Types : grouped 431, split 286, dispersed 75
- Profil supprimé par le HCP ('X') : 164 douars (population/ménages restent fournis)
- Douars de moins de 30 habitants : 10
- Lignes dont le nom de douar existe ailleurs dans la province : 87 (jointure sur le code uniquement)
- Triplets (commune, fraction, nom normalisé) en doublon : 0
- Distances HCP déclarées disponibles : 628 douars (méthode du HCP non documentée dans le classeur)
- Contrôle croisé (douars.csv du dépôt) : 792/792 codes retrouvés ; écarts ménages/population : 0
- Fichier de points : `douar-places.json` (sha256 `7711c6af165c4289…`) ; 23474 points au niveau national

## Points candidats
- Douars avec un point utilisable (GeoNames/OSM) : **603/792** (76 %) ; population concernée : 271 166/349 519 (78 %)
- Points exclus car de licence non vérifiée (`other`) : 48
- Douars sans aucun point : 141
- Par source : osm 373, geonames 230
- Par méthode : name 570, near 33
- Par statut : probable 570, unmatched 189, approximate 33
- Taux de correspondances dues au hasard annoncé par le dépôt (passes OSM/GeoNames) : 0.017 et 0.04 (à ne pas confondre avec une validation locale)

## Signaux de revue (à examiner sous QGIS, rien n'est supprimé automatiquement)
- Hors emprise grossière (34.5, 35.6)/(-5.7, -4.3) : 0
- Points partagés par plusieurs douars : 2
- Éloignés de plus de 10 km de la médiane de leur fraction : 4

## Couverture par commune (douars avec point / total)
| Commune | Avec point | Total | % |
|---|---|---|---|
| المنصورة | 12 | 27 | 44 |
| تلمبوط | 15 | 30 | 50 |
| بني رزين | 17 | 30 | 57 |
| تنقوب | 24 | 41 | 59 |
| بني احمد الشرقية | 10 | 16 | 62 |
| الدردارة | 23 | 36 | 64 |
| فيفي | 13 | 20 | 65 |
| باب برد | 20 | 30 | 67 |
| بني دركول | 21 | 31 | 68 |
| ووزكان | 25 | 34 | 74 |
| تاسيفت | 15 | 20 | 75 |
| لغدير | 18 | 24 | 75 |
| تزكان | 26 | 34 | 76 |
| بني بوزرة | 32 | 40 | 80 |
| واد ملحة | 21 | 26 | 81 |
| بني فغلوم | 10 | 12 | 83 |
| بني سلمان | 46 | 55 | 84 |
| بني سميح | 36 | 43 | 84 |
| تمروت | 24 | 28 | 86 |
| بني احمد الغربية | 19 | 22 | 86 |
| اونان | 21 | 24 | 88 |
| بني منصور | 29 | 33 | 88 |
| بني صالح | 16 | 18 | 89 |
| امتار | 25 | 28 | 89 |
| متيوة | 33 | 35 | 94 |
| اسطيحة | 33 | 35 | 94 |
| باب تازة | 19 | 20 | 95 |

## Test d'appartenance point → commune
- Limites communales : 27/27 communes de la zone d'étude (source OSM, ODbL, coordonnées quantifiées à ~1 m)
- Points dans la commune HCP déclarée : **603/603** (100.0 %)
- Points hors de la commune déclarée : **0** (population des douars concernés : 0)
