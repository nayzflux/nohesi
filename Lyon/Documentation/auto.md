# Berline sportive de Lyon

Le véhicule est une création originale sans marque. La plaque « LYON • 069 » est fictive. Les dimensions, la carrosserie, les roues et le poste de conduite sont construits en mètres par les scripts du dépôt. La génération n’utilise aucun service externe, aucune police et aucune pièce de catalogue.

[Scène Blender modifiable](../Cache/auto/Berline.blend) · [Vue avant](../Cache/auto/previews/avant.png) · [Vue arrière](../Cache/auto/previews/arriere.png) · [Siège conducteur](../Cache/auto/previews/poste.png) · [Instrumentation en mouvement](../Cache/auto/previews/conduite.png) · [Braquage](../Cache/auto/previews/virage.png)

Les images proviennent de Blender Cycles sous éclairage de studio. La couleur et les reflets en jeu dépendent de la lumière de la ville et des matériaux Unreal.

## Reconstruction sur une autre machine

Le dossier `Outils/auto` contient tous les scripts. Les fichiers de `Cache/auto` sont régénérables. Le contrôle a été exécuté avec Python 3.13, NumPy 2.5.5, SciPy 1.18.1 et Blender 5.3.1. La génération des maillages et la première série de tests demandent uniquement Python, NumPy et SciPy.

Depuis la racine du dépôt sous PowerShell, la commande suivante recrée les archives et lance les contrôles de géométrie et de visibilité.

```powershell
.\Outils\auto\Construire.ps1
```

Pour recréer la scène Blender, calculer les vues choisies et vérifier les pièces mobiles après réouverture, utiliser la commande suivante.

```powershell
.\Outils\auto\Construire.ps1 -Rendus -Vues avant,arriere,poste,virage,conduite
```

Le paramètre `-VerifierBlender` vérifie la scène existante, ou les archives seules si la scène est absente. Avec `-Rendus`, Blender enregistre la première vue demandée et ses réglages de visibilité. Sauvegarder les retouches manuelles sous un autre nom avant de régénérer `Berline.blend`.

Les paramètres `-Python` et `-Blender` acceptent les chemins locaux des deux exécutables. À défaut, le script cherche l’environnement géographique du dépôt voisin `NoHesi`, puis la commande `python`. Il cherche Blender sous `Program Files` puis dans le chemin système. Les paramètres `-Threads`, `-Largeur` et `-Echantillons` règlent uniquement les rendus de contrôle. Les archives restent identiques quelle que soit la machine.

## Repère et assemblage

Le plan de roulement est `Z = 0`. L’origine est à mi-distance des essieux. Le repère direct du véhicule utilise X vers l’avant, Y vers la gauche du conducteur et Z vers le haut. Les coordonnées des sommets et des pivots sont absolues dans ce repère, roues droites et aiguilles à zéro.

| Dimension | Mesure |
|---|---|
| Longueur hors tout | 4,834 m |
| Largeur nominale de carrosserie | 1,916 m |
| Largeur avec rétroviseurs | 2,232 m |
| Hauteur du pavillon | 1,420 m |
| Hauteur avec antenne | 1,479 m |
| Empattement | 2,850 m |
| Voie avant et arrière | 1,620 m |
| Rayon de roulement | 0,352 m |
| Largeur nominale du pneu | 0,244 m |

[auto.json](../Cache/auto/auto.json) décrit les limites, pivots, axes et caméras. Les 54 fichiers `meshes/<groupe>_<matériau>.npz` contiennent 149 401 sommets et 230 534 triangles. Les tableaux `vertices` et `faces` utilisent respectivement `float64` et `int32` sur trois colonnes. La couleur `color` est en sRGB sur trois octets par sommet. Les scalaires texte `group`, `material` et `role` ne nécessitent pas de pickle. Les faces sont orientées dans le sens antihoraire depuis l’extérieur.

Pour convertir les points vers Unreal en centimètres, appliquer `(100 x, −100 y, 100 z)`. La réflexion de Y inverse l’orientation. Appliquer la conversion d’orientation une seule fois dans le chemin d’import. Pour animer un groupe, soustraire son pivot aux sommets avant de les rattacher au transform placé au pivot.

| Groupe | Pivot ou règle |
|---|---|
| `body` | Coque, détails de carrosserie, optiques et rétroviseurs |
| `cabin` | Garnitures, sièges, colonne, console, graduations et pédalier |
| `glazing` | Verre extérieur à masquer depuis le siège conducteur |
| `wheelFL` et `wheelFR` | X = 1,425, Y = ±0,810, Z = 0,352 |
| `wheelRL` et `wheelRR` | X = −1,425, Y = ±0,810, Z = 0,352 |
| `brakeFL`, `brakeFR`, `brakeRL`, `brakeRR` | Même pivot et même braquage que la roue concernée. L’étrier ne tourne pas avec la jante. |
| `steering` | (0,365, 0,375, 0,862) |
| `needleSpeed` | (0,625, 0,466, 0,850) |
| `needleRPM` | (0,625, 0,284, 0,850) |

