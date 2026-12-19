# Le Rhône et les terrasses de la Guillotière

Ce lot couvre le fleuve et les bas-ports autour du pont de la Guillotière. L’axe de l’eau suit environ **2,23 km** entre les ordonnées Lambert-93 6 518 000 et 6 520 100 m. La reconstruction des deux rives se concentre sur le pont de la Guillotière, jusqu’au pont Wilson côté nord. Plus loin, le niveau du fleuve est prolongé dans le contour du fond de plan.

| Élément | Restitution |
|---|---|
| Rhône | 406 294 m² du contour communautaire, courant orienté vers l’aval et raccord sous les parements |
| Rive droite | 1 192 m² hors eau, mur maçonné, cordons, couvertines, retours sur le pont, emmarchement en U de 29 contremarches et terrasse basse |
| Rive gauche | 23 167 m² hors eau, promenade, piste cyclable, passages sous tablier, trois rangées de gradins, miroir d’eau, caillebotis, rampe du bas-port et jardin côté Wilson |
| Terrasse aval | Deux bols de skate aux contours mesurés, paliers, deux modules bas de glisse, terrain tracé et deux buts |
| Détails | Mains courantes, 17 éclairages, 41 galets, 19 organeaux, corbeilles, joints de dalles et bandes en pavés |

Le tablier, les culées, les piles, les voies hautes, les bâtiments et les arbres relèvent des autres lots. Les vues de contrôle sont des rendus de travail Blender. Les matériaux définitifs, l’eau animée, les collisions et la lumière du jeu relèvent du moteur.

## Sources et datation

Les relevés, les orthophotos et les données de plan proviennent de la **Métropole de Lyon**, sous [Licence Ouverte 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/). Les extractions locales datent du 19 décembre 2026. La date d’extraction et le millésime de prise de vue sont distincts.

