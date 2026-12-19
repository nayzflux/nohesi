# Végétation basse pour Lyon

Le dossier [Outils/botanique](../Outils/botanique/) produit quatre modèles originaux à trois niveaux de détail. Les brins, épis, pétales, disques de fleurs et feuilles des rameaux sont des surfaces en 3D. Chaque prototype tient dans un unique maillage par niveau avec une seule matière, sans texture obligatoire.

Les formes évoquent une pelouse de ray-grass, une touffe de dactyle, des pâquerettes parmi le trèfle et un petit troène. L’espèce, la hauteur de tonte et la présence de fleurs au point où le graphe PCG les place relèvent d’un choix visuel. Le classement du sol et les emprises mesurées servent à limiter les lieux plausibles.

## Gabarits

Les dimensions correspondent au modèle détaillé à l’échelle 1. La hauteur visible se mesure depuis l’origine locale au sol. Les bases dépassent sous le terrain pour permettre l’ancrage.

| Fichier | Largeur × profondeur | Hauteur visible | Ancrage | Triangles proches | Intermédiaires | Lointains |
|---|---:|---:|---:|---:|---:|---:|
| [herbe1](../Cache/botanique/herbe1.png) | 39,7 × 35,4 cm | 8,6 cm | 1,1 cm | 1 531 | 485 | 213 |
| [herbe2](../Cache/botanique/herbe2.png) | 57,4 × 50,1 cm | 45,4 cm | 1,8 cm | 2 255 | 480 | 120 |
| [fleurs](../Cache/botanique/fleurs.png) | 29,2 × 31,1 cm | 15,7 cm | 1,5 cm | 2 451 | 650 | 319 |
| [arbuste](../Cache/botanique/arbuste.png) | 88,1 × 78,0 cm | 81,8 cm | 4,9 cm | 11 888 | 2 998 | 740 |

Les douze paquets occupent 1 156 957 octets avec l’environnement de référence. Le [manifeste](../Cache/botanique/botanique.json) donne l’enveloppe tridimensionnelle, le chemin, la taille et la somme de contrôle SHA-256 de chaque maillage. La [planche des trois niveaux](../Cache/botanique/comparaison.png) se lit de gauche à droite. Chaque ligne conserve la même échelle, modifiée d’une ligne à l’autre pour faciliter l’inspection.

## Placement et rendu proposés

| Modèle | Densité d’essai, instances par m² | Transitions indicatives | Retrait | Vent de départ en cm |
|---|---:|---:|---:|---:|
| herbe1 | 5 à 8 en complément du sol, 11 à 13 pour couvrir toute la pelouse proche | 4 puis 11 m | 28 m | 0,48 |
| herbe2 | 1,3 à 2,6 par zone non tondue | 6 puis 16 m | 53 m | 2,35 |
| fleurs | 0,1 à 0,45 localement | 6 puis 15 m | 42 m | 0,85 |
| arbuste | 0,05 à 0,2 dans les massifs | 12 puis 36 m | 130 m | 1,70 |

Ces réglages sont des hypothèses artistiques à évaluer en mouvement. Hors de la zone proche, garder la couleur et le relief du sol sous les instances. Une distribution fixe en coordonnées de la ville évite qu’un massif change d’apparence en entrant dans une cellule. Prévoir des rotations autour de la verticale, une dispersion des échelles de 0,78 à 1,15 et un alignement des brins sur la pente. Garder les arbustes plus verticaux.

L’empreinte horizontale du modèle et la pente comptent dans le rejet aux bordures. La distance d’exclusion exacte dépend de la taille et de la rotation tirées. Écarter les tiges des chaussées, des murs et des surfaces d’eau. Les pelouses publiques peuvent recevoir les fleurs par petites concentrations. Les rangées d’arbres inventoriées sont traitées dans [arbres](arbres.md).

## Maillage et matière

Les dossiers `Cache/botanique/modeles`, `lod1` et `lod2` reprennent chacun `<identifiant>/vegetation.npz`. L’origine est le centre de la plante au sol. Axes locaux Est, Nord, haut et coordonnées en mètres. Les tableaux ne nécessitent aucune désérialisation d’objets Python.

| Champ | Type | Usage |
|---|---|---|
| `vertices` | float64 N × 3 | Coordonnées locales, conversion d’axe Y et passage en centimètres à la frontière Unreal |
| `faces` | int32 M × 3 | Indices depuis zéro, ordre antihoraire depuis l’extérieur dans le repère source |
| `color` | uint8 N × 3 | sRGB par sommet, assombrissement au pied et aux branches intérieures, variation par pousse et éclaircissement des extrémités |
| `normals` | float32 N × 3 | Normales adoucies, à conserver à l’import |
| `uv` | float32 N × 2 | U local au limbe, V égal à la hauteur sur la hauteur maximale, borné entre 0 et 1 |
| `material`, `role` | chaînes scalaires | `foliage`, `decor` |

