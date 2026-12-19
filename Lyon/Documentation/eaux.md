# Rhône, Saône et plans d’eau de la métropole

[Carte des niveaux](../Cache/eaux/hydrographie.png) · [Inventaire](../Cache/eaux/index.json) · [Résultats des contrôles](../Cache/eaux/controle.json) · [Surfaces par commune](../Cache/eaux/communes.json)

Les surfaces 3D suivent les rives cartographiées et les altitudes mesurées pendant la campagne 2023. Les retenues, les canaux et les bras d’un même fleuve peuvent être à des niveaux différents. Le matériau de chaque surface peut être animé indépendamment du terrain. Le lot représente un état de référence. Une crue, un étiage ou le réglage d’un ouvrage nécessiteront d’autres observations.

## Périmètre livré

Les 825 dalles du terrain couvrent les 58 communes et leurs marges. La grille d’eau de 1 km regroupe les dalles terrain de résolutions différentes. Elle garde les deux rives lorsque la frontière administrative suit le milieu du lit, dans la limite de la couverture disponible.

| Mesure | Résultat |
|---|---:|
| Surface d’eau à l’intérieur des communes, pilote du Rhône inclus | 18,6022 km² |
| Surface des nouveaux maillages sur la grille terrain avec marges, hors pilote | 21,6098 km² |
| Dalles d’eau et fichiers de masques | 358 |
| Fichiers NPZ | 436, dont 164 `water` et 272 `basin` |
| Composantes de départ retenues | 511 du fond de plan communautaire et 48 de l’IGN |
| Sommets et triangles | 152 098 et 185 137 |
| Polygones de correction du terrain | 2 886 |

Les deux surfaces couvrent des périmètres différents et ne s’additionnent pas. Les surfaces sont des aires horizontales projetées en Lambert-93. Les [détails par composante](../Cache/eaux/surfaces.json) donnent les identifiants source, le découpage en dalles, les altitudes et les surfaces retirées pour le raccord.

Sur 58 communes examinées, 55 contiennent au moins une surface retenue. La BD TOPO signale à Charbonnières-les-Bains et Sathonay-Camp des bassins intermittents. Deux retenues de Poleymieux-au-Mont-d’Or ne sont pas confirmées comme surfaces en eau dans CoSIA 2023. Ces cas restent dans [l’inventaire à confirmer](../Cache/eaux/a_confirmer.geojson). L’absence de polygone retenu ne signifie pas l’absence de ruisseaux, de mares temporaires ou de petits points d’eau.

## Intégration dans le jeu

- Les coordonnées des fichiers `Cache/eaux/meshes/E842000_N6519000_water_decor.npz` et `..._basin_decor.npz` sont absolues. L’identifiant indique le coin sud-ouest en mètres. `vertices` contient Est, Nord et altitude NGF-IGN69 en `float64`. La projection horizontale est EPSG:2154. Soustraire l’origine locale avant la conversion en simple précision.
- `faces` contient des indices à partir de zéro en `int32`, avec enroulement antihoraire vu du dessus. `color` est un tableau sRGB `uint8` par sommet. `uv` contient deux valeurs `float32` en mètres. `role` vaut `decor`. La collision doit être traitée par les ouvrages, les chaussées et les berges. `material` vaut `water` pour les cours d’eau ou `basin` pour les plans d’eau et les zones humides.
- Pour chaque polygone de `Cache/eaux/masques/E842000_N6519000.geojson`, appliquer `zTerrain = min(zTerrain, h)` au terrain nu. La propriété `h` contient déjà l’altitude absolue à viser sous la surface libre. La marge de 28 cm est incluse et la cible arrondie vers le bas au centimètre. `min_eau`, `max_eau`, `id` et `matiere` documentent le niveau et la provenance. Les pentes sont subdivisées jusqu’à des carrés de 5 m. Garder les tabliers, murs et quais maçonnés indépendants de cette opération.
- Le maillage local décrit dans [Rhône](rhone.md) garde la priorité. Son empreinte exacte est obtenue par union des triangles de `Cache/rhone/meshes/water_decor.npz`. Elle comprend les passages sous les autres ponts et les bords sous les quais que le contour FPC seul omet. Les maillages régionaux et leurs masques en sont découpés. Appliquer également le traitement du terrain propre au pilote.

Le contrôle des masques mesure les écarts entre la surface calculée et la cote cible aux centres des triangles. Il ne garantit pas l’abaissement effectif d’un Landscape grossier. Sur les passages étroits, vérifier la résolution du terrain, les rives et les raccords aux ponts après import.

## Mesures et ouvrages

