# Terrain de la métropole de Lyon

[Carte de contrôle du relief](../Cache/terrain/relief.png) · [Index des dalles](../Cache/terrain/index.json) · [Contrôles géométriques](../Cache/terrain/controle.json) · [Secteur de la Guillotière](../Cache/terrain/controle_pilote.json)

Le terrain couvre les **58 communes** de la Métropole, soit **537,455 km²** dans leurs limites 2024. Les dalles entières occupent 661,5 km² en incluant les marges. La surface suit le modèle numérique de terrain et les relevés laser. Les couleurs viennent de prises de vue aériennes géoréférencées.

Les **825 dalles** totalisent 39 074 565 sommets et 75 307 480 triangles avant découpe des voies et des rivières. Le cache du terrain occupe environ 1,80 Go et ses sources additionnelles 3,59 Go. Les relevés du pilote, le MNT et les communes réutilisés depuis les autres lots sont comptés dans leurs propres dossiers.

## Emprise et résolution

Les positions sont absolues en mètres dans le système Lambert-93, EPSG:2154. Le Z est une altitude normale NGF-IGN69. Le maillage s’étend entre 150,24 et 625,05 m. La conversion dans le repère du jeu intervient à l’assemblage.

| Niveau spatial | Dalles | Côté | Pas courant du maillage | Texture |
|---|---:|---:|---:|---:|
| 0, de part et d’autre du pont | 48 | 250 m | 1 m | 2 048² |
| 1, centre élargi | 132 | 500 m | 2 m | 1 024² |
| 2, reste de la métropole | 619 | 1 000 m | 5 m | 2 048² |
| 2, marges de voirie | 26 | 500 m | 5 m | 1 024² |

Les [26 extensions de voirie](../Outils/terrain/extensions_axes.json) assurent la continuité du sol au droit de 10 147 points d’appui routiers en dehors du premier découpage. Le champ `road_margin` vaut `true` sur ces dalles dans l’index. La vérification des 4 726 342 appuis a confirmé leur couverture après extension.

Les niveaux se juxtaposent sans se recouvrir. Chaque limite de dalle porte un sommet par mètre. Les éventails de triangles des dalles moins denses se raccordent aux mêmes coordonnées. La densité spatiale de cette livraison est fixe. Le chargement progressif et le choix d’un maillage lointain en fonction de la caméra relèvent du moteur.

Sur les 30 dalles coupant les [relevés du pilote](releves.md), le sol à 25 cm de `sol_naturel.tif` et les passages inférieurs de `tremies.tif` priment, avec une transition de 24 m vers le MNT. Le niveau d’eau relevé constitue une surface de référence. Le fond réel du Rhône reste inconnu. Les tabliers, chaussées, ouvrages de soutènement et bâtiments disposent de leurs propres géométries. Leur découpe et le traitement des collisions interviennent après ce lot.

## Sources et traitements

