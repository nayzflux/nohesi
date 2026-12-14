# Habillages PCRS, abris et fontaines

Le jeu lit uniquement `src/map/fittings.js`. Les fichiers bruts, les noms de rues des fiches de gestion et les images de calcul restent hors du client. L’extraction du 14 décembre 2026 occupe 151 Mo sur le poste de préparation. La couche livrée occupe 557 544 octets en JavaScript et 389 765 octets en gzip.

## Rejouer le traitement

Lancer depuis la racine sur un dépôt contenant les couches générées. Préparer l’environnement Python et Node du [guide des relevés urbains](urban-surveys.md). Les dépendances directes de cette passe sont Python 3.11, NumPy 2.3.5, pyproj 3.7.2, Shapely 2.1.2, SciPy 1.17.1, Rasterio 1.4.4, osmium 4.4.0, pyshp 3.1.14, requests 2.32.5 et Node 22.16 ou compatible. `.geo/lib` est prioritaire pour Python. Le module du jeu utilise `fflate` du verrou npm du projet.

1. Réutiliser `.geo/lyon.osm.pbf`, `.geo/points.pkl`, `.geo/paths.pkl`, `.geo/tcl-arrets.json`, `.geo/pcrs.npz`, `.geo/inventory/{footprints.json.gz,tap.json,velov.json}` et les rasters 1 m du relief. Les emprises viennent de `scripts/inventory.py --fetch --footprints`. Les rails, talus, murs, arrêts, Vélo’v, rues et bâtiments doivent correspondre à la version à livrer.
2. Choisir un dossier distinct pour chaque millésime des pages WFS. Les valeurs d’environnement ci-dessous correspondent aux chemins par défaut du poste de préparation.
3. Générer les candidats Python puis la couche côté Node. Rejouer les tests avant de reconstruire les paquets du jeu.

```powershell
$env:LYON_LIDAR = 'F:/lyon-lidar'
$env:LYON_FITTINGS = 'F:/lyon-work/fittings'

# Uniquement la première fois. Récupère les pages absentes et affiche les effectifs.
python -B scripts/geo/fittings.py --fetch --census

# Hors ligne. --refresh force la relecture du PBF et des pages brutes locales.
python -B scripts/geo/fittings.py --refresh
node scripts/fittings.mjs --write
python -B test/fittings_test.py
node --test --test-concurrency=1 test/fittings.test.js test/inventory.test.js test/enclosures.test.js
node scripts/fittings-audit.mjs
node scripts/fittings-audit.mjs --seams --borders
```

Sans option, `python -B scripts/geo/fittings.py` réutilise `fitting-osm.json`, `fitting-survey.npz` et `fitting-rectangles.npy` et écrit `candidates.json`. Sans `--write`, Node vérifie la reproductibilité de la couche distribuée. L’audit contrôle les placements avec le terrain du jeu. L’option `--borders` calcule également les découpes fines des trottoirs. L’option `--sample` sélectionne une tuile sur vingt.

Après le build, `node scripts/fittings-audit.mjs --baked` rejoue les placements avec les trottoirs réellement distribués. Sur 2 102 tuiles, les 1 172 fiches retenues donnent 1 083 abris et 89 mâts dans le jeu compilé. Le calcul local de secours conserve aussi les 1 172 emplacements, avec 1 071 abris et 101 mâts. Lorsque l’îlot central d’une chaussée dédoublée se retrouve sous la surface roulante, la recherche essaie en dernier recours l’autre bord de la même chaussée à sens unique. La distance, le niveau et l’espace libre restent contrôlés.

L’option `--seams` limite le contrôle aux tuiles dont un arrêt tombe sur une limite après arrondi au décimètre. La génération recherche alors la tuile d’origine du point OSM avant de mettre à jour l’arrêt. Cette règle évite une perte de correspondance lorsque la tuile du point arrondi, celle du point source et celle du toit ne coïncident pas.

## Producteurs et couverture

