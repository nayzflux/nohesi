# Végétation basse dans Unreal Engine 5.9

[Modèles botaniques et niveaux de détail](botanique.md) · [Terrain](terrain.md) · [Arbres](arbres.md) · [Graphe de production](../Jeu/Content/Rives/Botanique/PCG_Bas.uasset)

Le graphe `/Game/Rives/Botanique/PCG_Bas` sème les pelouses, les herbes hautes, les fleurs et les massifs autour des caméras. L’emplacement des arbres se traite séparément, à partir de leur inventaire et des relevés. Les emprises herbeuses, le relief et la tonalité locale proviennent de données géographiques. La répartition des espèces, les variations de taille et les fleurs sont des choix visuels.

## Répartition du travail

La préparation hors ligne compare les polygones de végétation à la photographie aérienne, puis enlève les espaces réservés aux autres ouvrages. Elle conserve une description du sol par mètre carré utile. Le jeu charge ces descriptions à proximité des joueurs. Le graphe Unreal distribue les instances avec les maillages natifs issus des [modèles de botanique](botanique.md). Les niveaux de détail restent à la charge des `UStaticMesh`. Une modification de modèle ou de matériau peut ainsi se vérifier sans recalculer la géographie.

Les sept nœuds du graphe forment deux branches. Un nœud `Set Grid Size` à 32 m précède une source `SemisRives` pour la pelouse, les herbes hautes et les fleurs. La sortie `Grid Cell Volume` fixe le niveau de la branche. Une seconde source, réglée sur les arbustes, utilise directement la grille par défaut de 64 m. Les quatre sorties aboutissent chacune à un [Static Mesh Spawner d’Unreal](https://dev.epicgames.com/documentation/unreal-engine/procedural-content-generation-framework-node-reference-in-unreal-engine). Ces nœuds terminaux produisent directement des composants instanciés marqués `LyonPrairie` et par type de plante. La sortie générale du graphe peut rester libre.

La [génération hiérarchique](https://dev.epicgames.com/documentation/unreal-engine/hierarchical-generation?lang=en-US) est activée en 2D sur un composant partitionné en mode `GenerateAtRuntime`. Le [planificateur d’Unreal](https://dev.epicgames.com/documentation/unreal-engine/runtime-hierarchical-generation) choisit les cellules à charger et à retirer selon les sources de génération. Le préréglage 5.9 emploie deux côtés de cellule pour le rayon de génération et un facteur de 1,1 pour le retrait. Une caméra déplacée dans l’éditeur ne reproduit pas nécessairement les conditions du jeu.

| Sortie | Grille | Rayon de génération initial | Début et fin de retrait | Ombres dynamiques |
|---|---:|---:|---:|---|
| Herbe1 | 32 m | 64 m | 22,4 à 28 m | Non |
| Herbe2 | 32 m | 64 m | 42,4 à 53 m | Oui |
| Fleurs | 32 m | 64 m | 33,6 à 42 m | Oui |
| Arbuste | 64 m | 128 m | 97,6 à 122 m | Oui |

Le fondu progressif nécessite un matériau qui consomme le facteur de disparition des instances. L’activation de Nanite et le choix des matériaux changent le comportement effectif à vérifier dans le moteur. Ces réglages constituent une base pour l’analyse de scènes de conduite à différentes vitesses.

La source `SemisRives` s’exécute sur CPU avec des coordonnées monde signées. Elle s’appuie sur les triangles du sol et s’affranchit des requêtes de collision sur les ponts ou les véhicules. Les dalles de 250 m décompressées sont partagées entre tâches, avec un cache des douze plus récemment utilisées, soit environ 9 Mo de données pour douze pelouses pleines. Les instances et ressources graphiques s’ajoutent à ce budget. Une éventuelle migration vers [PCG GPU](https://dev.epicgames.com/documentation/unreal-engine/using-pcg-with-gpu-processing-in-unreal-engine?lang=en-US) devra conserver les coordonnées, le profil du sol, les exclusions et la reproductibilité, puis être comparée avec les mesures d’Unreal Insights.

## Mesures et hypothèses

- Les [masques de terrain](terrain.md) utilisent les pelouses de l’IGN CoSIA 2023 et certains retours de végétation basse du LiDAR. La classe 10 de CoSIA apporte les broussailles. La couleur de l’orthophotographie filtre les sols trop minéraux et module la vitalité à l’intérieur des surfaces plausibles.
- Le pas du masque final est de 50 cm. Sa résolution dépasse parfois la précision réelle des données. La [voirie](reseau.md), les chaussées détaillées quand elles existent, les [bâtiments](bati.md), les plans d’eau et les troncs connus sont retirés. Les découpes des [quais](rhone.md) et les ouvertures de Courmont suivent celles de l’assembleur. Une bande de sécurité supplémentaire écarte les semis des obstacles. Les jardinières sur dalle demandent un niveau de plantation distinct.
- Les dalles et les raccordements conservent leurs triangles d’origine, y compris les raffinements adaptés aux falaises. Chaque mètre utile garde ses quatre coins en centimètres NGF et l’orientation de sa diagonale. La reconstruction refuse une dénivelée de 70 cm ou plus sur un carré de 1 m et une erreur au centre supérieure ou égale à 2,25 cm sur les deux diagonales.
- Le repère Unreal a son origine à E 843 000 m, N 6 519 000 m, H 160 m. X est dirigé vers l’est, Y vers le sud et Z vers le haut. Les coordonnées Lambert-93 et les hauteurs NGF-IGN69 restent en mètres pendant la préparation. Le nœud multiplie les positions par 100 pour le moteur et enfonce le pivot de 5 mm.
- La graine dépend du mètre et de `Variante`, initialement 69001. Les cellules utilisent leur bord nord-ouest inclus et leur bord sud-est exclu, y compris aux coordonnées négatives. `Densite`, entre 0 et 1, module la probabilité de garder chaque candidat. Les plantes suivent la normale de la face et un lacet variable. Les arbustes reprennent un quart de l’inclinaison. L’échelle varie de 0,78 à 1,15 et les plaques rases gagnent encore 20 % horizontalement.


## Fabrication hors ligne

Depuis la racine du dépôt, avec l’environnement géographique du projet contenant NumPy, Shapely, Rasterio, OpenCV, Pyogrio et les dépendances des scripts de terrain et de ville, lancer les commandes suivantes. Le cache des données géographiques doit déjà exister. Aucune de ces étapes ne télécharge de source.

```powershell
$geo = "$HOME\Dev\NoHesi\Outils\geo\Scripts\python.exe"
& $geo -B Outils/pcg/tester.py
& $geo -B Outils/pcg/cuire.py
& $geo -B Outils/pcg/verifier.py --jeu
& $geo -B Outils/pcg/cuire.py --region
& $geo -B Outils/pcg/verifier.py --region --jeu
& $geo -B Outils/pcg/sonder.py --jeu
```

Le premier passage traite les trente dalles du pilote. L’option `--region` étend l’opération à l’index actuel du terrain. `--id T_842750_6518750_250` permet d’isoler une dalle. `--force` demande son recalcul même si les dépendances paraissent inchangées. Relancer le cuiseur après une mise à jour des autres couches. Les dates, les tailles des dépendances et la géométrie des dalles déterminent les invalidations. Les contrôles `--jeu` exploitent les maillages assemblés dans `Jeu/Content/Territoire/terrain`. Ils peuvent être omis avant l’assemblage.

Le répertoire `Cache/pcg/cuit` contient les seules données géographiques de ce lot à livrer dans `Jeu/Content/Territoire/pcg`. Employer une copie à contenu identique et redémarrer le jeu après une mise à jour. Le manifeste `territoire.json` active le composant. Les paquets `V_X_Y.bgv` sont indexés par le coin nord-ouest en mètres du jeu. L’en-tête little-endian de 24 octets est composé de la signature `BGV1`, de deux coordonnées signées 32 bits, du nombre de mètres, du CRC32 des données décompressées et de la taille zlib. Un enregistrement de 12 octets contient l’index linéaire 16 bits, les drapeaux de quadrants, de diagonale et de massifs, la teinte puis les quatre hauteurs 16 bits nord-ouest, nord-est, sud-ouest et sud-est.


## État de livraison et reprise

Le 19 décembre 2026, les six tests unitaires ont réussi. L’éditeur UE 5.9 a créé et enregistré le graphe à sept nœuds, ce que confirme [le journal de cuisson](../Cache/logs/cuisson02.log). Le [contrôle du pilote](../Cache/pcg/controle-pilote.json) porte sur les trente dalles recalculées avec les découpes précises du Rhône et de Courmont. Les **126 438 placements théoriques** comprennent 120 376 plaques rases, 3 464 hautes, 2 596 fleurs et 2 arbustes. Chaque pied trouvé dispose d’un triangle d’appui RIV2 et aucun n’intersecte les exclusions contrôlées. L’écart maximal entre le sol consommé et la position calculée, avant l’enfoncement artistique de 5 mm, est inférieur à 4,97 mm. Cette mesure compare deux surfaces numériques. Elle ne représente ni la précision géographique du terrain ni le nombre d’instances affichées simultanément.

Le premier lot métropolitain avait été cuit sur l’ancien découpage de 799 dalles. Le terrain est passé à 825 dalles. La mise à jour régionale est suspendue pour la livraison jouable. Reprendre par `cuire.py --region`, puis `verifier.py --region --jeu` et `sonder.py --jeu`. Vérifier la concordance du manifeste avec l’index du terrain, puis actualiser le répertoire livré. Les sondes régionales n’ont pas encore été validées. La liste des paquets et leurs empreintes sont dans [l’index du cache](../Cache/pcg/index.json).

Pour régénérer le graphe, intégrer [l’en-tête](../Outils/pcg/PrairiesRives.h) et [l’implémentation](../Outils/pcg/PrairiesRives.cpp) au module Rives avec la dépendance `PCG`. Après compilation et import des quatre `SM_`, exécuter `.\Outils\Moteur.ps1 matiere -Script "$PWD\Outils\pcg\graphe.py"`. Par défaut, le script conserve le graphe existant. La variable `LYON_PCG_REFAIRE=1` reconstruit uniquement le graphe marqué par le script. Appeler `Lyon::InstallerPrairies(GetWorld())` au démarrage du monde de jeu, conserver l’acteur renvoyé et le transmettre à `Lyon::RetirerPrairies` au retrait de la couche. `-NoLyonPCG` permet de comparer la scène sans cette couche. `-NullRHI` la désactive aussi.

Pour vérifier l’exécution réelle, lancer une scène avec `-LyonPCGTrace` et visiter les coordonnées locales X = −370 m et Y = −50 m. Le [tableau des cellules](../Cache/pcg/cellules-pilote.json) prévoit 3 827 points pour la grille de 32 m commençant à X = −384 m et Y = −64 m. Comparer les journaux avec `& $geo -B Outils/pcg/traces.py chemin\du\journal.log`, à densité 1 et variante 69001, puis examiner les composants `LyonPrairie` et la disparition des instances à distance. Le contrôle des points ne remplace pas l’inspection du rendu des maillages.

## Sources et crédits

Conserver les mentions des producteurs et les millésimes des couches géographiques lors de la diffusion, conformément à la [Licence Ouverte 2.0](https://www.data.gouv.fr/pages/legal/licences/etalab-2-0). La couverture provient de [l’IGN, CoSIA 2023](https://www.data.gouv.fr/datasets/cosia). La Métropole de Lyon fournit les [orthophotographies 2023 avec CRAIG et GEOFIT](https://www.data.gouv.fr/datasets/orthophotographie-2023-de-la-metropole-de-lyon), les [relevés laser 2023](https://www.data.gouv.fr/datasets/nuage-de-points-lidar-2023-de-la-metropole-de-lyon), le [MNT 2023](https://www.data.gouv.fr/datasets/modele-numerique-de-terrain-2023-de-la-metropole-de-lyon) et les [limites communales de 2024](https://www.data.gouv.fr/datasets/communes-de-la-metropole-de-lyon-a-partir-de-2024). Les notices du [réseau](reseau.md), des [bâtiments](bati.md), des [arbres](arbres.md) et du [terrain](terrain.md) détaillent les autres sources et dates à conserver.