Le suffixe L désigne le côté gauche, donc Y positif. En repère source, une avance de `d` mètres donne une rotation de `d / 0,352` radians autour de +Y. Appliquer ensuite le braquage autour de +Z. Un braquage à gauche est positif. La butée centrale est de ±32°. La direction d’Ackermann porte la roue intérieure à 37,228° et la roue extérieure à 27,952°. L’essai de suspension verticale couvre ±30 mm.

Le volant tourne autour de la direction normalisée (0,944, 0, −0,330). L’axe des aiguilles est (0,950, 0, −0,31225). Une rotation positive autour de cet axe fait croître l’indication. Chaque aiguille parcourt 260° avec une graduation linéaire de 0 à 260 km/h et de 0 à 8 000 tr/min. Dans Unreal, avec le même axe converti en (x, −y, z), le signe de l’angle du quaternion s’inverse.

## Vérification dans Blender

La collection `Berline` regroupe le véhicule sous l’objet `Commandes`. Ses propriétés personnalisées sont animables. Les expressions des pilotes sont élémentaires et n’utilisent aucune extension.

| Propriété | Effet |
|---|---|
| `Vitesse_kmh` | Aiguille de vitesse |
| `Regime_tr_min` | Aiguille du compte-tours |
| `Volant_deg` | Volant et braquage avant, positif vers la droite. Le rapport de direction vaut 13,4 et les deux roues avant suivent la géométrie d’Ackermann. |
| `Avance_m` | Déroulement des quatre pneumatiques |
| `Suspension_mm` | Déplacement vertical des roues et des étriers |

La caméra `Siège conducteur` est placée en (−0,080, 0,375, 1,145) m avec un champ horizontal de 95° et une inclinaison de −4,8°. Masquer `glazing` pour cette vue. La scène de studio utilise un plan de coupe proche de 15 mm. Les positions des caméras de capot, de suivi et de recul sont des points de départ pour le jeu.

## Matériaux de référence

Les teintes de sommet sont converties de sRGB vers le linéaire avant éclairage ou émission. Les valeurs suivantes concernent le studio Blender.

| Matériau | Métal | Rugosité | Vernis | Émission |
|---|---|---|---|---|
| `carpaint` | 0,62 | 0,235 | 0,89 | 0 |
| `metal` | 0,81 | 0,256 | 0,11 | 0 |
| `blackmetal` | 0,67 | 0,295 | 0,12 | 0 |
| `plastic` | 0,04 | 0,44 | 0 | 0 |
| `rubber` | 0 | 0,66 | 0 | 0 |
| `fabric` | 0 | 0,53 | 0,012 | 0 |
| `screen` | 0,10 | 0,24 | 0,10 | 1,22 |
| `light` | 0,10 | 0,19 | 0,30 | 4,20 |
| `redlight` | 0,13 | 0,21 | 0,64 | 4,00 |
| `glass` | 0,08 | 0,084 | 0,31 | 0 |

La peinture principale utilise `#0e6071`. La rugosité du vernis vaut 0,103. Le verre de studio combine transmission 0,39 et alpha 0,61. Pour un matériau translucide Unreal, une opacité proche de 0,33 fournit un premier réglage visuel. L’assembleur de la ville peut renommer `metal` en `chrome` et `glass` en `vitre`.

## Résultats et limites

- [Contrôle NumPy](../Cache/auto/controle.json) — vérification des indices, plages, normales des vitrages, absence de triangles dégénérés et de sommets non référencés, contact des quatre roues au sol et visibilité des deux cadrans.
- En ligne droite, sur un plan horizontal, le sol devient visible à 5,75 m de l’œil du conducteur, soit environ 3,25 m devant le véhicule. Ce résultat provient de la géométrie au repos.
- Le passage de roue laisse une marge radiale conservatrice de 40,6 mm au repos. La marge au panneau intérieur vaut 36,1 mm à 32° de rotation individuelle, 16,8 mm pour la roue intérieure au braquage maximal d’Ackermann et 41,2 mm à l’arrière.
- [Contrôle Blender](../Cache/auto/controle_studio.json) — 48 positions des trains roulants et 40 positions du volant et des aiguilles ont été testées contre les triangles fixes. Les garnitures ont aussi été testées contre les vitrages et la tôle haute. La scène sauvegardée a été rouverte pour comparer les coordonnées et vérifier les pilotes.
- Un test complémentaire estime la garde pour 68 combinaisons de roulis et de tangage par roue. Il modélise une caisse dont la rotation visuelle respecte `1,80 × |tangage| + 1,15 × |roulis| ≤ 0,034`, avec les angles en radians. Dans ce cas, les marges conservatrices sont de 12,9 mm dans l’arche et de 5,9 mm au panneau intérieur avant. Ce cas se substitue à l’essai vertical. Les deux déplacements ne sont pas cumulés.

Ces tests échantillonnent les positions des pièces mobiles. Les paramètres de masse, de suspension, d’adhérence et de collision relèvent du moteur de jeu. Les trois rétroviseurs comportent des surfaces réfléchissantes. Les caméras de réflexion en temps réel restent à gérer côté moteur. Les motifs de l’écran central et de la climatisation sont décoratifs. Les optiques sont émissives et la projection des faisceaux dépend de l’éclairage du jeu.

