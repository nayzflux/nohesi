# Voirie régionale de Lyon

## État gelé le 19 décembre 2026

Le jeu utilise la première génération de **Cache/axes/meshes** et ses emprises dans **Cache/axes/masques**. Le manifeste **Cache/axes/index.json** recense les fichiers publiés. Cette couche complète les chaussées détaillées de la Guillotière. Les deux ponts Wilson et Université conservent leurs tabliers de première génération et leur emprise FPC. Leurs garde-corps sont paramétriques.

| Mesure | Résultat |
|---|---:|
| Tronçons d’entrée IGN et liaisons validées | 69 767 |
| Dalles candidates de 500 m | 2 408 |
| Dalles avec géométrie | 2 357 |
| Fichiers NPZ | 11 979 |
| Poids compressé | environ 1,19 Go |
| Triangles, chaussées, peintures et ouvrages compris | environ 46,22 millions |
| Surface de chaussées projetée, niveaux cumulés | 29,43 km² |
| Appuis échantillonnés sur le terrain | 4 726 342 |
| Appuis hors terrain après les 26 extensions | 0 |

Les positions sont en mètres, E et N Lambert-93 EPSG 2154, H IGN69. Chaque dalle porte les coordonnées de son coin sud-ouest. Les fichiers contiennent vertices en double, faces antihoraires int32, color sRGB, material et role. Les attributs uv métriques et normals sont présents sur les surfaces lissées. Le rôle road désigne une face supportant les roues, decal une peinture, ground une surface secondaire, barrier un obstacle et decor un élément visuel. Les masques de terrain comprennent les rôles road et portal. Ils laissent le sol disponible sous les tabliers.

L’altimétrie provient du travail de profilage de l’étape réseau. Les sections transversales et les marquages courants restent des estimations dérivées des largeurs, classes et nombres de voies. Les limites de la chaussée ne sont pas encore calées au fil d’eau dans le modèle régional. Le jeu ne doit pas présenter ces marquages comme un relevé de police de circulation. Les emprises du pont de la Guillotière et des chaussées détaillées sont réservées aux couches correspondantes.

## Vérifications effectuées

- **Cache/axes/controle.json** couvre 4 562 joints de dalles. Sur 116,79 km de coutures, l’écart vertical maximal des arêtes communes est de 0,00000014 m. La section de 29,062 m sans opposé régional est raccordée aux deux sorties détaillées du quai, dont la trémie.
- **Cache/axes/controle-axes.json** compare 1 124 319 milieux de segments à leurs supports 3D, pondérés par longueur planimétrique. Sur les 5 784,35 km d’axes cumulés, la première mesure a trouvé une surface de type road sur 99,99846 % du parcours échantillonné. L’écart médian au profil qui a servi à la synthèse est de 2,6 mm. Ce contrôle interne ne mesure ni la précision par rapport au terrain réel ni la possibilité de conduire sans incident sur toutes les rues.
- Les 19 échantillons initialement hors chaussée se trouvaient sur des trottoirs, des bordures ou des îlots du pilote. La couche voirie a depuis reconstitué les trottoirs traversants et l’accès au stationnement de la place Victor-Basch. La mesure régionale ci-dessus est antérieure à ces retouches.
- **Cache/axes/controle-terrain-etendu.json** contient les 825 essais de découpe des terrains. Aucun centre de triangle restant ne tombe dans l’emprise retirée. L’écart d’aire maximal est de 9 × 10⁻⁸ m². L’outil terrain_axes.py fournit axes(src,p,t,d) et decouper(p,t,d,polygone,bord=None). Les attributs du terrain et les normales partagées sont interpolés par coordonnées barycentriques. L’altitude est raccordée à 12 mm sous la chaussée lorsque l’écart est faible. Les murs de soutènement absorbent les différences plus fortes.
- **Cache/axes/revision1** conserve séparément douze dalles corrigées. Les six anomalies de plus d’un mètre de la première génération, situées à la Porte de La Pape, Laurent Bonnevay, sur l’A43 et l’A450 et au boulevard de la Bataille de Stalingrad, provenaient de la découpe des appuis d’ouvrages au-dessus d’une voie indépendante. Le résidu vertical maximal des six témoins ramené au profil est de 1,75 cm sur la révision. Aucun défaut de raccord à leurs dalles voisines n’a été détecté. La révision inclut les nouvelles coupes de voirie, dont 37 à 40. Elle reste hors du jeu au moment du gel.

