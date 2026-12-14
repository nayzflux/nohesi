# Débords et balcons courts de Lyon

## Résultat livré

Les 594 tuiles de `src/map/overhangs.js` contiennent 1 527 rives et 19 petits balcons sur six façades. Ces deux ajouts concernent en tout 1 349 bâtiments CityGML ordinaires, à proximité de la caméra. Le fichier pèse 58 190 octets avant compression. Les tuiles lointaines, monuments dédiés et contours OSM gardent leur géométrie. Aucune image, grille d'altitude ou réponse du géoservice n'est distribuée.

Les 16 788,56 m de rives correspondent à des débords dont le dessous existe déjà après recul de la façade. Une pièce de rive profilée, en retrait du contour, leur donne une épaisseur visible. La longueur, le sens et l'enveloppe viennent des mesures. Le profil de 11,5 à 16 cm, ses teintes et la ferronnerie des balcons sont des choix de rendu. Ils ne décrivent pas des matériaux ou des garde-corps relevés individuellement.

## Sources et limites

Les données de la Métropole de Lyon et du CRAIG sont utilisées sous Licence Ouverte 2.0. Les contrôles WFS ci-dessous concernent les réponses mises en cache le 14 décembre 2026. Pour les contrôles par secteur, cinq fenêtres de 420 m de côté sont définies dans `overhang_sources.py`, avec un plafond de 1 200 objets par fenêtre. Ces chiffres ne sont pas des totaux métropolitains.

