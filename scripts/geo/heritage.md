# Inventaire des édifices de Lyon et Villeurbanne

Le fichier `heritage.json.gz` contient **1 705 cibles géoréférencées** au 13 décembre 2026. C’est une base de travail pour le rendu. Un complexe peut avoir plusieurs bâtiments, plusieurs notices peuvent désigner une même façade et certaines protections ne concernent que les intérieurs. Le nombre de cibles diffère donc du nombre d’édifices et du nombre de modèles effectivement produits.

| Territoire | Cibles | Emprises | Points |
| --- | ---: | ---: | ---: |
| Lyon 1 | 103 | 67 | 36 |
| Lyon 2 | 230 | 213 | 17 |
| Lyon 3 | 175 | 161 | 14 |
| Lyon 4 | 85 | 72 | 13 |
| Lyon 5 | 321 | 291 | 30 |
| Lyon 6 | 91 | 84 | 7 |
| Lyon 7 | 210 | 189 | 21 |
| Lyon 8 | 96 | 89 | 7 |
| Lyon 9 | 142 | 136 | 6 |
| Villeurbanne | 252 | 234 | 18 |
| Total | 1 705 | 1 536 | 169 |

## Lecture et contrôle

Le fichier d’inventaire pèse 413 390 octets. Il reste dans les outils hors jeu et ne demande aucun service web à l’exécution. Depuis la racine du dépôt, avec Python 3.11 et Shapely 2.1, le contrôle valide aussi les références, les géométries, les dix territoires et l’intégrité des fiches du PLU-H.

```powershell
python -X utf8 scripts/geo/heritage_sources.py --report
```

Dans un autre script de `scripts/geo` on peut lire les objets directement.

```python
from heritage_sources import inventory

for item in inventory():
    g = item['geometry']
    centre = g.representative_point()
    print(item['id'], item['name'], item['address'], item['type'],
          item['insee'], centre.x, centre.y, item['sources'])
```

- `geometry` est une géométrie Shapely plane en mètres du jeu. L’ordonnée de Shapely est le z du jeu. Les données Lambert-93 sont converties en WGS84 puis dans le même repère que `scripts/lyon_sources.py`. L’origine est à 4,83365° E et 45,7578° N, avec 77 800 m par degré vers l’est et 111 140 m par degré vers le sud. La quantification finale au centimètre n’indique aucune précision de mesure.
- `id` est la référence retenue, `sources` la liste des références rapprochées. Le JSON décompressé fournit aussi `catalogue`, indexé par ces références, afin de conserver les intitulés distincts d’un lieu partagé, par exemple les musées de l’Hôtel-Dieu. `unlocated` contient les notices sans géométrie. `sha256` fournit les empreintes des fichiers bruts.
- 1 426 cibles ont une adresse. Pour 482 d’entre elles, `addressRef` désigne un point d’adressage métropolitain choisi sur l’emprise ou à 35 cm au maximum, le plus proche du centroïde le cas échéant. Une entrée de bâtiment peut desservir plusieurs activités. Les adresses vides restent vides. En l’absence de nom propre, l’intitulé combine typologie et adresse disponible.
- `insee` est le code de l’arrondissement ou de Villeurbanne contenant le point représentatif. Le contrôle utilise les couches `adr_voie_lieu.adrarrond` et `adr_voie_lieu.adrcomgl_2024` de la Métropole. Une emprise qui déborde la limite est conservée entière.

## Sources et couverture

Les comptes ci-dessous sont des références distinctes avant mutualisation des sites. Ils ne s’additionnent pas pour donner le nombre d’édifices. Le jeu de données fusionné est fourni sous [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), avec les attributions suivantes.