- [Nuage de points LiDAR 2023](https://www.data.gouv.fr/datasets/nuage-de-points-lidar-2023-de-la-metropole-de-lyon), mesure Sintégra pour le groupement CRAIG et Métropole de Lyon. Les campagnes du produit couvrent 2023 et 2024. Les dalles locales 18425_51740, 18425_51745, 18430_51740, 18430_51745 et 18430_51750 fournissent les classes 2 du sol et 9 de l’eau. La fiche du producteur annonce 10 cm en altimétrie et 20 cm en planimétrie.
- [Orthophotographie 2023](https://www.data.gouv.fr/datasets/orthophotographie-2023-de-la-metropole-de-lyon), acquisition GEOFIT à 5 cm pour le même groupement. L’ortho sert à localiser les cheminements, les décrochements des gradins, les ouvrages du skatepark et les blocs de granit. Les couleurs des sommets à l’intérieur des bols proviennent d’un échantillonnage du béton sur cette ortho.
- [Plans d’eau importants](https://www.data.gouv.fr/api/1/datasets/plans-deau-importants-de-la-metropole-de-lyon/) et [ponts](https://www.data.gouv.fr/api/1/datasets/ponts-de-la-metropole-de-lyon/) du fond de plan communautaire. Les deux notices nationales sont archivées depuis le 15 janvier 2026. Les objets ont été extraits du service WFS de la Métropole. Les notices et les dates figurent dans `Donnees/voirie/fpcplandeau.metadata.json` et `fpcpont.metadata.json`. Le Rhône correspond au `gid` 30. Les ouvrages 1, 6, 19, 41, 154 et 1246 sont réservés au voisinage du `gid` 26 de la Guillotière.
- [Lignes de rupture de pente 3D](https://www.data.gouv.fr/datasets/lignes-de-rupture-de-pente-3d-de-la-metropole-de-lyon), [marches du PCRS](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-marche-escalier) et [affleurants ponctuels du PCRS](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-affleurant-point). Les contours 152096, 153213, 153214 et 153461 servent aux deux bols. Des marches de la rive droite n’ont qu’une cote nulle dans le relevé vectoriel. Leur planimétrie est conservée et leur dénivelé est recalé sur les coupes laser.
- Panoramax IGN, producteur Grand Lyon, Licence Ouverte 2.0. Les panoramas du [passage inférieur](https://panoramax.ign.fr/api/pictures/b49d017f-2de5-485f-a7cc-5e4e80052ba7/hd.jpg) et du [miroir d’eau](https://panoramax.ign.fr/api/pictures/0e7aa4d4-a389-4a5e-8579-fb9ce3d8dac1/hd.jpg) servent de références visuelles. Les images panoramiques restent hors des maillages. Le dossier `Donnees/pont` conserve leur provenance.
- Les [concepteurs des berges, In Situ](https://in-situ.fr/projets/les-berges-du-rhone/), la [Métropole](https://www.grandlyon.com/parc/berges-du-rhone) et la [Ville de Lyon](https://www.lyon.fr/lieu/terrain-de-sport/aire-des-berges-du-rhone) décrivent les aménagements sportifs et paysagers.

Le journal `Cache/rhone/integrite.json` donne les empreintes SHA-256 des fichiers d’entrée nécessaires et des sorties de livraison. Les fichiers `*.meta.json` de `Donnees/rhone` contiennent pour chaque requête WFS l’URL, le nombre d’objets et l’empreinte de la réponse. Les couches `murpcrs` et `quaifluviomaritimepcrs` participent au diagnostic. La seconde est vide dans l’emprise retenue.

## Niveau et repère

Les LAZ d’origine sont en CC46, EPSG:3946. Les calculs reprojettent les coordonnées horizontales en Lambert-93, EPSG:2154. La cote verticale reste en mètres NGF-IGN69. Le repère de calcul retire 843 000 m à l’est et 6 519 000 m au nord. Les livrables NPZ et GeoJSON contiennent les coordonnées **absolues**.

Le plan d’eau résulte de 419 870 impacts de classe 9 situés à plus de huit mètres des rives et entre 161,8 et 162,8 m NGF. Une droite est ajustée aux médianes de tranches nord-sud de 100 m. Les quantiles de chaque tranche sont conservés dans `Cache/rhone/eau.json`.

```text
H = 162,300988679 + 0,000030721392 × (N − 6 519 000) m IGN69
```

Le pont est donc au-dessus d’une eau voisine de 162,305 m. La pente apparente est d’environ 3,07 cm par kilomètre de nord. Le plan est extrapolé aux extrémités, en particulier au sud des dalles disponibles. Il s’agit du niveau issu du levé. Le niveau d’une station hydrométrique éloignée demande un rattachement local avant tout ajustement en jeu. Le miroir d’eau des gradins possède sa propre surface calme, indépendante du débit du Rhône.

## Fichiers d’assemblage

| Fichier sous `Cache/rhone` | Usage |
|---|---|
| `meshes/*.npz` | 14 ensembles par matériau et rôle. 135 664 sommets et 127 564 triangles |
| `meshes/water_decor.npz` | 8 966 triangles de surface, débord de sécurité de 1,70 m au pied des parements. Coordonnées UV métriques, V décroissant vers l’aval |
| `masque-eau.geojson` | 385 448,39 m² de découpe limitée au fleuve. Les emprises voisines et les deux péniches amarrées près de Wilson restent protégées |
| `masque.geojson` | 409 679,59 m² de découpe totale, eau et quais. Une réserve de 1,80 m protège les six autres ouvrages |
| `limites-hautes.geojson` | Deux polylignes XYZ du sud vers le nord, champs `bank=west` et `bank=east` pour raccorder les autres lots |
| `controle.json` et `comparaison-lidar.json` | Contrôle du format, de la couverture, des UV et des altitudes |
| `epreuves/*.png` | Vues de contrôle du pont et des berges traitées dans ce lot |

Les NPZ se chargent avec `allow_pickle=False`. Les sommets sont en `float64`, les faces en `int32`, les couleurs sRGB en `uint8` et les UV lorsqu’ils sont présents en `float32`. Les triangles sont orientés dans le sens trigonométrique vus de l’extérieur. Les rôles `ground`, `barrier` et `decor` distinguent les sols, les parois et les détails. Les quais supérieurs associés à la voirie restent hors de la découpe des gradins.

## Contrôles et limites

Sur 93 659 points de contrôle du sol tirés avec remise, 89 891 rencontrent verticalement un triangle étiqueté `ground`. Un même impact laser peut donc apparaître plusieurs fois. La sélection exclut le tablier, une marge autour du pont et les bords du masque. Les autres impacts peuvent correspondre aux talus et parois classés `barrier`. Sur la partie comparable, **l’écart absolu médian est de 4,8 cm**, le 90e centile de 16,9 cm et le 95e centile de 24,5 cm. La médiane signée est de −2,2 cm. Cette comparaison emploie la même campagne que l’ajustement des marches. Elle mesure la cohérence interne de la restitution. Une expertise de précision indépendante demanderait d’autres points de contrôle.

Le contrôle horizontal par unions arrondies à 3 puis 5 mm produit environ 1,03 m² de très fines différences cumulées. Aucune poche ne subsiste après une érosion de 2 cm. Le plus grand résidu isolé est inférieur à 0,044 m². L’intersection des deux masques avec les six ouvrages protégés est nulle. Les UV de l’eau sont sans retournement. La reconstruction intégrale et celle depuis les profils en cache ont produit les mêmes empreintes de livraison.

La vue oblique depuis la piste cyclable a révélé huit triangles de contremarche retournés sur 1,56 m de longueur au décroché du premier palier. Le calcul déduit désormais la normale de la tangente locale de chaque nez de marche. Le test `retour_miroir` de `controle.py` vérifie les 17 segments de la ligne de rupture 153325, y compris le retour transversal visible depuis le bassin.

Le contrôle avec l’inventaire d’arbres local rencontre 73 troncs sur les sols des berges. L’écart maximal entre la base des troncs et leur surface d’appui est de 3,7 cm pour cette version des lots. Les mesures sont dans `Cache/rhone/raccord-arbres.json`.

Les arrondis des bols, la forme des galets, les joints et les gabarits de luminaires sont des restitutions. Certains appuis de mât hors des relevés ponctuels sont estimés à partir des ombres de l’ortho et du nuage. L’extrémité en fuseau des gradins vers Wilson, les angles de murs et le dessous du pont sont plus incertains que les sections dégagées. Les péniches restent dans le photomaillage source. Les versants immergés sont fermés sous le niveau de l’eau, sans bathymétrie. Les dalles ne représentent ni les crues, ni les chantiers, ni l’occupation en temps réel.

## Régénération

Depuis la racine du projet, avec l’environnement géographique du dépôt voisin sur cette machine, la commande suivante relit les dalles, recalcule les profils, produit les NPZ et vérifie l’assemblage.

```powershell
$python = Resolve-Path "..\NoHesi\Outils\geo\Scripts\python.exe"
& $python "Outils\rhone\produire.py"
```

Les cinq extraits intermédiaires `*.npy` du LiDAR occupent environ 256 Mo dans `Cache/rhone`. La reconstruction leur associe un fichier `*.npy.json` qui référence l’empreinte du LAZ, du plan d’eau et de l’extrait lui-même. Une copie absente, périmée ou corrompue est reconstruite localement, y compris pour le contrôle en mode `--reuse`. Ces extraits n’ont pas à être transférés avec les sources sur une autre machine. Après tout changement des données d’entrée, lancer la reconstruction complète afin de recalculer également les profils et le niveau du fleuve.

Sur une autre machine, Python 3.11 ou ultérieur doit disposer de NumPy, SciPy, Shapely avec triangulation contrainte, Rasterio, OpenCV, pyproj, laspy et lazrs. Le calcul principal est hors ligne. Il s’appuie sur les LAZ dans `Donnees/releves`, l’ortho projetée `Cache/releves/ortho.tif` et les couches déjà extraites dans `Donnees/voirie` et `Donnees/rhone`. Le masque du pont permet la comparaison des hauteurs. La commande `produire.py --reuse` conserve les limites hautes et les profils déjà ajustés. Elle convient aux seules modifications de détail.

Si les compléments WFS manquent, `ouvrages.py --fetch` récupère uniquement les quatre couches délimitées. Cette étape utilise Requests. Les utilitaires `plan.py`, `decoupes.py` et `coupe.py` préparent les plans, les vues orientées et les coupes laser. `epreuves.py` se lance dans un processus Blender distinct, en arrière-plan.

```powershell
& "$env:ProgramFiles\Blender Foundation\Blender 5.3\blender.exe" --background --factory-startup --threads 2 --python-exit-code 1 --python "Outils\rhone\epreuves.py" -- gradins bowls perre ensemble cyclable
```



Le contrôle des raccords peut aussi charger les arbres, les trottoirs, les façades, le mobilier et l’Hôtel-Dieu des lots voisins. Les vues sont placées dans `Cache/rhone/epreuves/contexte`. Le décor photogrammétrique extérieur au lot et l’éclairage Unreal sont absents de ces vues.

```powershell
& "$env:ProgramFiles\Blender Foundation\Blender 5.3\blender.exe" --background --factory-startup --threads 2 --python-exit-code 1 --python "Outils\rhone\epreuves.py" -- --contexte riverain gradins hotel belvedere bassin
```

| Épreuve Blender | Vérification |
|---|---|
| [Rive basse et passage inférieur](../Cache/rhone/epreuves/contexte/riverain.png) | Continuité de la piste cyclable et coins des culées |
| [Retour du premier palier](../Cache/rhone/epreuves/contexte/bassin.png) | Continuité du nez de marche au décroché du miroir |
| [Gradins et arbres](../Cache/rhone/epreuves/contexte/gradins.png) | Assises, alignement des troncs, reflets du bassin |
| [Vue vers l’Hôtel-Dieu](../Cache/rhone/epreuves/contexte/hotel.png) | Raccord aval du tablier et du parapet de la rive droite |
| [Escalier côté presqu’île](../Cache/rhone/epreuves/perre.png) | Volées droites, paliers et retour en U |
| [Terrasse sportive](../Cache/rhone/epreuves/bowls.png) | Profils des deux bols et liaison des marches côté piscine |


## Contrôle exhaustif et suite après le gel du 19 décembre 2026

Le fichier `Cache/rhone/comparaison-complete.json` complète le contrôle rapide. La commande `python Outils/rhone/controle_sol.py`, exécutée après la reconstruction, parcourt chaque impact de sol disponible dans la sélection avec les mêmes exclusions spatiales. Sur **1 690 250 impacts**, 1 621 624 correspondent à une surface de sol. L’écart absolu médian est de **4,79 cm**, le 90e centile de 16,80 cm et le 95e centile de 24,23 cm. 6 964 écarts dépassent 50 cm. Cette mesure emploie la même campagne que la reconstruction.

Le fichier `Cache/rhone/comparaison-zones.geojson` localise ces écarts dans 1 098 cellules Lambert-93 de cinq mètres de côté. Sur 993 cellules avec au moins cent mesures comparables, quinze dépassent 25 cm d’écart absolu médian. Priorité au plan incliné d’accostage vers E 843 020 et N 6 519 310, aux fonds et pourtours des bols du skatepark, puis au raccord entre la rampe et les dernières marches au nord. Contrôler à chaque fois les classes des retours laser et la présence d’eau ou de bateaux avant de modifier le modèle.

**Version jouable gelée.** Les 14 maillages de `Cache/rhone/meshes`, les deux masques et les limites hautes restent ceux de la Guillotière. L’extension des berges vers Université et Wilson demeure à l’étude. Aucun maillage ou masque de substitution n’est actif. Les emprises FPC 6 et 1246 restent protégées. Les vues de repérage de `Cache/rhone/extension/diagnostic` sont reproductibles avec `Outils/rhone/diagnostic.py` sur les orthos CC46 existantes. `Outils/rhone/releves_ext.py` prépare les coupes et l’extrait d’altitude supérieur à 175 m des deux dalles sud. Les quatre groupes d’impacts sur les couronnes sont proches de 194,8 m IGN69. Ces cotes ne représentent pas les pointes des mâts.

Les prochaines étapes sont les suivantes.

1. Raccorder le perré ouest à Wilson et le prolonger au sud sur les lignes FPC 152742 et 152668 jusqu’au pont de l’Université. Pour la rive gauche, le raccord sud dépasse la limite du secteur initial d’environ 66 m. Les dalles existantes couvrent cette zone.
2. Restituer la promenade du centre nautique sur la ligne 153135, les soutènements 152265, 152993 et 152285, les plages et les deux bassins. Coordonner les vestiaires et les pylônes avec les lots du bâti. Les [Archives de Lyon](https://www.archives-lyon.fr/pages/piscine_rhone) décrivent quatre pylônes de 30 m portant des couronnes de 12 m. Le [maître d’œuvre de la rénovation](https://soho-archi.com/projet/centre-nautique-tony-bertrand/) décrit les bassins actuels, les plages et les gradins.
3. Garder les nouvelles limites, découpes et géométries dans le dossier d’extension pour les contrôles avec les ponts, le terrain, les arbres et les trottoirs. Le plan du fleuve et son masque indépendant conservent leurs références actuelles. 
