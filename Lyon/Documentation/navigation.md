# Navigation embarquée de Lyon

## État de la préparation du 19 décembre 2026

Le réseau orienté de simulation est livré et vérifié dans [Cache/reseau/reseau.json](../Cache/reseau/reseau.json). Le [routeur Python](../Outils/reseau/navigation.py) et les [contrôles du graphe](reseau.md) restent disponibles. La navigation native Unreal est reportée à la prochaine séance.

[NavigationRives.h](../Outils/navigation/NavigationRives.h) décrit une interface préparatoire. Son implémentation C++ et le fichier de données binaire restent à écrire. Ne pas intégrer cet en-tête seul au jeu. Aucun fichier du dossier Jeu n’a été modifié dans ce lot.

Les [quartiers de la Métropole](https://www.data.gouv.fr/datasets/quartiers-des-communes-de-la-metropole-de-lyon) et les [communes des environs](https://www.data.gouv.fr/datasets/communes-de-la-metropole-de-lyon-et-ses-alentours-a-partir-de-2024) ont été acquis sous Licence Ouverte 2.0. Les quatre fichiers de données et de provenance sont dans [Cache/navigation](../Cache/navigation). Le [script territoires.py](../Outils/navigation/territoires.py) relit les archives hors ligne et accepte l’option `--fetch` pour restaurer les archives manquantes. L’inventaire contient 201 périmètres de quartiers et 192 communes de la zone élargie.

## Suite prévue

1. Exporter le réseau figé en binaire avec une grille spatiale, des références aux tronçons orientés et les 374 manœuvres interdites. Prévoir le chargement via `Lyon::Chemin(TEXT("Navigation/reseau.lynav"))`.
2. Produire des points de départ sur chaussée pour les 58 communes, puis les quartiers documentés et accessibles. Les mètres du jeu suivent `X = E − 843000`, `Y = 6519000 − N` et `Z = H − 160`. Le cap du véhicule est en radians. Les rotations Unreal utilisent les degrés.
3. Projeter la voie de droite sur les triangles des dalles de `Cache/axes/meshes`, des chaussées détaillées de `Cache/voirie/meshes` et du tablier de `Cache/pont/meshes`. Distinguer les niveaux superposés avec la cote du profil. Dans le corridor de Bellecour, comparer la trajectoire à `Cache/voirie/route.json`.
4. Implémenter la localisation 3D, les requêtes de minimap et le routage tenant compte de la direction d’arrivée à chaque carrefour. Lisser les raccords et vérifier leur maintien sur la chaussée.
5. Contrôler hors moteur la lecture du binaire, les accès et interdictions, les départs et la cohérence des altitudes avant toute copie vers le module Rives.