- **Métropole de Lyon, PLU-H**, Licence Ouverte 2.0. Les **607** [éléments bâtis patrimoniaux](https://www.data.gouv.fr/datasets/prescriptions-relatives-a-la-qualite-du-cadre-de-vie-element-bati-patrimonial-du-plu-h-de-la-metropole-de-lyon) des dix territoires ont tous une emprise, une adresse et une page de fiche. `plu:69383_1` désigne le champ `uid` de `plu_h_opposable.plupaysag`. Le service cartographique ne donnait qu’un nom pour 607 emprises. Le lecteur rattache les dix fascicules C.3.3 par code INSEE et numéro de fiche, par exemple [Lyon 3, Fort Montluc, p. 4](https://pluh.grandlyon.com/data/communes/LYON3E/pdf/LYON3E-EBP.pdf#page=4). Il décode les anciens glyphes Calibri et le format renouvelé de 2024. Seuls les champs factuels sont conservés.
- **Ministère de la Culture, POP Mérimée**, Licence Ouverte 2.0. Les [immeubles protégés](https://www.data.gouv.fr/datasets/immeubles-proteges-au-titre-des-monuments-historiques-2) donnent 261 références `mh:PA…` localisées sur 263. Le [label Architecture contemporaine remarquable](https://www.data.gouv.fr/datasets/liste-des-edifices-labellises-architecture-contemporaine-remarquable-acr) fournit 23 références `acr:ACR…` sur 23. Le lien de chaque fiche est de la forme [POP / PA00117820](https://pop.culture.gouv.fr/notice/merimee/PA00117820). Le code de la commune de protection est celui du fichier POP. La [tour de guet de Montvert](https://pop.culture.gouv.fr/notice/merimee/PA00117992) reste sans adresse vérifiable. La [chapelle Saint-Alban](https://pop.culture.gouv.fr/notice/merimee/PA69000045) a été démolie en 1971, puis radiée en 2011. Ces deux fiches restent dans le catalogue.
- **Géoportail de l’urbanisme, ministère de la Culture, diffusion IGN**, [servitudes AC1](https://www.geoportail-urbanisme.gouv.fr/infos_sup/?subcategory=sup_sheet). `ac1:` est suivi de l’identifiant `idgen` de `wfs_sup:generateur_sup_s`. Parmi les 260 géométries centrées sur la zone, 231 de 4 ha ou moins ont été retenues. Certains générateurs correspondent en réalité aux abords d’un monument. Le filtre évite les grandes zones à l’échelle de quartiers, sans garantir que les petits polygones représentent la seule toiture. La présence d’une emprise ne prouve pas qu’un bâtiment voisin est protégé.
- **Métropole de Lyon**, Licence Ouverte 2.0 pour les [lieux de culte](https://www.data.gouv.fr/datasets/lieux-de-culte-de-la-metropole-de-lyon) (110), mairies (14), gares ferroviaires (6), gares routières (4), bibliothèques (25) et [points d’adressage sur bâtiments](https://www.data.gouv.fr/datasets/points-dadressage-sur-batiments-de-la-metropole-de-lyon). ODbL pour les [musées](https://www.data.gouv.fr/datasets/musees-de-la-metropole-de-lyon) (40) et [cinémas](https://www.data.gouv.fr/datasets/cinemas-de-la-metropole-de-lyon) (15). Chaque référence est le suffixe de couche après `adr_voie_lieu.adr` suivi du `gid`. `address:` utilise le champ `identifiant`. Les couches d’équipements contiennent aussi des sites à usage culturel, public ou religieux sans label patrimonial.
- **© [contributeurs OpenStreetMap](https://www.openstreetmap.org/copyright)**, ODbL 1.0. Les 1 006 identifiants `osm:node/…`, `osm:way/…` et `osm:relation/…` proviennent de l’extrait local du projet. Les critères incluent les monuments et vestiges identifiés, culte, culture, bâtiments publics, stades, bâtiments dotés de données architecturales, sites nommés documentés par Wikidata ou Wikipédia, ainsi que les édifices nommés d’au moins 32 m ou dix niveaux. Le périmètre UNESCO de plusieurs km² est exclu. Des sites hospitaliers, administratifs et sportifs sont des ensembles de plusieurs constructions.

## Rapprochement et limites

Une référence explicite OSM `ref:mhs` relie l’objet à la notice. Pour des notices sans coordonnées exploitables, cinq rapprochements avec les générateurs AC1 ont été revus à partir du sujet, de la localisation et des dates des arrêtés (site archéologique de Fourvière, réservoir de l’Angélique, vestiges des Macchabées, Visitation de l’Antiquaille, monument de Cusset). Les piles de l’aqueduc du Gier sont plusieurs objets distincts d’un même ouvrage. Sinon le point POP est conservé ou une adresse métropolitaine exacte et unique est recherchée.

La fusion géographique compare les emprises au représentant du groupe. Elle exige au moins 60 % de couverture du grand polygone et 79 % du petit. Deux fiches PLU-H restent distinctes, de même que deux numéros MH différents, même si leurs coordonnées coïncident. Un point peut être associé au plus petit site compatible qui le contient ou qui se situe à 1,5 m au maximum. Les points isolés portant le même nom normalisé sont regroupés à moins de 15 m.

Les objets ne constituent pas une liste exhaustive de la beauté architecturale de la ville. L’inventaire couvre les référentiels et critères précisés, sans inventaire systématique des immeubles ordinaires, des périmètres patrimoniaux d’ensemble ou des descriptions non géolocalisées de l’Inventaire régional. Certains labels concernent des ensembles, un intérieur, une inscription ou un vestige. Les points doivent être contrôlés avant une attribution à un bâtiment précis. Les limites des tuiles jouables et la date du bâti disponible peuvent également exclure des cibles.

## Reconstruction

Depuis la racine du dépôt, il faut Python, Shapely 2.1, NumPy, PyProj, PyMuPDF, Osmium, curl et l’extrait `.geo/lyon.osm.pbf`. Les URL détaillées sont dans `URLS` du script. Le cache est dans `F:/lyon-work/heritage`. Pour une autre racine, définir `LYON_WORK` et, si nécessaire, `LYON_GEO`.

```powershell
python -X utf8 scripts/geo/heritage_sources.py
python -X utf8 scripts/geo/heritage_sources.py --offline
python -X utf8 scripts/geo/heritage_sources.py --report
```

Le premier lancement récupère les sources absentes. Le second reconstruit avec les mêmes entrées sans réseau. Les flux sont évolutifs. Pour actualiser l’inventaire, sélectionner une autre racine de cache et comparer les empreintes et les décomptes. Le fichier livré a été reproduit à l’octet près depuis le cache. Son SHA-256 est `b8ee76f549a55c056d8c51e3eb8a4dccab817967de3e78e9c75b08141cea20d0`.

## Du registre aux volumes affichés

`heritage_match.py` produit le fichier de travail local `.geo/atlas/heritage-match.json`. La carte et son atlas doivent appartenir à la même version. Le script consulte les maillages et les règles de remplacement du jeu par Node.js, puis les emprises locales de l’atlas avec Shapely. Les entrées pickle doivent être produites localement par `atlas.py`. Le jeu n’a besoin d’aucun de ces fichiers de travail dans le navigateur.

```powershell
python -X utf8 scripts/geo/atlas.py --shapes
python -X utf8 scripts/geo/atlas.py --proposals
python -X utf8 scripts/geo/heritage_match.py --fetch-context
python -X utf8 scripts/geo/heritage_match_test.py --atlas
```

Les deux premières commandes sont inutiles si `base.json`, `buildings/*.pkl` et `walls/*.pkl` sont à jour. Pour produire les pans, `atlas.py --proposals` a besoin des relevés locaux `municipal/survey/*.pkl` du pipeline de façades. Node.js doit disposer des dépendances du projet. Le rapprochement complet utilise aussi PyProj. L’option `--fetch-context` complète le cache avec les adresses et la couche PLU-H des périmètres d’intérêt patrimonial `plu_h_opposable.plupatrim` de la Métropole de Lyon (Licence Ouverte 2.0). Ensuite, l’exécution sans option relit les fichiers hors ligne. `--no-context` omet ces vérifications et donne des résultats différents. Les tests sans `--atlas` utilisent seulement des formes synthétiques.

Le tableau JSON suit exactement l’ordre des `id` de l’inventaire. Plusieurs notices peuvent désigner le même bâtiment, notamment dans les îlots anciens.

| Champ | Utilisation |
| --- | --- |
| `models` | Volumes entiers retenus, chacun sous la forme `[tuile, identifiant]`. Les volumes municipaux utilisent l’indice dans la tuile. Les autres utilisent `0x1000000 + footprintKey`. |
| `parts` | Volumes partagés, emprises partielles ou localisation ponctuelle insuffisante pour attribuer la totalité. Ne pas traiter ces volumes en bloc. |
| `walls` | Pour une partie vérifiée, liste de `[tuile, identifiant, [numéros de pans]]` selon les emplacements de l’atlas. Liste vide pour les points ou si le contour ne permet pas de trancher. |
| `dedicated` | Rendu spécifique déjà présent, par exemple `landmark:16`, `campus:11988/10085938`, `station:perrache`, `tower:fourviere`, `pool:rhone`, `square:bellecour`, `lugdunum:theatre` ou `lugdunum:odeon`. Ces références identifient le modèle de remplacement. |
| `relation` | `overlap` par intersection, `complex` pour un ensemble, `contains` pour un point dans le volume, `near` par proximité ou adresse recoupée, `ambiguous` en cas de conflit, `unmatched` sans rapprochement. |
| `basis`, `confidence` | Critère de choix et indice heuristique de 0 à 1. Cet indice sert à ordonner une revue. Il ne mesure aucune probabilité. |
| `coverage`, `distance` | Part de l’emprise couverte par l’union des surfaces retenues ou `null` pour les points. Distance facultative en mètres à la limite du volume, négative à l’intérieur. |
| `members`, `context`, `anchors`, `addressRefs` | Selon la preuve, autres fiches du registre, périmètre PLU-H, nombre de points d’adresse concordants ou identifiants d’accès vérifiés. |

### Précautions d’attribution

Les polygones sont traités avant les points. Les cours restent ouvertes. Les tests comparent à la fois la part du volume dans le site et la part du site couverte par ce volume. Un maillage dédié a priorité sur un ancien socle couvrant le même sol. Les pans partiels mesurent au moins 1,20 m. Au moins 85 % de leur longueur doit être à moins de 32 cm de l’emprise et 30 % de leur bande de 1 m de large doit réellement la recouvrir. Par exemple, les 10 et 14 rue de la Bombarde partagent le volume `[-3002, 41]` et utilisent deux groupes de pans disjoints.

Certaines fiches décrivent le vide d’une cour commune. Dans ce seul cas, le critère `courtyard` exige aussi qu’au moins deux volumes de 4 m ou plus recouvrent chacun au moins 2 m² et ensemble 8 % de la cour. Leurs pans vérifiés doivent border au moins 65 % du périmètre à 1 m près. Le champ `perimeter` indique cette proportion. Seuls les pans retenus peuvent être habillés. La Cour des Voraces en est un exemple.

Un point isolé ne revendique normalement pas de structure distante de plus de 2,50 m. Un numéro ou un nom corroboré peut porter ce seuil à 6 ou 9 m. Les passages d’un axe de rue, les deux candidats trop proches en score et les conflits de références MH empêchent de retenir un voisin par défaut. Les points représentant des vestiges, murs ou ouvrages souterrains ne reçoivent pas l’édifice situé au-dessus.

Les notices contemporaines demandent parfois un examen à l’échelle de l’ensemble. Les [cités de Gerland](https://pop.culture.gouv.fr/notice/merimee/ACR0000142), Tony Garnier et [La Perralière](https://pluh.grandlyon.com/data/communes/VILLEURBANNE/pdf/VILLEURBANNE-PIP.pdf#page=30) utilisent un périmètre homonyme vérifié. Seuls les volumes d’au moins 100 m², hauts d’au moins 12,5 m et inclus à 90 % sont retenus. Ce filtre peut omettre des annexes ou inclure des ajouts récents. Pour la Duchère et les Gratte-Ciel, seuls les membres nommés recoupés par des emprises sont proposés.

Pour l’[externat Sainte-Marie](https://pop.culture.gouv.fr/notice/merimee/ACR0000138), la notice mentionne le 4 montée Saint-Barthélémy et le 28-29 chemin de Montauban. Dans les points d’adresse actuels, le 4 est multiple et le 29 apparaît rue de Montauban. Les identifiants métropolitains 189909 et 19043 confirment la même aile, dans le périmètre de [Sainte-Marie – La Solitude](https://www.openstreetmap.org/way/439626401). Le point POP se trouve à environ 95 m de cette aile. Une attribution partielle est conservée seulement si les deux entrées concordent. Aucune façade n’en est déduite automatiquement.

Le rapprochement localise des volumes susceptibles d’être travaillés. Il ne valide ni le style actuel de chaque façade ni l’étendue juridique de la protection. Les ruines, les sites en plein air et les points incertains restent dans le registre même sans volume retenu.

## Catalogue des interventions sur mesure

`heritage_catalog.py` produit les données de l’atlas à partir de la table des 1 705 fiches, du rapprochement géométrique et du relevé de façades de la version exportée. Il conserve les libellés de `landmark-names.json` et de `campus-names.json`. Les coordonnées des monuments proviennent du milieu des limites de leurs sommets 3D. Les autres repères suivent les coordonnées et plans des modules du jeu. L’arrondissement des fiches reprend leur code INSEE d’origine pour éviter de changer de commune en arrondissant le point à un mètre près.

Le catalogue compte **117 interventions**, dont 72 monuments, 3 gares, 23 réalisations à La Doua, 3 places, 5 jardins et sites de vestiges, le centre nautique du Rhône, la tour métallique et la passerelle des Quatre-Vents, le jardin des Curiosités, le grand théâtre, l’odéon et le musée de Lugdunum, trois équipements sportifs et le château d’eau de Parilly. Deux interventions concernent la même gare de Saint-Paul. `landmark:128` désigne son volume et `station:saint-paul` son fronton et son horloge. Les ensembles universitaires et les ensembles de vestiges comportent souvent plusieurs ouvrages.

- `models` regroupe les marqueurs sous la forme `[x,z,titre,secteur,famille,clé]`. Une clé correspond à une intervention. La halle solaire est ouverte et ne remplace aucun volume au sol.
- `sites` reprend les fiches du registre. La colonne 11 contient les clés des marqueurs du catalogue, la colonne 15 l’identifiant de la fiche. Les indices commencent à zéro. Un point sur une façade dédiée à moins de 2 m du bord exige une confirmation par adresse ou par nom. Cela évite d’attribuer automatiquement le [Théâtre de Lune du passage Mermet](https://www.lyon.fr/lieu/theatre/le-theatre-de-lune) à l’église Saint-Polycarpe.
- `modelSources[clé]` indique le module de rendu, les identifiants géométriques `owners` et les identifiants des fiches associées `sites`. Un volume partagé entre les deux tuiles d’un campus conserve ses identifiants bruts dans le fichier de rapprochement. L’atlas rassemble les ailes sous la même clé, par exemple `campus:cpe`. Les références `external` renvoient à **31 repères OSM** supplémentaires ou de contrôle, tirés du même extrait. L’un d’eux est le [château d’eau de Bron](https://www.openstreetmap.org/way/124814295), situé hors des dix territoires du registre. Les repères externes ne créent pas de nouvelles fiches. © [contributeurs OpenStreetMap](https://www.openstreetmap.org/copyright), ODbL 1.0.
- Les masques de visibilité viennent de `placement.visibleShell`. Les pans masqués sont exclus de la projection des volumes. Les contours des jardins proviennent des plans utilisés par le jeu, ceux du monument de l’île du Souvenir de ses triangles. Pour le musée de Lugdunum et la Cour des Voraces, `intervention` mesure la proportion de l’ajout spécifique située dans la fiche. Elle doit atteindre 85 %. Cette valeur ne remplace pas la couverture par les volumes ordinaires. L’escalier ou les ouvertures de toiture peuvent compléter le travail des façades.

Avec ces modèles, 93 marqueurs ont au moins une fiche associée. Les 24 autres ont un repère OSM vérifié. Au total, 129 fiches ont au moins une intervention sur mesure, 1 481 autres ont un rapprochement sans intervention dédiée, 83 sont sans rapprochement et 12 présentent une ambiguïté. La présence d’un marqueur ne prouve pas que toutes les annexes, façades ou activités d’un site ont été restituées.

### Cibles de la prochaine passe

`priorities` propose 22 fiches réparties sur les dix territoires. Le choix privilégie les silhouettes visibles depuis les voies, les lacunes au voisinage d’un monument, les ensembles reconnaissables et les gares dont les accès restent à vérifier. Il s’agit d’une sélection éditoriale. Toute fiche acquérant une intervention dédiée sort automatiquement de la sélection. Chaque ligne conserve l’identifiant de fiche, l’index dans `sites`, les sources, l’état de traitement et le détail à examiner.

Le niveau 1 regroupe les cibles sans ouverture photographique appliquée sur un volume entier dans la version exportée, y compris les rattachements encore partiels ou inconnus. Le niveau 2 regroupe les cibles où de telles ouvertures existent déjà. Ce classement évolue avec les résultats de l’atlas. Une façade peut conserver un travail procédural ou des pans individuels sans qu’un volume entier ait reçu des ouvertures mesurées.

| Secteur | Interventions à étudier en priorité |
| --- | --- |
| Lyon 1er | Fort Saint-Jean et pente des quais |
| Lyon 2e | Synagogue du quai Tilsitt, musée des Tissus, tour Ycone |
| Lyon 3e | To-Lyon et Silex 2, mémorial de Montluc, pavillons de l’hôpital Édouard-Herriot |
| Lyon 4e | Théâtre de la Croix-Rousse, villa Gillet |
| Lyon 5e | Manécanterie, palais Saint-Jean, externat Sainte-Marie |
| Lyon 6e | Palais de Flore, lycée du Parc |
| Lyon 7e | Gare Jean Macé, cité de Gerland |
| Lyon 8e | Cité des États-Unis, dite cité Tony Garnier |
| Lyon 9e | Gare de Gorge-de-Loup, tour panoramique de la Duchère |
| Villeurbanne | Hôtel de Ville, ensemble des Gratte-Ciel |

Les tests se lancent depuis la racine du dépôt. `--osm` compare les repères extérieurs aux géométries conservées dans le cache du même extrait OSM, avec un écart maximal de 8 m. Sans cette option, aucun fichier OSM de travail n’est nécessaire.

```powershell
python -X utf8 scripts/geo/heritage_match_test.py --atlas
python -X utf8 scripts/geo/heritage_catalog_test.py --atlas --osm
```

Pour afficher les cibles par ordre de priorité et écrire le CSV de l’inventaire, utiliser `python -X utf8 scripts/geo/heritage_catalog.py v5` en remplaçant `v5` par le nom du relevé de façades disponible dans `.geo/atlas/<version>-objects.pkl`.