| Source | Rôle |
|---|---|
| [Maquettes texturées 2018, couche BATIS](https://www.data.gouv.fr/datasets/maquettes-3d-texturees-2018-des-communes-de-la-metropole-de-lyon) | Arêtes communes entre murs et pans de toit des 71 233 solides des caches du jeu. Altitudes NGF et pente locale. |
| [Volumes de toiture 3D 2018](https://www.data.gouv.fr/datasets/volumes-de-toiture-3d-2018-du-bati-de-la-metropole-de-lyon) | Contrôle indépendant du format WFS sur 2 633 volumes. 27 512 des 28 237 sommets extérieurs ont un Z nul. 7 210 des 13 733 segments de 2,6 m ou plus correspondent aux extrémités d'une arête sélectionnée à 15 cm près. Pour 5 774, les deux extrémités entrent aussi dans la plage attributaire à 25 cm près. Le contour brut du WFS ne fournit donc pas une hauteur de rive fiable. |
| [Toits sur toits 2015](https://www.data.gouv.fr/datasets/toits-sur-toits-3d-2015-du-bati-de-la-metropole-de-lyon) | Garde-fou sur les volumes posés sur d'autres toitures. 15 364 entités récupérées, 10 592 anneaux dans la fenêtre locale élargie. Veto si le milieu d'une arête longe un contour secondaire à moins de 50 cm et que son altitude diffère de moins de 90 cm de la médiane des sommets. L'ancienneté de la couche limite sa portée. |
| [PCRS façade](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-facade) | Pied du mur mesuré, via les enregistrements de recul `mesh_recess.py` dont le score dépasse 180. La valeur de ce score n'est pas une probabilité. |
| [PCRS proéminences](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-proeminence-bati) | Contrôle de 3 846 entités. 13 362 des 13 782 sommets ont un Z nul. Ces saillies au trottoir comprennent notamment des perrons, vérandas et devantures. Aucune ne sert à déduire un étage de balcon. |
| [LiDAR 2023, CRAIG et Métropole](https://drive.opendata.craig.fr/s/opendata?path=/altimetrie/2023_grand_lyon) | Grille du jeu à 25 cm, classes 1 et 6, corroborée par le MNS à 1 m incluant le sol. |
| [Photomaillage 3D 2023](https://www.data.gouv.fr/datasets/photomaillage-3d-de-la-metropole-de-lyon) | Profondeurs rectifiées à douze échantillons par mètre dans le repère du mur et baies mesurées du jeu. Les occultations et les ouvertures extrapolées sont exclues. |

## Sélection et contrôles

Sur 794 785 arêtes d'égout potentielles, le masque des toits secondaires en écarte 25 336. Parmi 12 044 lectures de recul CityGML, 7 023 ont un pied de mur PCRS assez documenté, au moins 30 cm de saillie aux deux extrémités et une surface verticale suffisante. Pour 4 375 murs, le toit de 2018 coïncide sur plus de 74 % de la largeur à moins de 11,5 cm en plan et 14 cm en altitude. La normale doit pointer vers l'extérieur du toit.

Les retours LiDAR doivent suivre le pan à 33 et 65 cm en retrait, avec une cassure vers le bas de 1,6 m ou plus à l'extérieur. La grille fine exclut le sol. On exige une cote réellement inférieure dans le MNS complet à 1,25 m du bord. Une donnée absente seule ne peut jamais qualifier la cassure. Une majorité des retours à 14 cm du bord doit également suivre le pan.

Les stations sont espacées d'environ 25 cm. Une sur cinq reste hors du calcul d'acceptation. Pour les 2 436 rives candidates avant contrôle dans le moteur, 20 411 des 21 488 stations réservées confirment conjointement toit et rupture, soit 95,0 %. Sur les 1 527 rives finalement distribuées, cette confirmation porte sur **12 566 des 13 246 stations réservées, soit 94,9 %**. Il s'agit d'une cohérence locale sur un même levé. Des stations voisines peuvent partager une cellule du MNS à 1 m. Ce pourcentage n'est pas un taux de précision des bâtiments ou des balcons.

Le contrôle conserve la grille de projection initiale par tuile. En recalculant la transformation affine de Lambert-93 sur la seule emprise filtrée, les cellules voisines sélectionnées changent occasionnellement. Dans cet essai de sensibilité, 1 524 des 1 527 rives restent au-dessus de tous les seuils.

Pour les balcons, 7 970 façades disposent d'un repère photographique utilisable. On cherche une saillie compacte de 48 à 135 cm par rapport aux retours situés 1,25 m au-dessus et au-dessous, avec retour au mur des deux côtés. Des 524 reliefs identifiés, 147 passent les contrôles de baie haute, de position et d'absence de conflit. Seuls 19 se répètent sur un étage voisin ou une baie voisine avec des dimensions compatibles. Leur fonction de balcon reste une interprétation de ces observations. Aucune baie ni aucun étage supplémentaire n'est créé.

Le rejeu du moteur sur 727 tuiles retire les 909 rives qui ne sont pas réellement posées. Il impose le succès du recul, un bord horizontal continu sur les triangles supérieurs et le dégagement routier, y compris les tunnels. Les balcons passent par le support et les contrôles de gabarit existants de la façade. Le nouvel élément s'ajoute à la copie locale du relevé de baies pour éviter les doubles garde-corps. La forme de rive tient dans le débord existant, au-dessus du passage, sans second dessous ni nouvelle collision.

## Régénération hors ligne

Prérequis locaux du jeu : solides municipaux, repères, relevés et profondeurs rectifiées des façades, sondages `recess` et `apertures` compilés, MNS `mns_1m.tif` et grilles `roof-lidar.py`. Les fichiers de travail restent dans `F:/lyon-work/overhangs` (variable `LYON_OVERHANGS`). Le premier script seul a besoin d'accéder au service de données pour peupler les trois fichiers WFS manquants.

```powershell
python -B scripts/geo/overhang_sources.py
python -B scripts/geo/overhang_edges.py
python -B scripts/geo/overhang_fit.py
python -B scripts/geo/overhang_balconies.py
node scripts/overhang-pack.mjs
node scripts/overhang-check.mjs --filter
node scripts/overhang-check.mjs
python -B scripts/geo/overhang_fit.py --published
python -B scripts/geo/overhang_tests.py
node --test --test-concurrency=1 test/overhang.test.js test/architecture.test.js
```

Le premier rejeu filtre la table de candidats. Le second s'assure que le moteur local, avec relevés chargés, reproduit chaque entrée et n'émet aucune double rive aux mêmes extrémités décimétriques. En jeu, un relevé de façade absent, non encore chargé ou incompatible laisse le modèle d'origine intact.
