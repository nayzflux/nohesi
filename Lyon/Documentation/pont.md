# Pont de la Guillotière · Lyon

[Maquette Blender 5.3](../Cache/pont/Guillotiere.blend) · [Vue de conduite](../Cache/pont/vue3d-conduite.png) · [Vue du quai bas](../Cache/pont/vue3d-aval.png) · [Contrôles numériques](../Cache/pont/controle.json)

![Ouvrage isolé, avec les deux travées de rive et la travée centrale](../Cache/pont/vue3d-ouvrage.png)

Ce rendu de contrôle montre le pont seul sur un plan d’eau à 162,30 m NGF. Le jeu assemble séparément le Rhône, les berges, les escaliers, le mobilier des carrefours et le bâti. [La vue depuis la bande cyclable](../Cache/pont/vue3d-cycliste.png) permet de contrôler le profil du trottoir, les garde-corps et la ligne de fuite des candélabres.

## Ce qui a été reproduit

Le tablier relie la Presqu’île à la Guillotière sur **205,47 m**. L’enveloppe topographique extérieure mesure **30,53 m** de large. La chaussée occupe environ 21 m, avec un rétrécissement en tête ouest. Le profil monte d’environ 171,22 à 172,22 m au milieu puis redescend à 171,20 m. Les deux trottoirs suivent des profils indépendants.

Le modèle comprend trois poutres-caissons, leurs semelles courbes, les traverses et certains réseaux visibles du quai bas, deux piles doubles à becs, les appareils d’appui et les deux culées. Les garde-corps, vingt candélabres à console courbe, joints de chaussée, ouvertures de bordure, regards et panneaux fluviaux sont modélisés en volume. Les marquages suivent la pente et le dévers. Ils comprennent les changements de file, les zébras, quatre inscriptions BUS avec flèches, 21 symboles cyclistes, les flèches de tourne-à-droite et les deux « 50 » visibles sur les photographies.

![Comparaison entre l’orthophoto 2023 et la reprojection en rouge des marquages](../Cache/pont/controle-mini.jpg)

Sur la [comparaison à pleine résolution](../Cache/pont/controle-peinture.jpg), la ligne du haut montre l’orthophoto de la Métropole de Lyon, millésime 2023. La ligne du bas superpose le marquage reconstitué en rouge. L’ouest est à gauche. La photographie est une référence de contrôle. Seules les coordonnées vectorielles et une grille de variation de luminance agrégée sont utilisées pour l’enrobé du jeu. La grille élimine les principaux véhicules, les ombres fortes et les pixels de peinture avant le calcul des moyennes.

## Mesures et contrôles

| Test | Résultat dans ce lot |
|---|---|
| Géométrie exportée | 9 archives NPZ, 308 824 sommets et 246 239 triangles |
| Chaussée et LiDAR | Écart absolu médian de 1,72 cm, 95e centile de 5,61 cm sur 47 162 points réservés |
| Trottoirs et LiDAR | Médianes de 1,33 cm en aval et 1,35 cm en amont sur 9 257 et 10 341 points réservés |
| Hauteur du dessous des poutres | Écart médian de 3,09 cm sur 1 889 retours sélectionnés proches de la courbe |
| Jonction de chaussée avec la voirie | Écart vertical maximal de 4,1 mm à l’ouest et de 5,6 mm à l’est sur 1 000 interpolations par extrémité |
| Jonction des trottoirs | Écart vertical maximal de 9,94 mm sur les quatre lignes de raccord |
| Trajectoires de conduite | Les 414 points de conduite rencontrent la chaussée. Écart vertical maximal de 0,33 mm et rayon horizontal minimal de 424 m |
| Peinture | 97,68 % des pixels intérieurs de la reprojection couvrent un pixel clair de l’orthophoto |

