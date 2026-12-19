# Lyon · Bibliothèque de matières

![Quatorze surfaces sous un éclairage rasant](../Cache/matieres/Planche-matieres.png)

Cette planche initiale présente quatorze matières. L’ardoise du Grand Hôtel-Dieu, ajoutée ensuite, dispose de son propre [aperçu 2K](../Cache/matieres/ardoise/color.jpg). Chaque échantillon de droite place un raccord horizontal et un raccord vertical au centre. L’enrobé de gauche couvre 1,10 m. Le rendu utilise Blender Cycles, les teintes sources et des cartes de relief en espace tangent. Il sert à comparer les matériaux avant leur affectation aux rues dans Unreal.

## Répertoire

Le cache contient **15 surfaces de 2 048 × 2 048 pixels** et trois variantes de **4 096 × 4 096 pixels**. Les dossiers suivent le modèle `Cache/matieres/<nom>/`. Les dimensions ci-dessous décrivent la largeur d’une répétition. Les hauteurs lui sont égales.

| Dossier | Usage envisagé | Source | Largeur | Moyenne sRGB sur 255 | Rugosité moyenne |
|---|---|---|---:|---|---:|
| asphalt | Enrobé granuleux | [Asphalt033](https://ambientcg.com/view?id=Asphalt033) | 2,50 m | 86, 82, 72 | 0,745 |
| smoothroad | Enrobé lisse | [Asphalt020L](https://ambientcg.com/view?id=Asphalt020L) | 4,60 m | 110, 110, 106 | 0,631 |
| paving | Pavés en arcs | [PavingStones151](https://ambientcg.com/view?id=PavingStones151) | 5,40 m | 118, 110, 99 | 0,508 |
| concrete | Béton brut | [Concrete040](https://ambientcg.com/view?id=Concrete040) | 1,40 m | 131, 122, 99 | 0,528 |
| metal | Fer mat | [Metal052C](https://ambientcg.com/view?id=Metal052C) | ≈ 1,00 m | 190, 192, 191 | 0,366 |
| zinc | Acier galvanisé | [Zinc10, création originale](../Outils/matieres/zinc.mjs) | 0,64 m | 196, 200, 204 | 0,341 |
| stone | Pierre blonde appareillée | [Tiles143](https://ambientcg.com/view?id=Tiles143) | 2,00 m | 217, 180, 141 | 0,335 |
| brick | Brique rouge | [Bricks092](https://ambientcg.com/view?id=Bricks092) | 1,10 m | 178, 116, 74 | 0,445 |
| roof | Tuiles patinées | [RoofingTiles014B](https://ambientcg.com/view?id=RoofingTiles014B) | 2,90 m | 135, 91, 69 | 0,697 |
| ardoise | Couverture des dômes | [RoofingTiles003](https://ambientcg.com/view?id=RoofingTiles003) | ≈ 1,44 m | 52, 54, 52 | 0,683 |
| wood | Bois veiné | [Wood092](https://ambientcg.com/view?id=Wood092) | 0,80 m | 176, 115, 63 | 0,482 |
| bark | Écorce rugueuse | [Bark016](https://ambientcg.com/view?id=Bark016) | 0,80 m | 111, 99, 61 | 0,595 |
| planebark | Écorce claire | [Bark009](https://ambientcg.com/view?id=Bark009) | ≈ 0,85 m | 205, 203, 172 | 0,509 |
| earth | Terre de berge | [Ground106](https://ambientcg.com/view?id=Ground106) | 2,50 m | 118, 98, 72 | 0,643 |
| grass | Fond de pelouse | [Grass004](https://ambientcg.com/view?id=Grass004) | 1,40 m | 96, 109, 48 | 0,263 |

`asphalt4k`, `smoothroad4k` et `ardoise4k` conservent les mêmes dimensions physiques. Les mesures de chaque résolution sont calculées séparément. Le lot complet occupe environ 2,12 Go sur disque (1,97 Gio), dont 1,78 Go d’archives et de références, et 0,34 Go de cache. On peut reconstituer les ressources sur un autre PC à partir des scripts et du manifeste.

### Provenance et précision

Les quatorze références externes proviennent d’[ambientCG](https://docs.ambientcg.com/license/) sous [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). Le [manifeste](../Outils/matieres/sources.json) consigne les identifiants, les liens, le mode de fabrication, les dimensions fournies par l’[API du catalogue](https://docs.ambientcg.com/api/v3/assets/), la date locale d’acquisition en UTC et les empreintes des archives. Trois largeurs marquées ≈ sont des estimations pour les matériaux sans dimensions publiées.

Le zinc est une création procédurale du projet. Elle modélise des cristaux orientés, des joints peu profonds et une légère oxydation sur un domaine périodique de 64 cm. Le pas nominal de 10 mm s’inspire des exemples photographiques du [GalvInfo Center, figure 3](https://www.galvinfo.com/wp-content/uploads/sites/8/2017/05/GalvInfoNote_2_6.pdf#page=5). Les valeurs optiques et l’amplitude du relief restent des choix artistiques. Le matériau est identifié par la mention `project-original` pour le distinguer des sources CC0.

Ces échantillons sont des références génériques. Pour attribuer une teinte ou un appareil de maçonnerie à une façade précise, il faut s’appuyer sur des observations locales autorisées. Vérifier également l’essence des arbres, le type de couverture, les sols des places et l’âge du revêtement par tronçon. Les cartes de normales seules ne suffisent pas à rendre la silhouette d’une tuile de rive, les joints profonds, les bordures ou des brins d’herbe vus de près.

### Grand Hôtel-Dieu

La [fiche du projet de réhabilitation](https://www.aialifedesigners.fr/documents/COM/FICHES/LYON_GHD.pdf) et la [description du bâtiment](https://www.ruesdelyon.net/monuments/hotel-dieu/) distinguent les toits de tuiles des surfaces sombres couvertes d’ardoise. Le [couvreur Beaufils](https://www.beaufils.fr/realisation/grand-hotel-dieu-a-lyon-69/) décrit un habillage en cuivre du lanternon du dôme des Quatre-Rangs. Préserver cette différence dans le choix des matériaux.

Le motif de `ardoise` suit 16 rangs décalés de 8 petites ardoises rectangulaires. La largeur visible de 18 cm et le pureau de 9 cm résultent d’une hypothèse de mise à l’échelle. Une mesure sur place ou un relevé de couverture permettrait de préciser ces dimensions. Sur les pans courbes, conserver U le long des rangs et V le long de la pente. La [fiche du ministère de la Culture sur les couvertures en ardoise](https://www.culture.gouv.fr/content/download/50134/file/GuideMoaMoe_Couverture_Ardoises_20110801.pdf?inLanguage=fre-FR#page=61) détaille les particularités de la pose sur un dôme.

Le fichier `.npz` fournit la teinte cible bleu nuit. La texture conserve ses nuances sources et la compensation intervient dans le matériau. Utiliser les moyennes linéaires de `meta.json`, soit `[0.037810, 0.040762, 0.037719]` en 2K et `[0.037859, 0.040838, 0.037791]` en 4K. Une division par la moyenne sRGB brute fausserait le résultat. L’intensité du relief suggérée est 0,65.

## Intégration dans Unreal

- **Couleur**. Charger `color.jpg` en sRGB. L’image est encodée en JPEG 4:4:4. Les PNG d’origine sont dans les archives. Dans `meta.json`, `srgb` contient les trois moyennes arrondies en octets. `linear` donne les moyennes calculées **après** conversion de chaque texel en espace linéaire.
- **Teinte des sommets**. Si la couleur de sommet représente la teinte cible de la surface, multiplier en espace linéaire la cible par la texture, puis diviser composante par composante par `max(linear, 0.0001)`. Garder cette référence constante à tous les niveaux de détail. Vérifier les valeurs extrêmes sur les matériaux très clairs et éviter une double correction gamma.
- **Relief**. Charger `normal.png` en carte de normales tangentielle DirectX, avec sRGB désactivé. Garder le canal vert tel quel dans Unreal. Le script de la planche l’inverse seulement dans le graphe Blender. Le paramètre `normal_strength` est une suggestion. Après modification de l’intensité du relief, normaliser le vecteur.
- **Rugosité**. Charger `roughness.png` comme donnée scalaire linéaire, avec sRGB désactivé. Le canal contient la rugosité source, sans modification. Examiner en lumière rasante les reflets secs de la pierre et de la pelouse avant d’ajouter une variation de mouillage. Pour le métal nu, tester un paramètre Metallic de 1. Les surfaces peintes nécessitent un traitement distinct.
- **Échelle**. Diviser les distances locales en centimètres par `100 × scale`. Conserver une origine stable d’une tuile de ville à l’autre. Projeter la voirie en suivant sa direction, les façades sur leur plan, les tuiles dans le sens de la pente et les écorces le long du tronc. La répétition du motif devient visible sur une grande surface uniforme. Privilégier des variations d’usure et de salissure dépendant du lieu, sans désaligner les joints.

## Reproduction et contrôle

Exécuter les commandes PowerShell depuis la racine du projet. L’environnement utilisé ici comprend Python 3.13, NumPy 2.5.5, OpenCV 5.1.0 et Requests 2.34.2. La conversion nécessite FFmpeg avec le filtre zscale, testé en version 9.1. Node.js 26 a servi à la synthèse du zinc et Blender 5.3 au rendu. Adapter les chemins des exécutables lors de la migration.

### Régénérer sur un autre PC

~~~powershell
$python = "$HOME\Dev\NoHesi\Outils\geo\Scripts\python.exe"
$blender = 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe'

# Cette commande télécharge uniquement les archives manquantes.
& $python -I -B Outils\matieres\sources.py --fetch --extras --hd

# Le calcul et le rendu suivants sont entièrement locaux.
& $python -I -B Outils\matieres\preparer.py --extras --hd
& $python -I -B Outils\matieres\zinc.py
& $blender --background --factory-startup --disable-autoexec --threads 2 --python-exit-code 1 --python Outils\matieres\planche.py
~~~

Les dix familles de base peuvent être régénérées sans les options `--extras` et `--hd`. La première ajoute les pavés, l’enrobé lisse, l’écorce claire et l’ardoise. La seconde ajoute les deux enrobés et l’ardoise en 4K. La planche comparative utilise les quatorze familles 2K initiales, zinc compris. L’option `--only asphalt concrete` de `preparer.py` limite la reconstruction à une sélection. La limite de 1,82 Go porte sur le téléchargement des archives, indépendamment du cache.

### Vérifier hors ligne

~~~powershell
& $python -I -B Outils\matieres\sources.py --extras --hd
& $python -I -B Outils\matieres\preparer.py --extras --hd --verify
& $python -I -B Outils\matieres\zinc.py --verify
& $python -I -B Outils\matieres\controler_ardoise.py
~~~

Les contrôles ont réussi sur les **18 jeux de cartes**, soit 54 images finales. Ils comparent les empreintes SHA-256 aux manifestes locaux, vérifient les dimensions, le type des canaux et les couleurs moyennes, puis confrontent les normales DirectX aux originaux 16 bits et au canal vert inversé des normales OpenGL. Les cartes de rugosité sont identiques aux PNG archivés.

Sur ce lot, l’erreur absolue moyenne du JPEG va de 1,11 à 2,55 niveaux sur 255 selon la matière. L’écart maximal des normales avec la source DirectX est inférieur à un niveau sur 255. Les originaux filtrés ont parfois des vecteurs de longueur inférieure à 1, en particulier le gazon et l’enrobé. Les valeurs sont conservées dans les cartes et contrôlées dans `quality.normal_unit_mae`.

Le rapport `quality.seam_to_interior_yx` compare la transition entre les bords opposés à des transitions ordinaires entre texels, selon les axes vertical et horizontal. Il s’agit d’un indicateur visuel à interpréter. Par exemple, la pierre blonde présente un rapport élevé car les limites de répétition suivent des joints de maçonnerie. La [planche](../Cache/matieres/Planche-matieres.png) permet de contrôler le raccord au centre de ces échantillons. Cette vérification laisse à faire le contrôle des UV sur chaque modèle dans le moteur.

Le contrôle de l’ardoise vérifie aussi la périodicité des rangs et la stabilité entre les deux résolutions. Les écarts absolus moyens sur l’échantillon sont de 1,52 niveau sur 255 en couleur, de 1,53 pour les normales et de 1,22 pour la rugosité. La compensation d’une cible synthétique sRGB `[44, 56, 75]` conserve la moyenne linéaire à moins de 0,000001 près. Cette teinte de test est indépendante de la valeur attribuée au bâtiment dans le jeu.