Le WFS de la Métropole a fourni 540 entités détaillées, soit 543 composantes. Les rives sont simplifiées avec une tolérance maximale de 7 cm en conservant la topologie. Les piscines, les résidus de moins de 1 m² et les surfaces situées hors du terrain sont écartés. Le complément IGN examine les surfaces permanentes en service au niveau du sol, de plus de 15 m², à plus de 3 m des géométries FPC et intersectant une commune. Au moins 40 % de chaque surface candidate doit être classée en eau dans CoSIA. Sur 178 candidates, 48 ont passé ce filtre, soit environ 4,91 hectares.

Le MNT 2023 est lu dans son système natif CC46, EPSG:3946, à 50 cm. Le calcul des altitudes emploie 2 546 938 positions de mesure FPC et 103 139 positions IGN, avec des pas de 0,5 à 5 m. Un échantillonnage complémentaire suit les sections étroites. Le niveau d’un plan d’eau calme est estimé par sa médiane. Pour les cours d’eau en pente, chaque composante possède son propre index de voisinage. Une médiane pondérée et une moyenne robuste estiment les cotes sur une grille de 25 m pour les grands biefs et de 5 m pour les cours secondaires. Chaque demi-carré porte un plan affine partagé entre les dalles. Les points anormalement hauts de certains tabliers sur le Rhône urbain sont écartés.

Au droit de la Guillotière, le raccord reprend le profil des mesures du pilote, à 162,301 m pour N = 6 519 000, avec une variation d’environ 3,07 cm par km vers le nord. Une transition progressive sur 450 m rejoint les cotes régionales au-delà d’une marge de 40 m autour de ce profil.

