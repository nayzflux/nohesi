# Relief natif Unreal Landscape

Les rasters et les manifestes d’import se trouvent dans `Cache/paysage`. Ils constituent une livraison indépendante des maillages statiques du jeu. Avant de remplacer un sol dans la carte jouable, contrôler dans Unreal les collisions, les trémies et les niveaux de détail. Les vérifications décrites ici sont effectuées sur les données, hors moteur.

## Choisir le domaine

| Manifeste autonome | Pas | Sommets X × Y | Composants X × Y | Quads par section | Dalles |
| --- | --- | --- | --- | --- | --- |
| `pilote.json` | 0,50 m | 3 025 × 2 017 | 24 × 16 | 63 | 3 × 2 de 1 009² |
| `metropole.json` | 4 m | 8 161 × 11 221 | 16 × 22 | 255 | 8 × 11 de 1 021² |

Chaque composant contient deux sections par axe. Le [guide technique Landscape d’Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/landscape-technical-guide-in-unreal-engine) décrit ces contraintes. Le moteur 5.9 local accepte aussi des sections de 255 quads dans `LandscapeConfigHelper.cpp`. La grille régionale contient 352 composants. La grille de détail propose 384 composants et couvre 1 512 × 1 008 m. Le pas de 4 m convient au relief général. Conserver les sols routiers et les ouvrages détaillés indépendants.

Pour un seul acteur, suivre [l’import de Landscape](https://dev.epicgames.com/documentation/en-us/unreal-engine/importing-and-exporting-landscape-heightmaps-in-unreal-engine) ou lire le manifeste depuis le module d’éditeur. Pour un import par morceaux avec [World Partition](https://dev.epicgames.com/documentation/en-us/unreal-engine/world-partition-in-unreal-engine), utiliser les fichiers de `tuiles.json` et leurs positions en cm. Les bords de deux dalles ont un sommet en commun. Éviter d’additionner les deux acteurs autonomes dans une même carte.

Pour emboîter le pilote et la région, importer ensemble `metropole-avec-pilote.json` et `pilote-avec-metropole.json` en version continue. Le masque régional ouvre l’intérieur du pilote et un fondu sur 8 m raccorde les deux grilles. Les 95 887 points communs du relief source coïncident bit à bit. Le rapport `emboitement/controle.json` porte sur le maillage natif. Vérifier également les changements de LOD et la collision dans l’éditeur.

## Convention d’import

Tous les chemins du JSON sont relatifs à `Cache/paysage`. Passer à `ALandscape::Import` les bornes inclusives de (0,0) à (width−1,height−1), puis `sections_per_component` et `quads_per_section`. Appliquer directement `location_cm` et `scale` à l’acteur sans recentrage. Le premier sommet est au nord-ouest. X va vers l’est et Y vers le sud. Conserver l’ordre des lignes, sans retournement.

La projection est Lambert 93 (EPSG 2154) et les altitudes sont NGF-IGN69. En mètres, X = E − 843000, Y = 6519000 − N et Z = H − 160. Le R16 brut est un entier non signé de 16 bits en petit-boutiste. Le code est arrondi à partir de (H − 360) × 100 + 32768. Avec une échelle Z de 128 et une origine Z à 20 000 cm, le décodage de `LandscapeDataAccess.h` restitue le centimètre. L’arrondi maximal de 5 mm concerne l’encodage. La précision réelle des relevés dépend de leur source.

| Couche | Utilisation |
| --- | --- |
| `base.r16` | MNT de la Métropole 2023 à 50 cm, complément IGN RGE ALTI à 5 m, LiDAR et trémies du pilote avec transition sur 24 m. |
| `source.r8`, `communes.r8` | Codes de provenance et communes décrits dans `base.json`. Les lacunes extérieures à la Métropole sont masquées. |
| `relief.r16` | Support abaissé localement sous les routes et l’eau. Les tabliers, tunnels, murs et autres surfaces superposées demandent leur géométrie propre. |
| `Fond`, `Herbe`, `Mineral`, `Talus` | Quatre poids R8 de somme 255, d’après les masques CoSIA de `Cache/terrain`. |
| `Visibility.r8` | 255 pour les trous, 0 pour le terrain visible. Utiliser la couche de visibilité native et un matériau de trou Landscape. Les rampes étroites requièrent le pilote. |
| `DensitePCG.r8` | Densité pour la végétation basse, nulle sur voies, eau, ouvertures et appuis. Échantillonner indépendamment des quatre poids. |
| `traitements.r8` | Drapeaux 1 voies, 2 voirie détaillée, 4 ouvertures, 8 Rhône, 16 autres eaux, 32 supports de maillage. |

## Quais et niveaux de détail

Le polygone utilisé par `Outils/ville/berges.py` est élargi de 5 cm. Les quatre sommets de chaque cellule touchée sont placés au moins 32 cm sous le plan d’eau. Le contrôle vérifie les deux diagonales. Les 40 650 sondages de Courmont sont sous le niveau du Rhône après traitement. Les bandes de remblai `Cache/paysage/meshes` complètent la face terrestre derrière les murs pour la seule variante Landscape.

Les niveaux de détail grossiers peuvent faire ressortir le sol devant un mur. `pilote/controle-quais.json` liste les composants à maintenir au LOD0 lors des essais. Une autre protection est fournie dans `materiaux/T_ReculRhone.png`, en gris linéaire non compressé, sans sRGB ni mipmaps, filtré en bilinéaire avec Clamp. Pour le matériau Masked du seul terrain, les UV sont `(AbsoluteWorldPosition.xy - float2(-47200.,-50800.)) / 65536.`. Multiplier `LandscapeVisibilityMask` par `1 - step(0.5, T_ReculRhone.r)`. Cette protection agit sur le rendu. Le contrôle de collision reste nécessaire.

## Reproduction hors ligne

Depuis la racine du projet, avec l’environnement Python géospatial du projet et les caches mentionnés ci-dessus.

```powershell
python Outils/paysage/produire.py tout
python Outils/paysage/verifier.py tout
python Outils/paysage/rampes.py
python Outils/paysage/emboiter.py
python Outils/paysage/couronnements.py
python Outils/paysage/parements.py
```

Le premier script accepte aussi `pilote` et `metropole`. L’option `--recomposer` réemploie le relief source local après contrôle des tailles, dates et empreintes des fichiers. Après un transfert avec changement des dates, relancer sans cette option. Les contrôles dans chaque `controle.json` portent sur les empreintes des sorties, les 94 dalles, les 984 comparaisons de bords sur les six couches, la projection de 72 192 points et les dégagements sous les chaussées. La grille régionale couvre les 58 communes sans vide intérieur de données.

## Prochaine mise à jour

La livraison utilise le contour actuel du Rhône et les voies publiées dans `Cache/axes/meshes`. Après validation des prolongements Wilson et Université et de la prochaine révision routière, mettre à jour le contour partagé, étendre les tests et l’emprise du masque de matériau, puis recomposer et contrôler les deux domaines. Valider le résultat dans la carte d’essai, y compris les niveaux de détail et le passage des roues, avant de changer la carte jouable.