Les écarts LiDAR de surface utilisent un point sur sept, écarté avant l’ajustement, dans les emprises et le domaine de hauteur utiles. Ils quantifient la cohérence avec ce vol. Le calcul des poutres réutilise des points de l’ajustement dans un voisinage de 15 cm de la courbe. La mesure de peinture applique un seuil de gris de 145 sur 255 après une érosion d’un pixel du masque. Elle contrôle le recouvrement des traits dessinés, sans mesurer les traits manquants. Les écarts aux joints et sur les trajectoires mesurent l’assemblage numérique. Leur précision millimétrique ne s’étend pas au positionnement absolu du levé.

La géométrie des becs, la position des mâts et la hauteur des bras s’appuient sur les retours LiDAR. Les sections internes, ancrages, rivets, projecteurs, pierres de parement, grilles et autres éléments insuffisamment observés sont des interprétations visuelles. Les faces de culées au contact des berges sont simplifiées. Les vues de 2026 servent à vérifier l’aspect général. Des travaux ou des modifications de marquage peuvent avoir eu lieu entre les relevés. Ce lot ne représente aucun trafic en temps réel.

## Intégration dans le jeu

Le dossier [Cache/pont/meshes](../Cache/pont/meshes) contient les sommets en Lambert-93, coordonnées E, N en mètres et altitude NGF-IGN69 en mètres. Les tableaux `vertices` sont en double précision, les `faces` en entiers signés de 32 bits et les couleurs `color` en sRGB sur 8 bits par canal. Les faces sont orientées dans le sens antihoraire depuis l’extérieur. Le matériau et le rôle sont également enregistrés dans chaque fichier.

- Les rôles `road`, `ground` et `barrier` distinguent la chaussée roulable, les surfaces de trottoir et les obstacles. Les lisses longitudinales et les montants principaux assurent la collision des garde-corps.
- Les rôles `decor` et `decal` sont visuels. Les traits sont décalés de 15 mm. Désactiver leur projection d’ombre évite un contour sombre en lumière rasante.
- [masque.geojson](../Cache/pont/masque.geojson) décrit l’enveloppe 2D du tablier en EPSG 2154. Préserver la promenade et l’eau situées dessous quand le maillage d’origine est filtré par altitude.
- [raccords.json](../Cache/pont/raccords.json) donne les deux sections du sud vers le nord, avec le ressaut de chaque bordure. [route.json](../Cache/pont/route.json) va d’ouest en est. [route_inverse.json](../Cache/pont/route_inverse.json) suit la file vers Bellecour. La tangente et la courbure restent continues pendant le déport latéral de 2,63 m.
- [luminaires.json](../Cache/pont/luminaires.json) donne la cote de chaque source sous sa vasque. Les sources dynamiques de nuit restent à activer dans le moteur.
- La scène Blender utilise des coordonnées locales métriques pour préserver la précision. L’origine est le milieu du bord ouest, à E = 842 796,72434 m, N = 6 519 167,43631 m et H = 162,30 m. L’axe X pointe vers le bord est, Y vers l’amont, Z vers le haut. Les propriétés de scène enregistrent l’origine et les axes.

## Changer d’ordinateur

Les trois profils de [Outils/pont](../Outils/pont) suffisent à reconstruire les maillages hors ligne avec les scripts du même dossier. Les données de levé brutes sont facultatives pour ce premier calcul. Le projet fournit [les dépendances Python](../Outils/geo-requirements.txt). Depuis sa racine, avec le chemin du nouvel environnement Python, lancer les commandes suivantes.

~~~powershell
$python = "$HOME\Dev\NoHesi\Outils\geo\Scripts\python.exe"
& $python Outils\pont\build.py
& $python Outils\pont\audit.py
~~~

Le test de portabilité recopie uniquement les scripts et profils dans un dossier de travail vide. Il y reconstruit les neuf archives et six fichiers auxiliaires, puis compare les tableaux à l’identique. Ce test a réussi le 19 décembre 2026. Pour le répéter après la génération locale, lancer la commande suivante.

~~~powershell
& $python Outils\pont\test_portabilite.py
~~~

