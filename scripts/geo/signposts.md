# Panneaux et sens de circulation à Lyon

## Origine et attribution

Le relevé du 14 décembre 2026 croise trois sources. La couche livrée dans
`src/map/signposts.js` contient des données dérivées d’OpenStreetMap, sous
[ODbL 1.0](https://www.openstreetmap.org/copyright).

- © contributeurs d’OpenStreetMap, extrait local `.geo/lyon.osm.pbf`.
  Les attributs `direction`, `traffic_sign:direction` et
  `traffic_signals:direction` se rapportent à l’ordre des nœuds de la voie.
- Métropole de Lyon, [PCRS Affleurant Point](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-affleurant-point),
  Licence Ouverte 2.0. Les supports ELECSLT proviennent du rapprochement
  existant de `scripts/equipment.mjs`.
- Panoramax, IGN et OpenStreetMap France, métadonnées et annotations
  sémantiques sous Licence Ouverte 2.0. Voir le
  [catalogue publié](https://www.data.gouv.fr/datasets/export-du-catalogue-global-des-photos-de-panoramax),
  la [précision sur les licences des deux instances](https://forum.openstreetmap.fr/t/licence-des-donnees-semantiques-sur-linstance-panoramax-dosm-fr/35185)
  et la [documentation du positionnement](https://docs.panoramax.fr/object-detection/analyzers/traffic_sign/).
  Les détections sont extraites via les recherches STAC
  [IGN](https://panoramax.ign.fr/api/search) et
  [OSM France](https://panoramax.openstreetmap.fr/api/search).
  On conserve uniquement les rayons anonymisés et les classes utiles.
  Aucun accès aux photos, aucune image embarquée, aucun identifiant de
  contributeur, de séquence ni de photo dans le cache ou le jeu.

## Reconstruction

Depuis la racine du dépôt, avec les dépendances Python de la carte dans
`.geo/lib`, le PBF et les couches de voirie, mobilier et bâti déjà générées,
exécuter les commandes suivantes. Le cache par défaut est
`F:/lyon-work/signposts`. La variable `LYON_SIGNPOSTS` choisit un autre
dossier. Seule la première commande contacte les API. L’omettre pour
rejouer une collecte existante. Pour actualiser les observations, choisir
un répertoire de cache neuf.

```sh
python scripts/geo/signposts_panoramax.py --fetch signal ign
python scripts/geo/signposts_osm.py
python scripts/geo/signposts.py
node scripts/signposts.mjs --write
node scripts/signposts-check.mjs
python test/signposts_test.py
node --test --test-concurrency=1 test/signposts.test.js test/traffic-rules.test.js test/furniture.test.js
```

Le fichier `audit.json` du cache détaille les rejets et les ajouts. Pour
chaque ajout, il indique le code, les coordonnées X et Z en décimètres,
le nombre de vues, le résidu quadratique moyen en mètres, la confiance
médiane du classifieur, l’année de la vue la plus récente et la distance
de recalage sur le trottoir en centimètres. Les données en ligne évoluent.
Le cache des rayons permet de rejouer exactement le même échantillon.
Relancer la compilation des rues après toute modification de la couche
pour synchroniser les marques de priorité.

## Critères

1. Une direction explicite est projetée depuis les voies OSM carrossables.
   On rejette les nœuds de direction ambiguë, les axes dont la tangente
   diffère de plus de 17,3°, les chaussées rapides, les ponts, les tunnels,
   les voies privées et les niveaux concurrents. Une règle de circulation
   exige une approche existante dans ce sens, vérifiée par le même calcul
   que dans le jeu. Si la géométrie change, les contrôles d’origine restent
   disponibles. Les feux conservent leurs phases simulées.
2. Les recherches Panoramax sont limitées aux classes de panneaux utiles
   côté IGN et aux feux côté OSM France. Chaque réponse de 1 500 vues est
   subdivisée jusqu’à éviter toute troncature. Une vue à 360° donne un
   azimut de caméra et une boîte de détection. Le centre de la boîte
   permet de projeter un rayon, la hauteur angulaire de filtrer la taille
   physique plausible. Deux rayons doivent provenir de positions distantes
   d’au moins 2,5 m et se croiser sous un angle suffisant. On ajuste ensuite
   la position par moindres carrés avec les vues concordantes. Une même
   position de caméra ne vote qu’une fois par ajustement.
3. Pour ajouter un panneau, trois vues imposent un résidu de 16 cm maximum,
   une confiance médiane de 99 % et un déplacement vers le bord de chaussée
   de 1,60 m maximum. À partir de quatre vues les seuils sont respectivement
   32 cm, 98 % et 2,65 m. Ces résidus décrivent la cohérence des rayons.
   L’erreur absolue du GPS peut rester de plusieurs mètres. L’angle de vue
   pondéré par la largeur apparente sert à choisir une orientation compatible
   avec la voie. Le résultat n’est pas un azimut de panneau mesuré.
4. Les panneaux ajoutés sont visuels. Un B1 exige une rue déjà à sens unique
   et une entrée proche. Les panneaux de passage piéton exigent un passage
   existant. Les doublons sont filtrés au-delà des limites de tuiles. Le jeu
   garde les contrôles d’encombrement et de collision du mobilier. Les
   observations photographiques seules ne créent aucune règle pour les bots.

## Bilan du relevé

| Mesure | Résultat |
|---|---:|
| Rayons extraits sur l’emprise lyonnaise et sa marge | 70 230 |
| Positions estimées avant contrôle routier, dont cinq feux | 1 771 |
| Directions OSM appliquées, tous types confondus | 3 701 |
| Feux dirigés, dont 1 158 rattachés au PCRS | 2 027 |
| Stops et cédez-le-passage dirigés | 564 et 808 |
| Autres panneaux dirigés par OSM | 302 |
| Directions sans approche compatible écartées | 89 |
| Règles inverses supprimées sur les branches opposées | 711 |
| Réorientations visuelles déduites de Panoramax | 3 |
| Panneaux visuels ajoutés et vérifiés, dont 39 B1 | 87 |
| Tuiles concernées | 1 277 |
| Poids de la couche après gzip | 45 124 octets |

Les panneaux retenus ont été observés en 2025 ou 2026, avec une médiane de
quatre vues et un recalage médian de 88 cm sur le trottoir. Seules cinq
estimations de feux ont été possibles. Quatre se trouvent à moins de 7 m
d’un feu OSM et une à moins de 4 m d’un mât PCRS associé. Elles servent
de contrôle uniquement. La couverture des annotations Panoramax est
discontinue et le relevé reste partiel.