- La [Métropole de Lyon, MNT 2023](https://www.data.gouv.fr/datasets/modele-numerique-de-terrain-2023-de-la-metropole-de-lyon) fournit les altitudes à 50 cm issues des retours au sol de Sintégra, avec une acquisition complémentaire en 2024. Le GeoTIFF partagé est lu dans son système natif CC46, EPSG:3946, identifié dans son en-tête. PROJ convertit les coordonnées horizontales de chaque nœud. Les hauteurs ne subissent aucune translation verticale.
- L’[IGN, RGE ALTI® 5 m](https://www.data.gouv.fr/datasets/rge-alti-r), Rhône, livraison du 10 août 2023, complète les lacunes du MNT. Les 53 grilles ASCII retenues sont assemblées dans `Cache/terrain/rge_5m.tif` en préservant les centres de pixels aux multiples de 5 m. Cet appoint renseigne 1 387 985 sommets, dont 291 993 à l’intérieur des communes, notamment dans les monts d’Or. Les sommets de bord sont comptés par dalle.
- L’[orthophotographie 2023 de la Métropole de Lyon](https://www.data.gouv.fr/datasets/orthophotographie-2023-de-la-metropole-de-lyon), Métropole de Lyon / CRAIG, GEOFIT, été 2023 et Mont Verdun en septembre 2024, est livrée dans un fichier de 44,4 Go. Le script extrait par plages HTTP le niveau à 40 cm et ses huit aperçus. Les blocs JPEG et leurs masques restent intacts dans `Donnees/terrain/Ortho2023_CC46_40cm.tif` de 635,28 Mo. Le pilote dispose des [dalles originales à 5 cm](https://www.data.gouv.fr/datasets/dalles-dorthophotographie-2023-de-la-metropole-de-lyon) déjà acquises. La résolution du JPG dans le pilote est d’environ 12,2 cm par texel.
- La [BD ORTHO® de l’IGN](https://www.data.gouv.fr/datasets/bd-ortho-r) complète les seules 137 dalles concernées par les trous de l’orthophoto locale. Le [service WMS Raster](https://cartes.gouv.fr/aide/fr/guides-utilisateur/utiliser-les-services-de-la-geoplateforme/diffusion/wms-raster/) fournit la couche `ORTHOIMAGERY.ORTHOPHOTOS2021-2023` en Lambert-93 à 1 024². Le fondu s’effectue sur 6 m. Les 165 301 276 texels initialement manquants ont tous une source de remplacement.
- L’[IGN, CoSIA 2023](https://www.data.gouv.fr/datasets/cosia), Rhône, livraison du 26 juin 2025, apporte les classes de couverture du sol. Les 14 secteurs GeoPackage sont dans `Donnees/terrain/cosia`. Ce sont des prédictions de couverture susceptibles de confondre certains revêtements. Les [retours LiDAR Grand Lyon](https://www.data.gouv.fr/datasets/nuage-de-points-lidar-2023-de-la-metropole-de-lyon) de végétation basse, classe 3, complètent localement ces indications. Le pilote contient 451 923 de ces retours.
- Les limites sont celles des [communes de la Métropole de Lyon depuis 2024](https://www.data.gouv.fr/datasets/communes-de-la-metropole-de-lyon-a-partir-de-2024). Les sources citées relèvent de la [Licence Ouverte 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/). Conserver le nom du producteur, le produit et le millésime dans les crédits de toute diffusion.

Les images aériennes incluent ombres, véhicules, arbres et toits. Un texel sur une surface masquée depuis le ciel peut donc représenter l’objet qui l’occulte. La précision des détails restaurés au sol dépend des relevés complémentaires et des matières posées par-dessus.

## Intégration dans le jeu

L’identifiant `T_<estSO>_<nordSO>_<côté_m>` encode le coin sud-ouest. L’exemple `T_842750_6519000_250` couvre E 842 750 à 843 000 m et N 6 519 000 à 6 519 250 m. Le dossier de base est `Cache/terrain`.

| Fichier | Contenu |
|---|---|
| `plan.json` | Emprises prévues en ordre de production, secteur du pont en premier. |
| `index.json` | Dalles disponibles dans `tiles`, avec `id`, `bbox` dans l’ordre ouest, sud, est, nord, `lod`, `step_m`, `pixels`, tailles, plage de Z et compteurs de provenance. |
| `meshes/<id>.npz` | `vertices` float64 N×3 E, N, altitude, `faces` int32 M×3 antihoraires vues du dessus, `uv` float32 N×2 depuis le coin nord-ouest, `color` uint8 N×3 blanc, `material` et `role` valant `terrain`, `texture` valant l’identifiant. Les deux dalles adaptatives ajoutent `cell_offsets`. |
| `textures/<id>.jpg` | Couleur sRGB. Les U vont vers l’est et les V vers le sud. Échantillonner en mode Clamp pour éviter de répéter le bord opposé. |
| `masques/<id>.png` | 1 024², RVB linéaire sans sRGB. R herbe, G sol minéral non revêtu, B talus. Les valeurs sont exclusives aux texels, 0 ou 255. Le noir laisse la matière de base. |
| `normales/<id>.npy` | Normales au format int8 N×3 dans les mêmes axes que les sommets. Décoder par `normalize(float3(value) / 127)`. Les directions sont pondérées par angle, communes aux dalles jointives. |
| `masques.json` et `normales.json` | Comptages des matières et empreintes des normales. |
| `empreintes.json` | Empreintes SHA-256 des trois index et des 3 300 fichiers de maillages, couleurs, masques et normales. |
| `ecarts.json` | Positions des contrôles de rééchantillonnage dépassant 1 m et inventaire des arêtes à forte variation sur la grille de base. |

Le canal G emploie les classes CoSIA « zone perméable » et « sol nu ». L’asphalte est exclu. Le canal B signale les pentes supérieures à 0,45 m/m sur terrain minéral ou broussaille, calculées sur un support lissé de 1,25 m. Il ne garantit pas la présence de roche. Les pelouses sont en rouge. Huit dalles, dont quatre en marge de voirie, ne contiennent aucun texel de ces trois matières. Dans les secteurs sans classification CoSIA Rhône, le masque reste noir et la couleur aérienne reste disponible. Dans le pilote, des retours laser voisins de classe 3 associés à une teinte de végétation peuvent aussi retenir l’herbe dans une zone perméable ou de broussaille.

Pour ancrer un objet sur un triangle avant les découpes, utiliser l’interpolation barycentrique de `Terrain`. L’exemple s’exécute depuis la racine du projet dans un processus Python où le module `relief` du réseau n’est pas chargé.

~~~python
import sys
from pathlib import Path
sys.path.insert(0, str(Path("Outils/terrain").resolve()))
from relief import Terrain

surface = Terrain(maxsize=16)
z = surface(842750.0, 6519000.0)
hauteurs = surface([843000.0, 843001.0], [6519000.0, 6518999.0])
~~~

L’API accepte les scalaires et les tableaux NumPy. Elle renvoie NaN hors couverture. `surface.refresh()` relit l’index après une reconstruction. La classe `Survey` de `sources_sol.py` donne accès aux rasters avant triangulation pour un Landscape éventuel. Le niveau inférieur des trémies est déjà appliqué. Les quais verticaux et les ponts nécessitent des objets 3D distincts.

## Contrôles de livraison

- Les 5 274 raccords de 250 m, dont 124 entre niveaux différents, présentent un écart de Z nul aux nœuds. Les normales communes sont égales bit à bit à 1 317 848 positions. L’union des dalles ne laisse aucun mètre carré des communes à découvert.
- La lecture des 825 maillages, JPG et PNG contrôle la topologie, l’orientation, les UV, les tailles et l’exclusivité des canaux des masques. La carte du relief est calculée sur les triangles à 12,5 m de pas, avec un ombrage accentué pour la lecture.
- Dans le pilote, 100 000 centres de cellules classées « sol mesuré » ont été comparés aux hauteurs LiDAR agrégées. L’écart absolu médian est de 1,09 cm. Le 95e centile atteint 6,90 cm et le maximum 4,41 m près des ruptures. Le calcul porte sur les mêmes relevés qui ont servi à construire le terrain.

| Comparaison entre triangle et raster de référence | Points | Médiane absolue | 95e centile | Maximum |
|---|---:|---:|---:|---:|
| Niveau 0 | 18 432 | 0,37 cm | 3,85 cm | 1,63 m |
| Niveau 1 | 50 688 | 1,37 cm | 12,18 cm | 3,65 m |
| Niveau 2 | 192 781 | 3,03 cm | 26,69 cm | 4,28 m |

Ces écarts quantifient le rééchantillonnage. La précision de positionnement réelle dépend également des mesures d’origine, de l’interpolation des zones occultées et du millésime. Les maximums sont ceux de l’échantillon testé.

### Fronts de taille de Couzon

Les dalles `T_841000_6529000_1000` et `T_841000_6530000_1000` recoupent les [anciennes carrières de Couzon-au-Mont-d’Or](https://www.couzonaumontdor.fr/decouvrir/carrieres-et-tunnels/) et la limite d’Albigny-sur-Saône. Là où le relief varie d’au moins 8 m dans un carré de 5 m, le maillage passe localement à 50 cm avec une cellule de garde et une couronne de raccord. Les bords extérieurs restent au pas de 1 m. Les 3 004 carrés affinés ajoutent 306 540 sommets. Les deux plus gros écarts observés au raster dans le contrôle général passent de 20,84 m et 11,49 m à 0,09 m et 1,28 m.

Le [comparatif des variantes](../Cache/terrain/falaises/comparaison.json) utilise aussi deux fenêtres laser ciblées, soit 326 114 points au sol. Des retours dans une même cellule de 25 cm diffèrent jusqu’à 81,6 m en altitude. Une grille donnant un seul Z par position ne peut représenter les surplombs ni les tunnels. Sur ces seuls secteurs abrupts, les écarts verticaux au 95e centile des retours de classe 2 atteignent encore 9,23 m et 33,65 m. Une représentation volumique des parois reste nécessaire pour s’en approcher au niveau du pied de falaise.

## Reprise sur une autre machine

Prévoir Python 3.13, les bibliothèques SIG de [geo-requirements.txt](../Outils/geo-requirements.txt) et la commande `tar` de libarchive avec lecture du format 7-Zip, fournie notamment avec Windows. Les dossiers `Donnees` et `Cache` sont hors Git. Les [empreintes terrain](../Outils/terrain/sources.lock.json) et les [deux dalles laser complémentaires](../Outils/terrain/couzon.lock.json) permettent le contrôle de version. Les octets de réponse du WMS peuvent évoluer côté producteur. Le programme signale tout changement par rapport à la livraison initiale.

Pour une copie des dalles déjà produites, transférer tout le dossier `Cache/terrain`, puis exécuter `produire.py --check` avant tout recalcul. Cette vérification relit les 3 303 fichiers décrits par le manifeste. Le manifeste permet de détecter les altérations durant la copie. Le recalcul ci-dessous le régénère après les contrôles géométriques.

1. Reconstituer les [relevés du pilote](releves.md), les communes de `Donnees/reseau/communes.geojson.gz` et le MNT partagé `Donnees/reseau/MNT2023_Altitude_50cm.tif`. La commande `Outils/reseau/relief.py --fetch` récupère ce dernier.
2. Exécuter depuis la racine du dépôt les commandes utiles ci-dessous. L’option `--fetch` autorise les transferts. Sans elle, les sources sont lues en local. `--force` recalcule aussi les maillages et les masques existants.
3. Rejouer l’assemblage des routes, rivières et autres objets dépendant du terrain après une modification de la géométrie. Pour les normales, les JPG et les PNG, tenir compte des dates de ces fichiers dans la gestion du cache du moteur.

~~~powershell
$geo = ".\.venv\Scripts\python.exe"
if (!(Test-Path -LiteralPath $geo)) {
    $geo = "$HOME\Dev\NoHesi\Outils\geo\Scripts\python.exe"
}

# Six tests synthétiques sans accès aux données
& $geo -B Outils/terrain/test_terrain.py

# Reprise complète avec les deux contrôles LiDAR des falaises
& $geo -B -u Outils/terrain/produire.py --fetch --falaises

# Vérification du cache et des empreintes SHA-256 après transfert
& $geo -B Outils/terrain/produire.py --check

# Contrôle géométrique complet hors ligne
& $geo -B -u Outils/terrain/controler.py --masks
~~~

`produire.py` valide les archives, reprend la hiérarchie des dalles, limite la requête nationale aux trous de l’orthophoto locale, puis calcule les masques, les normales, les contrôles et la carte. Le calcul des contrôles complémentaires sur les falaises est facultatif. Leur maillage à 50 cm reste actif dans toutes les productions.
