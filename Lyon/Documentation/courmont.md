# Quai Jules Courmont et rue de la Barre

## Lot gelé le 19 décembre 2026

Les six lots dans `Cache/courmont/meshes/` regroupent 22 424 triangles. La scène comprend les deux rampes du parking devant l’Hôtel-Dieu, les huit mains courantes doubles en inox sur les deux volées et leur retour, et dix potelets devant l’aire de livraison. Les parements et les couronnements sont fractionnés en blocs. Le fond des accès est volontairement opaque et fermé. Il n’y a pas de parking intérieur circulable.

Les NPZ utilisent des coordonnées absolues Lambert-93 et IGN69 en mètres, des triangles CCW et des couleurs de sommet sRGB. Les surfaces de roulement sont exclusivement dans `courmont_barrier_concrete.npz`. Les autres lots séparent la collision et le décor. Le fichier `Cache/courmont/ouvertures.geojson` contient les deux emprises définitives, sans dilatation, à soustraire au sol. Le trottoir de voirie est déjà découpé au sud. Au nord l’appui vient de `sol.tif`. La découpe effective du terrain et les collisions en conduite restent à vérifier dans Unreal.

`Cache/courmont/implantation.json` fournit les ancrages, les matrices et les références aux prototypes. Les instances sont déjà regroupées dans les six NPZ. Importer une seule fois la représentation choisie.

## Contrôles et données

Les 3 158 retours LiDAR retenus sur la partie visible de la rampe sud s’écartent du profil interpolé de 1,57 cm en médiane et 4,73 cm au 95e centile. Au nord les 2 288 mesures donnent respectivement 1,56 cm et 4,61 cm. Les mesures proviennent du même levé que le calage. Elles ne constituent pas une validation indépendante. Les détails de maçonnerie et de ferronnerie sont interprétés à partir des vues de rue. Les résultats, le nombre de triangles et les sommes SHA-256 sont conservés dans `Cache/courmont/controle.json`.

Les [données ouvertes de la Métropole de Lyon](https://data.grandlyon.com/) incluent le LiDAR et l’orthophotographie à 5 cm partagés avec les relevés de l’Hôtel-Dieu, les nez de marche PCRS 12018418 à 12018444 et les habillages 584038 à 584047. Le [panorama du 3 mars 2026](https://panoramax.ign.fr/api/pictures/ee810465-e6c7-42a7-9446-4d3bd3496584/hd.jpg) précise les mains courantes et la [vue du 14 novembre 2025](https://panoramax.ign.fr/api/pictures/d983921b-4866-4d2d-8e5b-c87e054345d1/hd.jpg) documente la rive du parking. Les références Panoramax IGN, leurs auteurs et leurs dates figurent dans `Cache/courmont/references/*.json`. Licence Ouverte 2.0. Aucune image de rue n’est plaquée sur les volumes.

La station Vélo’v 2018, ses 50 bornes, ses 17 vélos illustratifs, son totem et les deux files d’arceaux WB4 et WB5 font déjà partie de `Cache/mobilier`. La capacité de 50 est confirmée par `Cache/direct/instantane.json`. Le nombre de vélos disponibles de cet instantané était périmé lors du contrôle. Aucune disponibilité en direct n’est revendiquée.

## Reproduction du lot gelé

Depuis la racine du projet, avec l’environnement Python géographique de NoHesi et les caches partagés déjà produits, exécuter `python Outils/courmont/ouvrages.py`. Ce programme régénère le lot publié et ses emprises. Il dépend des extractions `Cache/hotel/points.npy`, `Cache/hotel/marches.npz`, de la voirie, du MNT, des WFS de mobilier et des primitives dans `Outils/mobilier`. Les calculs sont limités à un fil. `releves.py` reproduit les plans de contrôle et `apercu.py` produit sur CPU des aperçus autonomes des véhicules, sans modifier la scène.

## Étape suivante hors lot jouable

Les trois carrosseries originales dans `Outils/courmont/motos.py` et la trottinette passent le contrôle des triangles. Les aperçus `controle-sport.png`, `controle-retro.png`, `controle-route.png` et `controle-trottinette.png` sont des projections CPU sans matériau Unreal. Ces modèles ne sont pas encore placés dans la scène. Restent également à fabriquer le silo, les palmiers et les cinq arceaux nord.

Le repère longitudinal de la rue de la Barre est donné par `rue(u,d)` dans `releves.py`. Les vues de février et mars 2026 situent les motos entre WB4 et WB5, approximativement de u=14 à u=29. Les emplacements plus à l'est où l’orthophotographie montrait des motos servent dorénavant aux livraisons. Conserver les véhicules privés déjà placés par mobilier. Voir `references/2rm418.jpg`, `2rm478.jpg`, `2rm366.jpg` et `cadre355_20.jpg`.

Le [silo à verre 1267, 15 rue de la Barre](https://data.grandlyon.com/geoserver/ogc/features/v1/collections/metropole-de-lyon%3Agic_collecte.siloverre/items/gic_collecte.siloverre.1725) est documenté dans `references/silos.geojson`. Le point de l’inventaire est décalé par rapport au relevé. Préférer le centre de la coiffe observé au LiDAR vers u=69,31 m et d=2,99 m, hauteur proche de 2 m. Éviter la corbeille et le poteau d’incendie WH6 déjà présents dans mobilier.

Les bacs de palmiers de l’entrée de la Barre se situent vers (32,2 m, −0,6 m) et (38,8 m, −0,6 m). Dans le repère du quai `en(u,d)`, des paires sont relevées autour des abscisses 7,7 et 13 m, puis 58,4 et 63,8 m. Les deux grands sujets proches du portail central de l’orthophotographie sont absents des vues de novembre 2025. En vérifier la saisonnalité avant placement. Les cinq arceaux Wilmotte du 19 quai Jules Courmont correspondent au gid 5155 de la [couche métropolitaine](https://www.data.gouv.fr/datasets/parcs-de-stationnement-velos-de-la-metropole-de-lyon), près du centre (u=168,6 m, d=8,1 m). Le modèle de cycle et les arceaux réutilisables sont déjà disponibles dans `Outils/mobilier/cycles.py`.