La matière `M_Botanique` peut rendre les deux côtés d’une seule peau. Le paquet n’inclut aucune paire de triangles coplanaires recto-verso. L’assembleur convertit une seule fois les couleurs sRGB vers le flux linéaire de couleurs de sommets. Pour le vent, conserver V sans inversion et faire croître l’amplitude progressivement, par exemple avec V². Les racines et tous les sommets sous le sol restent fixes. La coordonnée de hauteur atteint 1 sur le plus haut sommet de chaque niveau.

## Reconstruction et tests

Dans PowerShell depuis la racine du projet, choisir le Python géospatial local. Le générateur utilise NumPy. Le contrôle de silhouette utilise aussi OpenCV et le contrôle de paquet peut charger l’assembleur du projet avec ses dépendances géographiques. Les versions utilisées pour les essais sont Python 3.13.17, NumPy 2.5.5, OpenCV 5.1.0 et Blender 5.3.1.

```powershell
$geo = "$HOME\Dev\NoHesi\Outils\geo\Scripts\python.exe"
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
& $geo Outils\botanique\modeles.py
& $geo Outils\botanique\modeles.py --verification
& $geo Outils\botanique\controle.py --codec
```

Le contrôle reproduit les douze archives dans un dossier temporaire sous ce cache et compare les empreintes. L’option `--codec` construit aussi des fichiers RIV2 isolés et relit les faces, positions, couleurs, normales, tangentes et UV. Le [rapport de contrôle](../Cache/botanique/controle.json) enregistre les mesures. L’ensemble des douze paquets RIV2 de contrôle occupe 1 188 760 octets avant suppression du dossier temporaire. Les douze tests vérifient également l’absence de sommets isolés, de faces dégénérées, d’arêtes parcourues deux fois dans le même sens et de normales orientées à l’envers après quantification pour le moteur.

La comparaison de silhouette couvre huit azimuts croisés avec quatre élévations de 4°, 15°, 36° et 70°. Elle projette l’union des triangles dans un plan commun aux trois versions. Le côté maximal de l’enveloppe y représente 1 200 pixels. Chaque pourcentage indique la médiane des 32 rapports de surface projetée au niveau détaillé.

| Modèle | Intermédiaire | Lointain |
|---|---:|---:|
| herbe1 | 96,9 % | 97,6 % |
| herbe2 | 96,2 % | 97,6 % |
| fleurs | 98,7 % | 102,0 % |
| arbuste | 96,8 % | 101,3 % |

La mesure compare la masse visuelle. Elle ne prédit ni le scintillement à la vitesse de conduite ni le coût GPU. Les changements de forme à quelques pixels et l’amplitude réelle du mouvement se vérifient dans le moteur.

Le même outil vérifie le déplacement des sommets par le vent sur 24 combinaisons de temps, rotation, échelle et emplacement. Le calcul local reprend la formule de la matière au moment de ce contrôle. Sous les amplitudes indiquées, les sommets sous terre restent fixes et aucune face ne se retourne. Dans cet essai, la plus petite aire atteinte par un triangle correspond à 92,9 % de son aire au repos. Il s’agit d’une simulation de la formule, distincte d’une mesure graphique du jeu.

## Bibliothèque de travail

La [bibliothèque Blender](../Cache/botanique/Botanique.blend) contient une collection par niveau de détail. Les quatre objets proches sont déclarés comme ressources locales. Les autres collections sont masquées à l’ouverture pour éviter un recouvrement. Le fichier conserve une couche de couleur de sommets, les normales importées et un canal UV nommé `Vent`. Les maillages de jeu sont régénérés depuis les scripts. Les retouches manuelles dans le fichier de travail doivent être reportées dans ces scripts pour survivre à une reconstruction.

## Vues de contrôle

Le [massif de démonstration](../Cache/botanique/massif.png) et les vues individuelles sont produits sous Blender à partir des archives, avec un éclairage de studio. La répartition est choisie pour l’inspection. Cette scène ne correspond pas à un relevé de terrain. Le support sous le massif reprend, si disponible, la texture [Grass004 d’ambientCG](https://ambientcg.com/view?id=Grass004) déjà répertoriée dans [matières](matieres.md), sous [CC0](https://docs.ambientcg.com/license/). L’option `--sans-sous-couche` remplace ce support par un bruit procédural. Tous les modèles restent autonomes.

```powershell
$blender = 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe'
& $blender -b --factory-startup --disable-autoexec -t 1 --python-exit-code 1 -P Outils\botanique\apercu.py -- --vues comparaison massif fleurs arbuste herbe1 herbe2 --largeur 1130 --samples 7
& $blender -b --factory-startup --disable-autoexec -t 1 --python-exit-code 1 -P Outils\botanique\apercu.py -- --bibliotheque --sans-sous-couche --largeur 1400 --samples 8
```