L’audit ajoute automatiquement les tests de l’orthophoto, du LiDAR et des raccords de voirie lorsque les sources locales correspondantes sont présentes. Le fichier Blender livré référence douze textures par chemins relatifs. Conserver les dossiers `Cache/matieres/asphalt`, `concrete`, `stone` et `metal` aux côtés de `Cache/pont` pour retrouver le même rendu. [La bibliothèque de matières](matieres.md) explique leur régénération. La commande suivante reconstruit la maquette et les quatre vues 1 920 × 1 080 à partir des NPZ.

~~~powershell
$blender = 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe'
& $blender --background --factory-startup --disable-autoexec --threads 3 --python-exit-code 1 --python Outils\pont\blender.py
~~~

### Refaire les mesures facultatives

[portable.py](../Outils/pont/portable.py) vérifie les empreintes des fichiers locaux sans accès réseau par défaut. L’option `--releves` récupère uniquement les quatre dalles manquantes, soit au plus **604,35 Mo** pour ce pont. Les dalles partagées de `Donnees/releves` sont prioritaires. Une restauration séparée se fait dans `Donnees/pont/releves`. L’option `--panoramax` récupère les dix vues documentaires manquantes, indépendamment des dalles.

~~~powershell
& $python Outils\pont\portable.py --releves
& $python Outils\pont\measure.py
& $python Outils\pont\level.py --fit
& $python Outils\pont\paint_survey.py
& $python Outils\pont\wear.py
& $python Outils\pont\build.py
& $python Outils\pont\audit.py
~~~

Le recalcul des mesures remplace les trois profils `section_mesuree.json`, `peinture_mesuree.json` et `usure_mesuree.json`. Les identifiants des bordures relevées, les coordonnées du contour et les positions de mâts sont conservés dans le code. En cas de renouvellement des levés, comparer également ces points avant de publier une nouvelle version.

## Sources

- Métropole de Lyon, [Ponts](https://www.data.gouv.fr/datasets/ponts-de-la-metropole-de-lyon), objet `fpcpont.26`, et [limites de voirie du PCRS](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-limite-de-voirie), relevé des fils d’eau.
- Métropole de Lyon, [nuage LiDAR de 2023](https://www.data.gouv.fr/datasets/nuage-de-points-lidar-2023-de-la-metropole-de-lyon) et [orthophotographie de 2023](https://www.data.gouv.fr/datasets/dalles-dorthophotographie-2023-de-la-metropole-de-lyon), dalles CC46 `18425_51745` et `18430_51745`. La résolution au sol est de 5 cm par pixel. Conversion de la planimétrie d’EPSG 3946 vers EPSG 2154. Les quatre jeux de données métropolitains sont référencés sous [Licence Ouverte 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/) dans l’API du catalogue, consultée le 19 décembre 2026.
- Métropole de Lyon, séquences Grand Lyon du 13 avril 2023, [tablier](https://panoramax.ign.fr/api/pictures/e826f854-7934-4f4a-b1c1-bc776e7ed2cd/hd.jpg), [rive gauche](https://panoramax.ign.fr/api/pictures/b276190c-93ca-48dd-9763-be6a7f61b7d8/hd.jpg) et [sous-face](https://panoramax.ign.fr/api/pictures/b49d017f-2de5-485f-a7cc-5e4e80052ba7/hd.jpg). IGN, [passage du 3 juin 2026](https://panoramax.ign.fr/api/pictures/7a88fc8e-6968-4be1-8f73-99359b5f9e83/hd.jpg). Les vues Panoramax consultées portent la mention `etalab-2.0`.
- Région Auvergne-Rhône-Alpes, Inventaire général du patrimoine culturel, [dossier IA69006596, pages 1 et 2](https://patrimoine.auvergnerhonealpes.fr/dossier/pdf/de9271fe-0302-4a8f-819d-986d9a97fb70/pont-routier-de-la-guillotiere.pdf). La notice donne trois portées de 58,70 m, 88,05 m et 58,70 m ainsi que les caractéristiques générales de l’ouvrage ouvert en 1958. Aucun visuel d’archive n’est intégré au jeu.

[Le manifeste portable](../Outils/pont/sources.json) regroupe les liens exacts, les détenteurs des données, les dates de consultation, les identifiants et les empreintes SHA-256.