| Ouvrage ou secteur | Amont en m | Aval en m | Écart en m |
|---|---:|---:|---:|
| [Couzon sur la Saône](https://www.vnf.fr/vnf/dossiers-actualitess/les-barrages-de-la-grande-saone/) | 166,27 | 162,28 | 3,99 |
| [Seuil de la Feyssine-Saint-Clair](https://www.cnr.tm.fr/actualites/cnr-construit-une-passe-a-poissons-a-lamont-de-lyon-pour-favoriser-la-biodiversite-du-territoire/) | 164,36 | 162,76 | 1,60 |
| [Canal de Jonage](https://www.edf.fr/hydraulique-rhone-ain/amenagement-hydroelectrique-de-cusset) | 182,37 | 180,54 | 1,83 |
| [Cusset](https://www.edf.fr/hydraulique-rhone-ain/amenagement-hydroelectrique-de-cusset) | 180,32 | 165,67 | 14,65 |
| [Pierre-Bénite, canal](https://www.cnr.tm.fr/app/uploads/2022/09/FID_69_web_garage_amont_PB_2020_VF.pdf) | 162,24 | 150,71 | 11,53 |
| Pierre-Bénite, Vieux-Rhône | 162,24 | 153,02 | 9,22 |

Ces valeurs sont extraites du modèle à proximité des ouvrages repérés dans la BD TOPO. Les liens présentent les ouvrages. Les cotes ne constituent ni des consignes d’exploitation ni une mesure en temps réel. Plusieurs objets IGN décrivent parfois le même ouvrage. Le fichier [biefs.json](../Cache/eaux/biefs.json) donne les coordonnées testées et les identifiants. Les discontinuités de niveau sont conservées. Les ouvrages, les chutes, les écumes et le mobilier des quais restent à modéliser séparément hors du pilote.

## Contrôles et limites

- Les 2 348 points de jonction vérifiés entre dalles ont des écarts de hauteur et d’UV nuls. Les 28 points contrôlés aux limites du pilote concordent à mieux qu’un millimètre. Le recouvrement calculé est inférieur à 0,000001 m².
- Les 185 137 centres de triangles se situent dans leurs masques avec au moins 27,1 cm de marge au millimètre près. La pente reste sous 0,154 % sur 99 % de l’aire. Environ 202 m² dépassent 5 %. Les ressauts autour de E842434 N6505210 et E844450 N6505404 restent à vérifier localement.
- Sur 105 873 positions rééchantillonnées dans le MNT des principaux biefs, 95 % des écarts absolus sont inférieurs ou égaux à 6,5 mm. Ce contrôle interne décrit l’interpolation. Pour comparer aux retours LiDAR de classe 9, le calcul retient le point médian de mailles de 3 m à plus de 3 m des berges. Les 26 816 mailles retenues donnent dix comparaisons par bief sur cinq dalles. L’écart absolu médian varie de 1 à 10 cm selon le bief. Le 95e centile le plus élevé est de 15,1 cm. Le MNT et les nuages proviennent de la même campagne et ne constituent pas deux campagnes indépendantes.
- Douze composantes comportent des trous de mesure du MNT. Les mesures de la même composante sont reprises localement, jusqu’à 93,92 m de distance. Une seule surface de 256 m², `534-0`, utilise exclusivement le RGE ALTI à 5 m. Les détails sont consignés dans [limites.json](../Cache/eaux/limites.json).
- La section centrale du canal de Miribel entre E850152,59 et E855871,81 passe entièrement en dehors de la métropole, à environ 388 m au plus près de sa frontière. Son contour IGN couvre 0,4624 km², dont 0,1686 km² sur les marges du terrain. [limites.geojson](../Cache/eaux/limites.geojson) le conserve avec les contours FPC extérieurs pour une extension ultérieure. Ces polygones ne sont pas des masques de nivellement. Aucun terrain extérieur manquant n’est supposé plat.

## Reproduction sur une autre machine

Préparer l’environnement Python avec [les dépendances géographiques](../Outils/geo-requirements.txt) et les lots [réseau](reseau.md), [terrain](terrain.md) et [Rhône](rhone.md). Leurs fichiers partagés nécessaires sont `Donnees/reseau/MNT2023_Altitude_50cm.tif`, `Donnees/reseau/communes.geojson.gz`, `Donnees/terrain/cosia/*.gpkg`, `Cache/terrain/rge_5m.tif`, `Cache/terrain/index.json`, `Cache/rhone/eau.json` et `Cache/rhone/meshes/water_decor.npz`.

Depuis la racine du projet, en adaptant la première ligne si l’environnement est déplacé, exécuter l’une des commandes suivantes.

~~~powershell
$geo = Join-Path $HOME 'Dev\NoHesi\Outils\geo\Scripts\python.exe'

# Reconstituer les seules sources d'eau manquantes et produire les maillages
& $geo -B -u Outils/eaux/produire.py --fetch

# Refaire le calcul sans réseau avec les données déjà présentes
& $geo -B -u Outils/eaux/produire.py

# Contrôler le lot existant sans réécrire les maillages ni les masques
& $geo -B -u Outils/eaux/produire.py --controle
~~~

Les étapes s’enchaînent sur un seul fil de calcul. `sources.py` contrôle les couches, la licence, la pagination, les doublons et les empreintes des archives. `reperes.py` extrait la classe 9 des cinq dalles LAZ, plus une dalle partagée de Couzon si elle est disponible. `verifier_sources.py` confronte 30 entrées et les emprises du terrain à [reference.json](../Outils/eaux/reference.json). `mesurer.py`, `complements.py` puis `construire.py` produisent les échantillons, les niveaux et les maillages. `controle.py`, `limites.py` et `carte.py` publient les contrôles et la carte.

Pour retrouver le même millésime après un changement de PC, conserver aussi `Donnees/eaux` avec ses métadonnées et les sources partagées. Les services WFS sont actualisés et peuvent changer. Le contrôle s’arrête si les empreintes ou les limites du terrain diffèrent. Comparer les sources avant toute nouvelle version. Le mode `--creer` du vérificateur refuse d’écraser la référence existante.

La collecte propre à cette couche a représenté 78,8 Mo de réponses WFS décompressées et 307,2 Mo de fichiers LAZ, hors fiches de catalogue et index. Les limites de volume sont respectivement de 350 et 445 Mo. Le MNT, CoSIA, les limites communales, le terrain, le pilote du Rhône et les données de secours de l’IGN sont réutilisés depuis la copie locale.

## Prochaine session

1. Vérifier en conduite le passage sous les ponts, les bords de quais et les chenaux étroits après import de la carte. Contrôler les décalages éventuels entre le Landscape et les masques de terrain.
2. Modéliser les ouvrages et les chutes aux six secteurs de contrôle. Vérifier sur l’orthophoto les retenues incertaines et les ressauts locaux.
3. Étendre le terrain jusqu’au canal de Miribel extérieur et le niveler à partir des mesures disponibles. Valider chaque bief avant une éventuelle variation des niveaux selon les débits.

## Sources et attribution

Données publiques sous [Licence Ouverte 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/). Extraction du 19 décembre 2026.

- Métropole de Lyon, [surfaces en eau du fond de plan communautaire](https://www.data.gouv.fr/datasets/surface-en-eau-de-la-metropole-de-lyon), couche détaillée `fpcplandeaudetail`, et [limites des communes à partir de 2024](https://www.data.gouv.fr/datasets/communes-de-la-metropole-de-lyon-a-partir-de-2024).
- Métropole de Lyon, CRAIG, FEDER et Sintégra, [MNT 2023](https://www.data.gouv.fr/datasets/modele-numerique-de-terrain-2023-de-la-metropole-de-lyon) et [nuages de points LiDAR 2023](https://www.data.gouv.fr/datasets/nuage-de-points-lidar-2023-de-la-metropole-de-lyon).
- IGN, [BD TOPO](https://www.data.gouv.fr/datasets/bd-topo-r), couches `surface_hydrographique`, `construction_lineaire` et `construction_surfacique`, [CoSIA 2023](https://www.data.gouv.fr/datasets/cosia) pour le Rhône et [RGE ALTI 5 m](https://www.data.gouv.fr/datasets/rge-alti-r), livraison du 10 août 2023.
