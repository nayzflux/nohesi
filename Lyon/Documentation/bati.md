# Reconstruction du bâti lyonnais

## Ce qui est disponible

Le socle couvre les 67 secteurs de la [maquette CityGML 2018 de la Métropole de Lyon](https://data.grandlyon.com/portail/fr/jeux-de-donnees/maquettes-3d-texturees-2018-communes-metropole-lyon). Il conserve les murs extérieurs, les pans de toit et les cours. Les murs proches d’une rue peuvent être remplacés par des relevés plus détaillés via l’identifiant du bâtiment ou de la surface. Le modèle ne comporte ni appartement, ni pièce, ni cloison intérieure.

| Produit dans Cache/bati | Usage |
| --- | --- |
| Plan-Lyon.html | Carte interactive locale. Ouvrir le fichier depuis le disque dans un navigateur moderne |\n| meshes/ et index-metropole.json | 156 715 objets CityGML dans 6 652 dalles. 11 765 783 triangles et 19 038 839 sommets |
| empreintes.gpkg, couche batiments | Emprises indexées en Lambert-93, hauteurs, dates et adresses quand disponibles |
| empreintes/E…_N….geojson | Les mêmes empreintes par dalle, en EPSG:2154 explicitement déclaré |
| diagnostic.json, batiments-a-verifier.csv | Comparaisons altimétriques et territoriales |
| audit.json, ecarts-geometrie.json | Intégrité des NPZ, surfaces projetées et orientation des murs contrôlables |
| actualisations/comparaison.gpkg | Comparaison avec les bâtiments IGN actuels et le cadastre 2026 |
| actualisations/meshes/ et actualisations/index.json | 3 841 volumes complémentaires LOD1 dans 1 893 dalles, 106 945 triangles |
| actualisations/reprises/ | Sept emprises 2018 quasi nulles reprises par seize enveloppes en surface, 424 triangles |\n| actualisations/to-lyon/meshes/ | Opération de remplacement à la Part-Dieu, 69 916 triangles |
| actualisations/to-lyon/To-Lyon.glb | Inspection de la tour, de l’hôtel, du porte-à-faux et de la galerie dans Blender |

Les 156 715 identifiants CityGML ne sont pas un décompte de parcelles ou de logements. Un objet peut regrouper plusieurs volumes et plusieurs bâtiments contigus. La BD TOPO divise différemment ces mêmes îlots. Les deux effectifs ne se comparent donc pas directement.

## Intégration dans le moteur

Le référentiel horizontal des archives est le RGF93 CC46. Les scripts transforment X et Y avec pyproj de EPSG:3946 vers EPSG:2154 et conservent les hauteurs métriques. Les cotes sont compatibles avec le nivellement NGF-IGN69 du MNT. L’export RhinoCity de Meyzieu ne mentionne pas explicitement son système de coordonnées. Sa boîte englobante CC46 et la correspondance avec le secteur WFS 69282 ont servi à confirmer la projection.

Une dalle E842750_N6519000 prend le nom de son coin sud-ouest. L’affectation utilise le centroïde de l’emprise, sur un pas de 250 m. Le bâtiment reste entier, y compris au-delà des bords de dalle. Pour sélectionner une zone, employer les bounds_min et bounds_max réels de chaque entrée de index-metropole.json ou interroger le GeoPackage. Pour éviter les doublons autour d’un bâtiment détaillé, exclure ses triangles sur toutes les dalles chargées puis compacter les sommets.

Chaque fichier remplissant le motif meshes/E…_N…_matériau.npz s’ouvre avec np.load(path, allow_pickle=False).

| Tableau | Type et forme | Signification |
| --- | --- | --- |
| vertices | float64 N × 3 | Est, nord, altitude absolus en mètres. Soustraire l’origine locale avant conversion en float32 |
| faces | int32 M × 3 | Indices à partir de zéro, sens antihoraire depuis l’extérieur en repère direct. Inverser le sens une seule fois si le moteur utilise une réflexion |
| color | uint8 N × 3 | Couleur sRGB. Appliquer la conversion sRGB vers linéaire une seule fois |
| uv | float32 N × 2 | Coordonnées de chaque surface en mètres. En façade U va vers la droite en regardant le mur de l’extérieur et V monte depuis son pied |
| wall_size | float32 N × 2 | Largeur et hauteur du polygone local, disponibles sur les murs |
| levels | uint8 N | Indication de niveaux quand connue, zéro sinon. Le nombre d’étages n’est pas garanti pour chaque façade d’un objet composé |
| building_id | int32 M | Identifiant du bâtiment associé à chaque triangle |
| surface_id | int32 M | Position du polygone dans sa catégorie à partir de zéro, indépendante par bâtiment. Pour l’identifier, associer bâtiment, catégorie et position |
| color_source | uint8 N | Origine de la couleur, décrite ci-dessous |
| material, role | chaînes scalaires | Matériau de base et rôle barrier attendus par l’assembleur |

Pour les LOD2, building_id vaut le code INSEE privé de 69000, multiplié par 1 000 000, puis augmenté du rang du bâtiment à partir de 1. Cet identifiant reste stable pour les mêmes fichiers sources. La correspondance avec l’identifiant d’origine gml_id est dans empreintes.gpkg. Les deux types de murs stone et concrete acceptent un masque de fenêtres projetées. Leur distinction, basée sur l’époque et le type de volume, est indicative. Elle n’est pas une analyse chimique des matériaux.

Triangulation dans le repère local de chaque surface avec mapbox-earcut. Les trous sont maintenus, y compris dans les cours. GEOS permet une reprise des surfaces dont l’aire diffère sensiblement. Les anneaux présentant une imprécision de fermeture de moins de 2 mm sont refermés. Les semelles GroundSurface servent aux empreintes et aux contrôles. Elles ne constituent pas une plaque de rue ou un plancher dans le jeu.

## Origine et limites des couleurs

| Code | Source |
| --- | --- |
| 0 | Palette indicative ou matériau de synthèse |
| 1 | Mesure sur le pan de toit dans l’orthophoto |
| 2 | Mesure sur une surface de façade dans les clichés obliques CityGML |
| 3 | Toiture masquée, teinte issue d’autres surfaces de la même construction |
| 4 | Façade masquée, teinte issue d’autres murs du même bâtiment |

La [vue orthophotographique 2023](https://www.data.gouv.fr/datasets/orthophotographie-2023-de-la-metropole-de-lyon) a été lue à 40 cm par pixel à partir de la pyramide extraite par l’outil terrain. Les échantillons proviennent de l’intérieur de chaque triangle, avec filtrage des ombres profondes et des couronnes d’arbres. 1 153 155 pans ont une mesure directe, 215 sont complétés par les autres pans du bâtiment et 1 632 conservent une palette de repli.

Les trois arrondissements 2, 3 et 7 disposent de 9 519 atlas photographiques d’origine. Les UV de prise de vue sont distinctes des UV métriques du jeu. L’extraction des teintes évite les joints, les ombres et les points spéculaires. Le Pavillon Vert du 56 quai Rambaud conserve ses pixels verts, normalement écartés comme végétation. Cette singularité est confirmée par [la fiche du bâtiment](https://immobilier.jll.fr/location-bureaux/bureaux-a-louer-lyon-69002-676710).

176 806 polygones de façade ont une teinte directement mesurée et 14 595 utilisent une autre face de l’immeuble. Onze surfaces du premier lot restent sans mesure utile. Les autres secteurs utilisent encore la palette provisoire. Les couleurs photographiques conservent une part d’éclairage et de vieillissement. Elles ne constituent pas une mesure d’albédo. Les photos brutes ne sont pas projetées sur les bâtiments du jeu.

## Mesure des écarts

La comparaison utilise les contours INSEE du catalogue WFS et le [modèle numérique de terrain 2023](https://www.data.gouv.fr/datasets/modele-numerique-de-terrain-2023-de-la-metropole-de-lyon) à partir de son aperçu de 2 m. Le pilote dispose en plus du terrain à 25 cm dérivé du lidar local. Le diagnostic mesure le pied minimal du bâtiment moins le dixième percentile des cotes des sommets de son emprise. Une valeur négative signifie que le bâtiment est légèrement engagé dans le sol. La médiane est de −0,261 m pour les 156 451 objets couverts par le MNT et de −0,311 m pour les 1 096 objets couverts par le relevé pilote. Une base plane à flanc de colline ne peut coïncider avec toute la chaussée.

3 301 objets ont une différence positive supérieure à 30 cm sur ce test et 716 dépassent un mètre. Ces chiffres regroupent notamment des passages, des plateformes et des terrains modifiés depuis 2018. Il faut examiner les écarts avant de créer des soubassements. Aucune correction verticale uniforme n’a été appliquée.

Le GeoPackage actualisations/comparaison.gpkg repose sur la [BD TOPO IGN](https://www.data.gouv.fr/datasets/bd-topo-r), la couche WFS BDTOPO_V3:batiment et le [PCI DGFiP traité par Etalab en septembre 2026](https://cadastre.data.gouv.fr/datasets/cadastre-etalab). Les requêtes IGN ont été effectuées le 19 décembre 2026 sur 92 emprises de 3 km, en 139 pages. Le millésime d’observation propre à chaque bâtiment demeure variable.

| Couche | Contenu |
| --- | --- |
| ign_actuel | 312 592 objets distincts dont un point intérieur se trouve dans la Métropole. Les champs cover_2018 et matched_2018 décrivent le recouvrement et le meilleur correspondant |
| comparaison_absences | 5 038 cas admissibles avant contrôle du cadastre et de la voirie |
| ajouts | 3 841 candidats retenus après contrôle, dont 3 644 confirmés par observation récente et 197 étayés par les données cadastrales |
| absences_ign_a_verifier | 2 050 anciens volumes peu couverts par l’IGN. Une faible intersection ne suffit pas à démontrer une démolition |
| operation_to_lyon | Les quatre emprises de la reconstruction particulière de la Part-Dieu |

Pour les ajouts, la sélection écarte les constructions légères, les objets hors service, les surfaces inférieures à 30 m², les hauteurs hors de 2,5 à 125 m et les mesures trop imprécises. Elle demande une méthode altimétrique directe par corrélation ou photogrammétrie, puis une observation postérieure à 2018 ou un recouvrement cadastral supérieur à 80 % accompagné d’un indice de création récent. Les géométries proches des axes routiers et celles en conflit sont signalées. Les volumes LOD1 utilisent les hauteurs IGN avec un toit plat provisoire. L’orthophoto 2023 n’est pas employée quand une date de l’objet est postérieure à 2023.

### Emprises quasi nulles

Le groupe optionnel actualisations/reprises associe sept emprises 2018 dont l’élévation apparente ne dépasse pas 30 cm à seize constructions actuelles. Les trois cas où le test de normales est majoritairement inversé sont des objets entièrement sous le sol à Saint-Priest. Le contrôle complémentaire de la dalle lidar 18505_51685 a confirmé huit emprises en surface, avec utilisation de la médiane des points classés bâtiment. Quatre autres objets sont confirmés par photogrammétrie et les quatre derniers par corrélation altimétrique et cadastre. Pour cette couche aussi, son masque dans remplacement.json et ses NPZ vont ensemble.

### Contrôle des fichiers

L’audit de chaque NPZ retrouve au moins un mur et une toiture par objet. Le contrôle a remis dans le bon sens 597 murs de pied et 10 195 petits triangles de toit sans déplacement des sommets. Il reste 42 triangles ambigus sur 822 368 triangles de murs testés au voisinage d’une limite de semelle. Les 1 448 triangles de la couche 2018 signalés pour une aire UV négative concernent la paramétrisation, qui doit être vérifiée avant tout placage photographique direct. Les quatre triangles UV de la sous-face de To-Lyon sont orientés volontairement vers le bas. Le contrôle de triangulation signale 52 écarts d’aire de polygones, soit 14,46 m² cumulés, sans perte d’objet. L’intersection mesurée des ajouts LOD1 et des empreintes 2018 ne dépasse pas 0,000045 m² au total à pleine précision.

La carte Plan-Lyon.html permet de filtrer les mesures de couleurs en façade, les ajouts provisoires et les deux groupes de remplacement. Elle représente les emprises simplifiées au décimètre. Elle retrouve 156 715 objets dans la vue 2018, puis 160 563 avec tous les compléments et masques actifs. Les couches d’hydrographie facultatives viennent de la BD TOPO IGN via Donnees/eaux/bdtopo.geojson.gz. Le test du chargement, de la sélection d’une emprise et de la bascule entre époques peut être rejoué avec Node.js 22 ou supérieur et la commande node Outils/bati/test_plan.cjs.

## To-Lyon et son socle

La tour est identifiée dans la BD TOPO par BATIMENT0000002275866178. La cote de hauteur renseignée est de 170,1 m, cohérente avec les [170 m annoncés à la livraison](https://france.vinci-construction.com/fr/livraison-tour-to-lyon/). Les dimensions de façade reprennent la trame nominale de 1,35 m et l’inclinaison de 15 degrés du [dossier de Dominique Perrault Architecture, pages 12 et 13](https://www.perraultarchitecture.com/data/projet/fiche/2122/20190912_dp_to_lyon_3aa40.pdf). L’ensemble comporte le volume de l’hôtel et une [galerie en liaison avec la gare](https://www.lyon-partdieu.com/operations/to-lyon/).

Le [nuage lidar 2023](https://www.data.gouv.fr/datasets/nuage-de-points-lidar-2023-de-la-metropole-de-lyon), dalle 18445_51745, permet de situer la sous-face de la saillie sud vers 179,10 m NGF. Le modèle laisse libre le parvis inférieur. La toiture de la tour est reconstruite depuis 137 579 points utiles, avec une cote de terrasse de 334,03 m et cinq groupes de volumes techniques. La campagne a eu lieu pendant la fin du chantier. Les hauteurs de niveau, la disposition exacte de chaque panneau, les couleurs des vitrages, la cour d’hôtel et les volumes de la galerie sont encore des estimations. Les espaces intérieurs ne sont pas modélisés.

Activer ensemble les trois NPZ du dossier actualisations/to-lyon/meshes et le masque remove_building_ids de remplacement.json. Ce masque vise uniquement les six bâtiments anciens qui recouvrent le programme. L’activation de la tour sans le masque laisserait apparaître des bâtiments en double. Les vitrages explicites et le métal n’appellent pas de shader de fenêtres procédurales. Le GLB d’inspection est en mètres et les métadonnées indiquent l’origine locale E 844500, N 6519450, H 168. Il ne faut pas charger en même temps le GLB et les NPZ d’une même opération.

## Reconstruire les données sur un autre ordinateur

Les scripts repèrent la racine du projet par leurs chemins relatifs. Utiliser Python 3.13 et les bibliothèques SIG de Outils/geo-requirements.txt. Le paquet supplémentaire mapbox-earcut est local à Cache/bati/deps. Depuis la racine du projet, adapter la première ligne au chemin de l’interpréteur.

~~~powershell
$geo = "$HOME\Dev\NoHesi\Outils\geo\Scripts\python.exe"
& $geo -m pip install --no-deps --only-binary=:all: --target Cache\bati\deps mapbox-earcut==2.1.0
& $geo Outils\bati\test_bati.py
& $geo Outils\bati\reproduire.py
~~~

La commande précédente utilise les sources déjà présentes. Pour reconstituer les seules données manquantes du bâti, ajouter --fetch à reproduire.py. L’accès réseau est séquentiel. Les archives CityGML sont lues en tête pour la géométrie ou par plages vérifiées pour les atlas. Seuls les membres utiles sont enregistrés. Les fichiers de provenance conservent l’URL, la date de récupération, le SHA-256 ou le CRC ZIP. Le flux complet de bâti représente de l’ordre de 16 Go lors d’une installation vierge, hors ressources mutualisées.

Les étapes de terrain et de réseau doivent avoir produit Donnees/terrain/Ortho2023_CC46_40cm.tif, Donnees/reseau/MNT2023_Altitude_50cm.tif, Cache/releves/sol.tif, Cache/reseau/axe.npz et Cache/reseau/troncons.json.gz. Le mode --geometrie permet de s’arrêter à la couche LOD2 et aux teintes de toits avec pour seule ressource mutualisée l’orthophoto. Le mode --pilote est destiné à un cache vierge pour travailler uniquement sur Lyon 2, 3 et 7.

~~~powershell
& $geo Outils\bati\atlas.py 69382AM1 69383AL72
& $geo Outils\bati\audit.py
~~~

La première commande extrait les associations entre anneaux CityGML et coordonnées d’atlas. Le fichier produit dans Cache/bati/atlas contient les chemins JPEG, les dimensions en pixels et les positions xyz et uv. Les UV photo ont leur origine en bas à gauche. La seconde commande contrôle les archives du jeu et les rapproche de leurs emprises. La variante --corriger applique la réorientation sur les fichiers concernés. Après une correction ciblée d’un seul secteur, rejouer cette variante avant assemblage final.

## Crédits à conserver

- Métropole de Lyon, [maquettes 3D texturées 2018](https://www.data.gouv.fr/datasets/maquettes-3d-texturees-2018-des-communes-de-la-metropole-de-lyon).
- Métropole de Lyon, CRAIG et GEOFIT, orthophotographie de l’été 2023 et Mont Verdun de septembre 2024. Métropole de Lyon, MNT et lidar 2023.
- IGN, BD TOPO, extraction WFS du 19 décembre 2026. DGFiP et Etalab, cadastre de septembre 2026.
- Ces jeux sont diffusés sous [Licence Ouverte 2.0](https://www.etalab.gouv.fr/wp-content/uploads/2017/04/ETALAB-Licence-Ouverte-v2.0.pdf). Les fiches de l’architecte et du constructeur ont servi de références factuelles. Aucune image de ces publications n’est intégrée aux textures.

