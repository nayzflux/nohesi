# Grand Hôtel-Dieu de Lyon

Le lot remplace la parcelle CityGML `69382AL5` dans le secteur du pont de la Guillotière. L’enveloppe couvre **19 593 m²** après retrait de dix évidements géométriques. Certains évidements sont des décrochements ou subdivisions. Leur nombre diffère de celui des cours historiques.

## Ce qui a été construit

La façade du quai Jules-Courmont, les pans coupés et la rue de la Barre ont 66 axes de travées sur 16 plans mesurés. Les panneaux en pierre sont percés à l’emplacement des ouvertures. Les encadrements, petits-bois, auvents, corniches, denticules, colonnes ioniques, balustres et lanternes sont des volumes. Le porche sud du quai et l’accès à la galerie sous verrière comportent des passages ouverts. Le contrôle lance trois rayons à 1,4 m de hauteur dans chaque axe et vérifie que les enveloppes de collision laissent libres respectivement 18,3 et 12,0 m de profondeur.

Le grand dôme reprend deux profils mesurés séparément pour les pans d’ardoise et les arêtiers. Le dôme Pascalon, le lanternon des Quatre-Rangs et la verrière sont aussi présents. Les autres corps de bâtiment conservent 415 pans de couverture du modèle urbain de 2018. Une emprise provisoire basculée sur le quai en 2018 a été écartée. La géométrie des cours et des ailes arrière est moins détaillée. Le modèle distingue zinc, ardoise et tuile.

Il n’y a aucune pièce intérieure. Les UV de chaque baie vitrée vont de 0 à 1 avec origine en haut à gauche, U vers la droite et V vers le bas. Le rendu derrière le verre dépend du matériau de parallaxe du jeu. Les images de rue ont uniquement servi de références visuelles. Les textures et modèles 3D de tiers ne sont pas incorporés ici.

## Intégration dans la ville

| Fichier | Utilisation |
| --- | --- |
| `Cache/hotel/meshes/hotel_*.npz` | 8 lots avec 199 429 sommets et 195 980 triangles au total |
| `Cache/hotel/masque.geojson` | Polygone avec 10 anneaux intérieurs, sans marge. La découpe de la photogrammétrie applique son propre tampon |
| `Cache/hotel/recolement.json` | Empreintes SHA-256, cotes observées, statistiques et sources des panoramas |
| `Cache/hotel/marches.npz` | Extrait pour le lot voirie, propriétaire des marches et du trottoir au sud-est |
| `Cache/hotel/controle-*.png` | Images de contrôle Blender sur fond et sol neutres |

Le bâti générique doit exclure l’identifiant numérique `382000147` lorsque ce modèle est chargé. Les coordonnées E, N et H sont en mètres absolus Lambert-93 EPSG:2154 et NGF-IGN69. Les positions sont en float64, les triangles en int32, les couleurs sRGB en uint8 et les UV des fenêtres en float32. Faces antihoraires vues de l’extérieur. Les murs bas et les protections des vitrines sont rassemblés dans `hotel_barrier_stone.npz`. Les autres lots sont décoratifs. Certains décors sont des surfaces minces. Les reliefs et les verrières n’ont pas vocation à être des solides étanches ni des collisions.

## Mesures et contrôles

| Ouvrage | Est en m | Nord en m | Sommet observé en m IGN69 |
| --- | ---: | ---: | ---: |
| Grand dôme de Soufflot | 842 776,45 | 6 519 352,20 | 226,81 |
| Pascalon | 842 702,93 | 6 519 254,21 | 229,83 |
| Quatre-Rangs | 842 759,24 | 6 519 433,63 | 214,75 |

Les points les plus hauts comprennent bâtons, croix ou tiges terminales. Ces cotes ne représentent pas la hauteur au-dessus de la rue. Au pied du bâtiment, le trottoir mesure environ 169,8 m au pan coupé sud et 167,9 m devant l’aile basse du quai. Les relevés du lot voirie matérialisent la rupture de niveau.

Sur 23 115 retours LiDAR de classe bâtiment entre 201,4 et 210,6 m, l’écart médian au profil en plan des pans droits du grand dôme est de **3,1 cm**, avec un 95e centile de 23,3 cm. La mesure utilise la plus grande différence signée entre chaque coordonnée locale absolue et sa demi-portée interpolée, puis sa valeur absolue. Elle inclut les nervures et les petits ornements. Pour les 66 axes de travées, l’écart absolu médian aux cotes locales de sol est de 1 cm.

