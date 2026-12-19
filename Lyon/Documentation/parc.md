# Véhicules de circulation

![Les cinq véhicules à la même échelle dans Blender](../Cache/parc/apercus/parc.png)

Un [manifeste](../Cache/parc/parc.json) accompagne les [maillages](../Cache/parc/modeles) et le [rapport de contrôle](../Cache/parc/controle.json). Les dimensions sont celles des maquettes en mètres. Elles incluent les éléments saillants, dont les rétroviseurs, les plaques et les antennes. La largeur de caisse est la cote nominale du dessin.

| Modèle | Longueur | Caisse | Avec rétroviseurs | Hauteur | Empattement | Triangles |
|---|---:|---:|---:|---:|---:|---:|
| [Citadine](../Cache/parc/apercus/citadine_avant.png) | 4,136 | 1,770 | 2,029 | 1,485 | 2,590 | 11 788 |
| [Break](../Cache/parc/apercus/break_avant.png) | 4,846 | 1,864 | 2,121 | 1,433 | 2,818 | 12 410 |
| [SUV compact](../Cache/parc/apercus/suv_avant.png) | 4,462 | 1,863 | 2,120 | 1,615 | 2,714 | 11 960 |
| [Utilitaire](../Cache/parc/apercus/utilitaire_avant.png) | 5,276 | 1,966 | 2,325 | 1,992 | 3,284 | 11 596 |
| [Autobus urbain](../Cache/parc/apercus/bus_avant.png) | 12,075 | 2,540 | 3,172 | 3,258 | 5,908 | 12 256 |

Ces cinq créations originales évoquent des silhouettes courantes en France. Les plaques fictives portent trois zéros et le repère 69. La girouette du bus indique LYON. Elle ne représente aucune ligne en service. Les vitres laissent voir une cabine simplifiée et, pour le bus, les rangées de sièges, les barres de maintien et les trois accès côté droit.

Les 54 fichiers NPZ totalisent 940 882 octets. Les maillages sont conçus pour les véhicules voisins vus depuis la route. Le conducteur est une silhouette simplifiée. Les intérieurs et les commandes ne sont pas prévus pour une caméra embarquée à bord de ces véhicules. Les aperçus proviennent de Blender Cycles avec une scène de studio et des teintes d’exemple. La circulation, les collisions et le rendu Unreal sont gérés séparément.

## Lire les maillages

Pour un objet du manifeste, ouvrir chaque fichier `Cache/parc/modeles/<id>/*.npz` avec `numpy.load(..., allow_pickle=False)`. Le repère d’origine est direct. L’axe X pointe vers l’avant, Y vers la gauche et Z vers le haut. L’origine est le centre de la boîte extérieure projeté au sol. Les triangles sont ordonnés dans le sens antihoraire vus depuis l’extérieur. Une conversion vers un repère de chiralité différente demande de traiter le sens des faces en même temps que les normales.

| Clé | Contenu |
|---|---|
| `vertices` | N × 3, `float64`, en mètres |
| `faces` | M × 3, `int32`, indices locaux à partir de zéro |
| `normals` | N × 3, `float32`, normales unitaires |
| `color` | N × 3, `uint8`, RVB en sRGB |
| `material` | Chaîne scalaire identique au nom du fichier sans extension |
| `role` | Chaîne scalaire `decor` |
| `roue` | N, `uint8`, groupe de rotation de chaque sommet |

Les quatre voitures portent une matière `carpaint` blanche. Appliquer la teinte de l’instance à cette seule matière. La livrée rouge et crème du bus est fixe. Le conducteur se masque en omettant `driver.npz` pour le stationnement. Le studio utilise une opacité de 0,58 pour `glass`. Les autres matières sont `metal`, `blackmetal`, `rubber`, `fabric`, `plastic`, `light`, `redlight` et `screen`. Les couleurs sont intégrées aux sommets et les modèles sont autonomes.

## Faire tourner les roues

Le groupe 0 reste solidaire de la caisse. Les groupes 1 à 4 désignent, dans l’ordre, la roue arrière gauche, arrière droite, avant gauche et avant droite. Le centre d’une roue d’indice `i` se lit dans `pivots_roues_m[i-1]`. Aucun triangle ne relie deux groupes. `essieux_x_m` donne les abscisses des essieux arrière et avant.

La rotation en repère source suit l’axe Y autour du pivot. Pour une distance positive parcourue vers l’avant, l’angle en radians vaut `distance_m / rayon_roue`. Il faut aussi appliquer la rotation aux normales. Les rainures dépassent le rayon nominal de 0,12 mm. Les groupes sont fournis pour l’animation par le moteur.

## Régénérer et vérifier

Depuis la racine du projet, Python et NumPy suffisent pour produire les modèles. La génération a été contrôlée avec Python 3.13 et NumPy 2.5.5.

```powershell
$python = "$HOME\Dev\NoHesi\Outils\geo\Scripts\python.exe"
$env:OPENBLAS_NUM_THREADS = '1'
& $python Outils\parc\generer.py
& $python Outils\parc\controle.py
```

Le contrôle relit chaque archive et vérifie les types, les indices, les aires non nulles, les normales en regard des triangles, la couleur de base, les dimensions, le centrage, les pivots, le contact des quatre roues et le plafond de 15 000 triangles par véhicule. Une seconde génération isolée a reproduit à l’octet près les 54 archives et les deux fichiers JSON sur la même installation.

Les [aperçus](../Cache/parc/apercus) sont facultatifs. Les commandes suivantes utilisent Blender 5.3 en arrière-plan avec un seul fil de calcul. Elles créent une scène temporaire distincte de toute session ouverte.

```powershell
$blender = 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe'
$env:BLENDER_USER_RESOURCES = "$PWD\Cache\parc\blender"
& $blender --background --factory-startup --disable-autoexec --threads 1 --python-exit-code 1 --python Outils\parc\apercu.py -- --ensemble --taille 1136 --samples 5
& $blender --background --factory-startup --disable-autoexec --threads 1 --python-exit-code 1 --python Outils\parc\apercu.py -- --angles avant,arriere,route --taille 884 --samples 5
```

La caméra de suivi reste à 1,40 m du sol. Sur le premier aperçu de suivi du bus, le cadre coupe légèrement le haut du climatiseur. Le script recalcule désormais la focale de cette vue pour conserver une marge autour de l’ensemble du véhicule.

