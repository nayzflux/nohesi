# Fourvière, état des relevés

## Version jouable du 19 décembre 2026

**Conserver les deux objets de la ville générique.** La préparation des données s'arrête avant la modélisation détaillée. Aucun masque ni lot de remplacement n’est actif. Le modèle du sanctuaire comprend aussi les bâtiments annexes au sud. La tour comprend les volumes au pied et au nord de la structure. Une suppression globale sans reprise de ces volumes créerait des lacunes.

| Ensemble | building_id | gml_id | Dalle | Emprise Lambert 93 en mètres |
| --- | --- | --- | --- | --- |
| Basilique et dépendances | 385001183 | 69385AL145 | E841500_N6519500 | E 841606,7–841689,2 et N 6519617,4–6519732,8 |
| Tour métallique et dépendances | 385001319 | 69385AD29 | E841500_N6519750 | E 841619,1–841657,2 et N 6519879,7–6519949,7 |

## Observations

Le relevé `18415_51750.laz` couvre les deux monuments. La reprojection de 11 007 418 retours a produit `Cache/fourviere/points.npy`. Les colonnes sont E moins 841600, N moins 6519600, hauteur IGN69, classe et identifiant de bande. Le repère horizontal de calcul est le Lambert 93 en mètres. Reprendre les trois premières colonnes et ajouter [841600, 6519600, 0] pour former les positions du projet. Les points autour de chaque édifice incluent végétation, chaussées et constructions voisines.

| Échantillon de contrôle | Est (m) | Nord (m) | Maximum observé IGN69 (m) |
| --- | ---: | ---: | ---: |
| Tour nord-est, groupe haut | 841671,28 | 6519723,03 | 355,38 |
| Tour sud-est, groupe haut | 841668,93 | 6519696,30 | 355,22 |
| Clocher sud | 841641,13 | 6519681,55 | 341,47 |
| Tour métallique au-dessus de 335 m | 841629,32 | 6519889,64 | 377,38 |

Ces positions correspondent aux centres des boîtes des groupes de retours adjacents en projection, avec un seuil de 328 m pour le sanctuaire. Les maxima peuvent inclure des tiges, des installations techniques et des pointes. Les distinguer des couronnements principaux avant de fixer une hauteur. La maquette du bâti courant de 2018 plafonne à 335,71 m sur l’îlot de la basilique, contre 350,79 m sur le modèle patrimonial du même millésime. Le second contient 257 polygones de couverture, 1 276 de murs et 216 classés en sol. Le [sanctuaire](https://www.fourviere.org/fr/vie-du-site-notre-dame-de-fourviere/notre-dame-de-fourviere/la-basilique/) indique une hauteur de 48 mètres pour ses quatre tours. Le maximum du LiDAR ne constitue donc pas une mesure de cette hauteur. Le [classement de l’ensemble](https://pop.culture.gouv.fr/notice/merimee/PA00117783) permet de distinguer les édifices.

## Reprise

La première collecte a validé 189 objets pour 506 663 404 octets transférés, dont 186 tuiles de référence du photomaillage. Le journal d’acquisition `Donnees/fourviere/sources.json` enregistre chaque ressource validée, sa provenance, son empreinte et la date d’accès. Les sources communes requises sont l’inventaire `Donnees/bati/inventaires/69385.json`, le bâti général `Donnees/bati/LYON_5EME_BATI_2018.gml`, les empreintes des deux dalles dans `Cache/bati/empreintes` et les index 3D Tiles du secteur dans `Donnees/maillage`. Les deux commandes suivantes, à exécuter depuis la racine du projet, reprennent les acquisitions manquantes puis les vérifications. Le fichier patrimonial de la tour reste à acquérir. Sans `--fetch`, aucune connexion n’est effectuée.

```powershell
$geo = "$HOME\Dev\NoHesi\Outils\geo\Scripts\python.exe"
& $geo Outils\fourviere\sources.py --fetch --photo --tour
& $geo Outils\fourviere\releves.py
```

La commande de collecte utilise la plage HTTP du membre du ZIP communal et en vérifie le CRC, puis réutilise les tuiles existantes. Les tuiles photo concernent uniquement la basilique et les bâtiments attenants. La dalle aérienne de 5 cm couvre aussi la tour. Si le millésime change, recalculer les caches du relevé et contrôler les identifiants.

1. Recaler les surfaces de l’édifice et leurs axes sur les points par bande. Contrôler les croix, antennes et hauteurs sur des coupes distinctes. Décoder les tuiles de référence avec `Outils/ville/photo.py` et `Geodesie`. Conserver la séparation entre observations et volumes de jeu.
2. Modéliser les quatre tours, leur couronnement, la nef, l’abside orientale, le porche, la chapelle et son clocher. Concevoir le treillis de la tour métallique séparément. Préserver les annexes manquantes du modèle patrimonial à partir du bâti courant.
3. Vérifier les silhouettes depuis le pont de la Guillotière puis contrôler les détails depuis le parvis. Réserver des retours LiDAR par bande au contrôle. Calculer les résidus de hauteur et les distances perpendiculaires aux parements.
4. Livrer les lots en positions Lambert 93 et altitude IGN69 dans `Cache/fourviere/meshes` selon le contrat d’assemblage. Attendre la validation des deux ensembles avant de générer `remplacement.json` et son champ `remove_building_ids`.

## Sources ouvertes

Métropole de Lyon, avec le CRAIG pour les acquisitions aériennes. [Maquettes 3D des communes de 2018](https://www.data.gouv.fr/datasets/maquettes-3d-texturees-2018-des-communes-de-la-metropole-de-lyon), [LiDAR 2023](https://www.data.gouv.fr/datasets/nuage-de-points-lidar-2023-de-la-metropole-de-lyon), [orthophotographie 2023](https://www.data.gouv.fr/datasets/orthophotographie-2023-de-la-metropole-de-lyon) et [photomaillage 3D](https://www.data.gouv.fr/datasets/photomaillage-3d-de-la-metropole-de-lyon). Les données sont publiées sous [Licence Ouverte Etalab 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/).