## Reprise

Le poste dispose de Python géospatial dans le dossier Outils/geo du dépôt NoHesi. Les scripts lisent les caches relatifs à la racine du projet Lyon. Aucun téléchargement n’est réalisé sans l’option --fetch.

1. Lire Cache/axes/index.json et Cache/axes/revision1/index.json. Ne pas confondre les maillages gelés et la révision en parallèle. Le code de génération a déjà intégré la correction des six profils. La reconstruction complète via generer.py --all --resume produirait donc une révision plus récente.
2. Pour l’essai sur les douze dalles de révision, Outils/axes/reprises.py prépare les sorties séparées. L’option --publish les bascule après contrôle des sources et des joints. Coordonner cette bascule avec l’assemblage du terrain et la recomposition du Landscape. Les surfaces drapées, les masques et les objets assis sur la chaussée peuvent devoir être réexportés ensemble.
3. Les sources de limites actuelles sont déjà acquises et indexées. collecter.py vérifie le cache de 600 220 objets de limites PCRS. releve.py a indexé 5 477 614 segments métriques, en rejetant les géométries vides, aberrantes ou trop brèves. Une grande partie des coordonnées Z est nulle ou absente dans la source. Pour ces segments, garder les profils altimétriques existants. archives.py vérifie les quatre références FPC archivées. referentiel.py a préparé leurs géométries et 37 568 sections PVO dans Cache/axes/reference.
4. La prochaine génération sera préparée dans **Cache/axes/precision**, en parallèle du gel. Rapprocher les limites PCRS perpendiculairement aux axes, vérifier leur continuité et leur compatibilité avec les largeurs PVO et la trame des îlots, puis générer trottoirs, bordures et bateaux sans recouvrir les ouvrages détaillés. Le calage régional reste à implémenter. Prévoir des polygones de trottoir distincts des emprises routières pour préserver les arbres. Démarrer par une zone contrôlée, tester les jonctions de terrain et comparer les profils sur les voies réellement parcourues avant déploiement.
5. Pour les ponts Wilson et Université, conserver les tabliers actuels jusqu’à livraison des deux ensembles de coupes de tête et des meshes de remplacement. Les polygones de Cache/ouvrages/masque.geojson seuls ne suffisent pas. Les références FPC sont 1246 et 6. Lors de leur mise en place, remplacer les deux tabliers régionaux et coordonner les quatre entrées avec les raccords des quais hauts.
6. Les contrôles sont disponibles via controler.py, controle_axes.py, controle_terrain.py et test_echangeurs.py. Les fichiers d’anomalies restent des diagnostics à relire. Les pentes élevées détectées près des échangeurs, des trémies et des rues de coteau méritent des essais physiques en véhicule.

## Provenance

Les axes et leurs profils suivent les sources et millésimes décrits dans la documentation de l’étape reseau. La Métropole de Lyon fournit les [chaussées et trottoirs](https://www.data.gouv.fr/datasets/chaussees-et-trottoirs-de-la-metropole-de-lyon), les [limites de voirie PCRS](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-limite-de-voirie) et les fonds de plan. La notice PCRS nationale du 18 décembre 2026, consultée le 19 décembre, indique une Licence Ouverte 2.0. Les réponses et empreintes des pages sont conservées dans Donnees/axes/pcrs.

Les notices nationales archivées au 15 janvier 2026 des [bords de chaussée](https://www.data.gouv.fr/api/1/datasets/bords-de-chaussee-et-trottoirs-de-la-metropole-de-lyon/), [îlots de trame urbaine](https://www.data.gouv.fr/api/1/datasets/ilots-de-la-trame-urbaine-de-la-metropole-de-lyon/), [îlots directionnels](https://www.data.gouv.fr/api/1/datasets/ilots-directionnels-de-la-metropole-de-lyon/) et [ponts](https://www.data.gouv.fr/api/1/datasets/ponts-de-la-metropole-de-lyon/) indiquent aussi la Licence Ouverte 2.0. La collecte WFS du 19 décembre 2026 conserve ces notices et les empreintes des couches sous Donnees/axes/fpc. Ces références plus anciennes servent à contrôler les limites actives lorsque les deux existent.