Ces valeurs mesurent l’ajustement aux observations ayant servi au calage. Elles ne démontrent aucune exactitude absolue au centimètre. La [fiche LiDAR](https://www.data.gouv.fr/datasets/nuage-de-points-lidar-2023-de-la-metropole-de-lyon) annonce une précision de 20 cm en plan et de 10 cm en altitude. La statuaire, les motifs sculptés, les ferrures, certains châssis, les couleurs et les façades des cours ont été interprétés. Les commerces ont des vitrines simplifiées et les enseignes de marques sont omises. L’état réel varie suivant la date de prise de vue.

Les images Blender contrôlent les proportions, les raccords et la lisibilité à hauteur de conducteur. Le fond, les matériaux et le sol plat de ces vues sont provisoires. L’intégration du relief, des rues, des lumières, de la végétation et des reflets se fait dans le projet Unreal.

- [Vue depuis le pont](../Cache/hotel/controle-pont.png)
- [Élévation depuis le Rhône](../Cache/hotel/controle-rhône.png)
- [Grand dôme](../Cache/hotel/controle-dome.png)
- [Entrée du quai](../Cache/hotel/controle-detail.png)
- [Pavillons sud](../Cache/hotel/controle-barre.png)
- [Couvertures et cours](../Cache/hotel/controle-toits.png)

## Reproduction du calcul

Les sources sont partagées avec les lots façades, relevés et voirie. Le calcul principal est hors ligne. Depuis la racine du projet, en PowerShell avec l’environnement géographique du projet déjà installé, exécuter les commandes suivantes.

```powershell
$geo = "$HOME\Dev\NoHesi\Outils\geo\Scripts\python.exe"
& $geo Outils\hotel\hotel.py
& $geo Outils\hotel\valider.py
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --factory-startup --python Outils\hotel\controle.py -- dome pont croix detail sud barre toits rhône
```

Le générateur lit `Donnees/facades/LYON_2EME_BATI_2018.gml`, `Donnees/voirie/facadepcrs.geojson` et `Cache/releves/ortho.tif`. La validation utilise les dalles LiDAR `Donnees/releves/18425_51745.laz` et `18425_51750.laz`. Les relevés et le dessin des coupes sont reproductibles avec `releves.py`, `toiture.py` et `profils.py`. Les fonctions de `panoramas.py` permettent de reprojeter une vue de contrôle depuis l’index `Donnees/hotel/ign-index.geojson`. Le manifeste `Outils/hotel/vues.json` contient 24 cadrages et les empreintes des fichiers source. La commande facultative `& $geo Outils\hotel\panoramas.py --vues` télécharge les images manquantes et recrée les perspectives dans `Cache/hotel/references`. Les séquences IGN de novembre 2025 et juin 2026 utilisées ici demandent un décalage d’azimut d’environ 180° pour orienter correctement les images.

Les index locaux des surfaces CityGML et des polylignes PCRS correspondent aux versions des sources téléchargées le 19 décembre 2026. Pour changer de millésime ou de périmètre, vérifier les identifiants, les numéros de surfaces et l’ordre des lignes, puis reconstruire les caches `bldg.json` et `points.npy`. Le changement de millésime demande un nouveau contrôle de calage.

## Contrôle du quai face au bâtiment

L’objet CityGML `69382_PUBLIC12` de 2018 comprend deux volumes sur le quai. Les relevés ultérieurs montrent une promenade en revêtement rouge bordée d’une station Vélo’v, de candélabres et d’arbres vers le nord. Les deux volumes sont à écarter du bâti générique. Ce contrôle est indépendant du masque du monument.

| Surface 2018 | Hauteur de toit IGN69 | Retours LiDAR dans l’emprise | Dont classe bâtiment |
| ---: | ---: | ---: | ---: |
| 316,84 m² | 179,78 m | 25 484 | 0 |
| 37,91 m² | 175,45 m | 3 812 | 0 |

La [superposition des deux polygones sur l’orthophotographie](../Cache/hotel/public12-traces.png) et [la vue depuis le pont du 3 juin 2026](../Cache/hotel/references/view345_226.jpg) montrent l’espace libre. Cette dernière vue est une projection du [panorama IGN DDC DTCE NP](https://panoramax.ign.fr/api/pictures/321b098f-0d0e-454f-8a25-d12240a5cf1f/hd.jpg), Licence Ouverte 2.0. La commande `& $geo Outils\hotel\quai.py` reproduit le calcul sur l’emprise exacte des deux toits et le rapport `Cache/hotel/public12-controle.geojson`.

## Provenance et crédits

Les sources géographiques suivantes sont diffusées sous [Licence Ouverte Etalab 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/).

- Métropole de Lyon, [maquettes 3D des communes, 2018](https://www.data.gouv.fr/datasets/maquettes-3d-texturees-2018-des-communes-de-la-metropole-de-lyon). Géométrie du deuxième arrondissement en CC46 reprojetée en Lambert-93.
- Métropole de Lyon, [PCRS Façade](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-facade), extraction du 19 décembre 2026. Les relevés décrivent le nu du mur.
- Métropole de Lyon et CRAIG, [nuage LiDAR 2023](https://www.data.gouv.fr/datasets/nuage-de-points-lidar-2023-de-la-metropole-de-lyon), campagnes 2023 et 2024, et [orthophotographie 2023 à 5 cm](https://www.data.gouv.fr/datasets/orthophotographie-2023-de-la-metropole-de-lyon). Les fichiers d’origine possèdent des notices voisines avec URL, taille et empreinte.
- Panoramax IGN, images portant explicitement `etalab-2.0` dans leur notice. Producteurs Grand Lyon, [pavillon est en avril 2023](https://panoramax.ign.fr/api/pictures/c9a1b722-5f44-4144-ac0b-b545b5a809de/hd.jpg), IGN DDC DTCE NP, [portique en novembre 2025](https://panoramax.ign.fr/api/pictures/a46b577d-657e-480d-8846-8d361330aecd/hd.jpg), et Ecartip, [aile sud en mars 2026](https://panoramax.ign.fr/api/pictures/ee810465-e6c7-42a7-9446-4d3bd3496584/hd.jpg). Les notices locales conservent l’auteur, la date et l’URL de chaque fichier de référence.

La [Direction de l’archéologie de la Ville de Lyon](https://www.archeologie.lyon.fr/node/149) décrit la disposition des corps de bâtiment et des trois dômes. La [notice sur l’architecture du Grand Hôtel-Dieu](https://www.laligneurbn.fr/la-ligne-historique/l-architecture-du-lieu/) permet de distinguer le dôme Pascalon de celui de Soufflot.