Les pages GeoJSON de 10 000 objets maximum proviennent du [WFS de la Métropole de Lyon](https://data.grandlyon.com/geoserver/metropole-de-lyon/ows?service=WFS&request=GetCapabilities). Le programme exige des identifiants `gid` strictement croissants, un nombre total stable et une projection Lambert-93. Les manifestes `*-source.json` donnent les paramètres, dates et SHA-256 des réponses avant compression. L’emprise des deux requêtes PCRS en EPSG:2154 est `836560,6511350,849980,6525240`. La statistique « dans la carte » repose sur le premier sommet ou le point, ramené au repère local de Lyon. Les segments sont ensuite contrôlés individuellement.

| Source et licence | Mesure |
| --- | --- |
| [Habillage Point](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-habillage-point), Licence Ouverte 2.0 | 148 107 dans la requête, 145 846 dans la carte. Tous portent le code 03, seuls 2 968 donnent un Z plausible. |
| [Habillage Lignes](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-habillage-lignes), Licence Ouverte 2.0 | 272 174 dans la requête. Dans la carte, 108 302 lignes de voirie 03, 105 750 de clôture 05 et 30 279 de végétation 06. Les catégories orographiques, hydrographiques, de bâti et indéterminées ne sont pas converties en mobilier. |
| [Mobilier urbain](https://www.data.gouv.fr/datasets/mobilier-urbain-de-la-metropole-de-lyon), Licence Ouverte 2.0 | 2 664 fiches, dont 1 421 abris voyageurs, 8 abris taxis, 536 mobiliers d’information et 8 fiches sans famille sur la carte. |
| [Fontaines ornementales](https://www.data.gouv.fr/datasets/fontaines-ornementales-de-la-metropole-de-lyon), ODbL, © contributeurs OpenStreetMap | 203 fiches, dont 176 sur la carte. Cette publication reprend OSM. Les deux sources partagent une origine. |
| [Fontaines d’eau potable](https://www.data.gouv.fr/datasets/fontaines-deau-potable-de-la-metropole-de-lyon), Licence Ouverte 2.0 | Jeu archivé d’Eau du Grand Lyon. Les 135 points de l’emprise figurent déjà dans les [bornes-fontaines](https://www.data.gouv.fr/datasets/bornes-fontaine-de-la-metropole-de-lyon) diffusées sous ODbL. Aucun doublon ajouté. |

Recoupements sous Licence Ouverte 2.0 de la Métropole de Lyon avec les [limites de voirie](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-limite-de-voirie), les [emprises d’habillage](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-habillage-enveloppe), les [stations Vélo’v](https://www.data.gouv.fr/datasets/stations-velov-de-la-metropole-de-lyon), le [MNS](https://www.data.gouv.fr/datasets/modele-numerique-de-surface-2023-de-la-metropole-de-lyon) et le [MNT](https://www.data.gouv.fr/datasets/modele-numerique-de-terrain-2023-de-la-metropole-de-lyon) 2023. Les [points d’arrêt TCL](https://www.data.gouv.fr/datasets/points-darret-du-reseau-transports-en-commun-lyonnais) de SYTRAL Mobilités sont utilisés pour rapprocher les noms et coordonnées sous Licence Ouverte 2.0. Les arrêts, passages, entrées et points d’intérêt [OpenStreetMap](https://www.openstreetmap.org/copyright) sont diffusés sous ODbL.

## Sélection et interprétation

**Abris et publicité.** Chaque fiche de gestion peut recevoir au plus une emprise rectangulaire et un arrêt OSM. Le rapprochement accepte 2,40 m, ou jusqu’à 11 m avec nom concordant. Pour ajouter un arrêt, il faut une emprise compatible, un nom retrouvé dans le relevé TCL à moins de 12 m et aucun arrêt OSM à moins de 8 m. La sélection comporte 1 172 abris, dont 27 nouvelles positions et 662 avec rectangle mesuré. Les 510 autres reprennent une taille type de 1,35 × 3,58 m. Les 756 mentions OSM sans abri non contredites par le rapprochement donnent un simple poteau. Les 5 abris taxis et 160 panneaux autonomes utilisent un modèle différent. La famille et le centre proviennent du relevé. L’orientation vers la marche d’embarquement, le vitrage, la finition et les affiches sont interprétés. Un rectangle n’indique pas de quel côté s’ouvre un abri.

**Points.** Trois objets alignés à 11 cm près avec des entraxes voisins donnent un axe. Les arceaux demandent 0,56 à 1,26 m d’espacement, un stationnement vélo OSM proche et la place pour un arceau supplémentaire. Les potelets demandent 1,55 à 4,50 m, une limite de voirie ou une ligne 03 parallèle et une marge de 22 cm à 1,85 m du bord d’une chaussée locale. Les stations Vélo’v, potelets existants et abords de passages sont protégés. La nature du mobilier est **inférée**. La couche propose 15 561 potelets et 14 arceaux. Les contacts et casses utilisent les identifiants ordinaires du jeu, y compris au serveur.

**Lignes.** Les lignes 05 et 06 sont simplifiées à 13,5 cm puis divisées en travées d’environ 2,25 à 5 m. Le MNS moins le MNT doit donner une saillie continue sur au moins cinq des six sondes. La hauteur médiane, entre 0,78 et 2,40 m pour une clôture ou 2,80 m pour une haie, est quantifiée au décimètre. La variance, les différences de niveau excessives, les portails, les voies, les quais et les sentiers éliminent les cas douteux. Les murs OSM et PCRS des tuiles voisines sont prioritaires. Le jeu réutilise le contour contrôlé pour le rendu et les collisions, soit 2 679 travées de clôture sur 11,06 km et 6 732 de haie sur 26,70 km. La couleur et les essences de végétaux sont stylisées.

**Eau.** Les 33 nouveaux jets affleurants ne bloquent pas les voitures. La rangée des Terreaux est déjà dessinée depuis la mesure du parvis. Les 50 petits bassins sont solides. Trois ont une emprise OSM mesurée, 47 une dimension type de 1,84 m. Les grandes fontaines complexes, les points imbriqués dans des bassins plus vastes et les groupes ambigus ne reçoivent pas de petit bassin générique. Les statues et jets dédiés des grandes places restent indépendants. La hauteur et la couleur des jets sont artistiques.

Ces nombres décrivent le **fichier de placement**. En jeu, un trottoir trop étroit peut imposer un mât à la place d’un abri. Les objets fixes sont omis lorsque leur emprise réelle est déjà occupée, trop déclive ou au mauvais niveau. Les seuils de rupture et masses sont des paramètres de conduite.
