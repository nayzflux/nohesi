# Régénérer les relevés urbains de Lyon

Les couches livrées sont dans `src/map/`. Le jeu et `npm run build` les lisent sans télécharger les sources. Ce guide sert à reconstruire ces couches sur le poste de préparation. Partir d’un dépôt avec ses fichiers générés, car les outils Node importent aussi les modules du jeu. Travailler depuis la racine et conserver ensemble les fichiers d’un même millésime.

Les [crédits cartographiques](../../public/licences/lyon.txt) donnent les producteurs, licences et liens de chaque jeu. Les [façades](facades.md) suivent une chaîne séparée. Les tuiles urbaines font 240 m de côté. Le repère du jeu va vers l’est en X et vers le sud en Z depuis 4,83365° E, 45,7578° N. Les altitudes sont en mètres NGF-IGN69. Les extractions PCRS utilisent Lambert-93 (EPSG:2154), les orthophotos CC46 (EPSG:3946). Une coordonnée stockée au centimètre ne garantit pas cette précision sur le terrain.

## 1. Préparer le poste et les caches

Commandes PowerShell 7 sur Windows, avec `curl.exe`, 7-Zip sous `Program Files`, Node 22.16.0, npm 11.6.2 et Python 3.11.5 64 bits. `npm ci` utilise `package-lock.json`. Les scripts npm appellent `python` dans le PATH. Les commandes suivantes séparent OpenCV 4.12, qui exige NumPy < 2.3, des outils géographiques. Les versions indiquées concernent les dépendances directes. Les bibliothèques chargées depuis `.geo/lib` ou `F:/lyon-work/ortho/lib` ont priorité sur celles des environnements. Vérifier ces répertoires lors d’une reprise sur une ancienne installation.

```powershell
npm ci
$env:LYON_LIDAR = 'F:/lyon-lidar'
$env:LYON_WFS = 'F:/lyon-work/wfs'
$env:LYON_STREET_CACHE = 'F:/lyon-work/streets'
python -m venv .geo/urban-env
python -m venv .geo/photo-env
& ./.geo/urban-env/Scripts/Activate.ps1
python -m pip install numpy==2.3.5 scipy==1.17.1 shapely==2.1.2 pyproj==3.7.2 rasterio==1.4.4 osmium==4.4.0 pyshp==3.1.14 osqp==1.0.5 laspy==2.7.0 lazrs==0.9.0
$photo = '.geo/photo-env/Scripts/python.exe'
& $photo -m pip install numpy==2.2.6 opencv-python-headless==4.12.0.88 pyproj==3.7.2 requests==2.32.5
```

- `.geo/` reçoit les données intermédiaires locales, dont les rapports, profils et tableaux NumPy. `LYON_WFS` ne déplace que les pages brutes du PCRS, des arbres PCRS et des ruptures de pente. Sa valeur par défaut est `.geo/wfs`. Garder la même valeur à chaque exécution, ou pointer vers le cache déjà présent. Certains anciens fichiers se trouvent directement dans `.geo/`.
- `LYON_LIDAR` contient les rasters et le nuage partagé. Réutiliser le dossier existant. `LYON_STREET_CACHE` permet de déplacer le cache `.geo/streets`, indexé par empreinte des sources de géométrie.
- `ortho.py` et `night-survey.py` utilisent directement `F:/lyon-work/ortho` et `F:/lyon-work/night`. Les variables précédentes ne changent pas ces deux chemins.
- Les commandes de génération remplacent les couches de sortie. Garder une copie des sources et des manifestes avant de renouveler un cache. Les services WFS évoluent. Un nouveau téléchargement peut produire un résultat différent même avec le même code.

## 2. Obtenir le socle

Si les données routières et les tuiles versionnées conviennent, conserver `streets.js`, `decks.js`, `tiles.js` et `models.js`. Pour les étapes suivantes il faut tout de même les extractions OSM, les modèles numériques, les dalles laser réduites et le sol à 2 m. Si ces intermédiaires sont présents et cohérents, passer directement à la section 3.

```powershell
pwsh -File scripts/fetch-lyon.ps1
python scripts/lyon_sources.py
python scripts/lyon_sources.py ign
python scripts/geo/fetch_dem.py
```

`fetch-lyon.ps1` réutilise les fichiers présents. Il récupère l’extrait BBBike de Lyon, les arbres d’alignement, l’inventaire [Chaussées et trottoirs](https://www.data.gouv.fr/datasets/chaussees-et-trottoirs-de-la-metropole-de-lyon), les points d’arrêt TCL et les archives IGN du Rhône. `lyon_sources.py` produit `points.pkl`, `paths.pkl`, `areas.pkl`, `buildings.pkl` et `trees.pkl`. L’option `ign` produit `TRONCON_DE_ROUTE.pkl` et `BATIMENT.pkl`. Les indices d’équipement et des chemins dépendent de l’ordre des tuiles sources. Conserver l’extrait OSM utilisé pour le socle ou régénérer le socle si cet extrait change.

`fetch_dem.py` moyenne les pixels de 50 cm du CRAIG pour produire `mnt_1m.tif` et `mns_1m.tif`. Les deux fichiers doivent partager leur emprise et leur projection. Le premier décrit le sol, le second inclut les bâtiments et la végétation.

Pour réduire le [LiDAR 2023](https://www.data.gouv.fr/datasets/nuage-de-points-lidar-2023-de-la-metropole-de-lyon), choisir une des commandes suivantes. L’acquisition initiale peut représenter plusieurs dizaines de Go. Le script sélectionne les dalles de 500 m touchées par les sommets routiers IGN et vérifie leurs unités et leurs bornes. Il attend les fichiers Lambert-93 du dossier CRAIG `02_Semis_classe/global_2023`.

```powershell
# Premier passage ou complément de dalles manquantes
python scripts/lyon_survey.py
# Variante locale avec index et fichiers déjà présents
python scripts/lyon_survey.py --offline
```

Les LAZ restent sous `LYON_LIDAR/global_2023`. Les couches sol, retours non classés, bâti, végétation et eau restent séparées sous `LYON_LIDAR/survey-1m/*.npz`. **Hors ligne**, le script exige l’index CRAIG local `.geo/lidar-index.xml` et ne contacte jamais le serveur. Il réutilise les NPZ déjà calculés, réduit les LAZ disponibles et signale le nombre et les identifiants des dalles sans aucun des deux fichiers. Si toutes les dalles sélectionnées manquent, il échoue. En cas de couverture partielle, compléter le cache avant la génération définitive. `--limit` sert aux essais.

### Si les axes ou l’extrait OSM changent

```powershell
python scripts/pack-lyon.py roads
pwsh -File scripts/lyon-models.ps1
python scripts/lyon_models.py
python scripts/pack-lyon.py
```

La première commande recalcule les voies et les niveaux des tabliers, avec `.geo/decks-fit.json` pour contrôle. Les deux suivantes préparent `.geo/models.pkl` depuis les 3D Tiles du LIRIS et sont inutiles si ce cache est à jour. La dernière reconstruit notamment `tiles.js`, `models.js`, `tram.js` et `water.js`. Régénérer les autres couches qui référencent ces bâtiments et ces chemins si leurs identifiants ou contours ont changé. Pour une simple actualisation de relevés urbains, conserver les tuiles existantes.

## 3. Télécharger les relevés publics

```powershell
python scripts/fetch-breaklines.py
npm run fetch:pcrs
python scripts/fetch-pcrs.py --walls
python scripts/fetch-pcrs.py --piers
python scripts/fetch-pcrs.py --quays
python scripts/fetch-pcrs.py --stairs
python scripts/fetch-pcrs.py --rails
python scripts/fetch-pcrs.py --platforms
python scripts/tree-fetch.py
```

`npm run fetch:pcrs` exécute `python scripts/fetch-pcrs.py` puis `python scripts/fetch-pcrs.py --facades`. Chaque invocation Python accepte `--offline` pour reconstruire les tableaux depuis les pages locales ou `--refresh` pour renouveler la couche. Les pages sont ordonnées par identifiant sur l’emprise Lambert-93 `836560,6511350,849980,6525240`. Les rapports `.geo/breaklines-report.json` et `.geo/pcrs*-report.json` conservent les URL, dates des pages et empreintes SHA-256. Vérifier les effectifs et les altitudes disponibles avant de poursuivre.

| Relevé | Cache dans `.geo/` | Donnée exploitée |
| --- | --- | --- |
| [Ruptures de pente 3D](https://www.data.gouv.fr/datasets/lignes-de-rupture-de-pente-3d-de-la-metropole-de-lyon) | `breaklines.npz` | Lignes 3D et catégories du fond de plan communautaire |
| [Limites de voirie](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-limite-de-voirie), [façades](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-facade) | `pcrs.npz`, `pcrs-facades.npz` | Fils d’eau, séparations ou changements de revêtement, pieds de murs |
| Murs, piles de pont, quais fluvio-maritimes | `pcrs-walls.npz`, `pcrs-piers.npz`, `pcrs-quays.npz` | Type de mur, anneaux de pile et bords de quai |
| Marches, rails et quais ferroviaires | `pcrs-stairs.npz`, `pcrs-rails.npz`, `pcrs-platforms.npz` | Catégorie de marche, lignes de rail et bords d’embarquement |
| Arbres | `pcrs-trees.npz` | Axes des troncs, dates et références de levé |

Les lignes sont séparées par `offsets`, les polygones de piles par `polygon_offsets`. Un Z nul indique une cote absente. La position horizontale peut rester utile, mais elle ne permet pas de choisir un niveau à un croisement.

## 4. Calculer le relief, les largeurs et les ouvrages

```powershell
python scripts/lyon_refine.py
python scripts/lyon_breaklines.py
python scripts/lyon_quays.py
python scripts/lyon_piers.py
node scripts/fit-streets.mjs --write
npm run generate:kerbs
python scripts/lyon_pavement.py --breaklines
python scripts/lyon_enclosures.py
python scripts/station-platforms.py
python scripts/lyon_steps.py
python scripts/lyon_tracks.py
node scripts/path-decks.mjs
npm run generate:banks
python scripts/lyon_walls.py
node scripts/survey-walls.mjs
```

**Relief et berges.** `lyon_refine.py` construit `.geo/ground-2m.npy` en combinant le MNT, le RGE ALTI et les retours sol cohérents de classe 2. Il encode les écarts aux tuiles dans `relief.js`. Si le MNT ou le laser change, mettre de côté les anciens caches `terrain-shared.npy`, `survey-accepted.npy` et `ground-2m.npy` avant de recalculer le socle. Le script réutilise la grille à 2 m si elle existe. Si les fichiers IGN ASC changent, renouveler aussi leurs copies NPY.

`breaklines.js` retient les intersections de lignes compatibles avec les arêtes de la grille, notamment pour les talus, murs et fossés. Les lignes de routes et de tunnels restent exclues du relief libre. `quays.js` rapproche la rive OSM, les ruptures du bord de l’eau et le [quai PCRS](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-quai-fluvio-maritime). La cote d’eau ne donne pas celle du sommet du quai. Si le PCRS n’apporte pas de hauteur cohérente, le générateur estime le replat depuis le terrain. `piers.js` conserve les empreintes simples des piles et estime leur pied lorsque les cotes manquent. La hauteur dépend du tablier associé.

**Chaussées et trottoirs.** `fit-streets.mjs` limite d’abord la largeur contre les bâtiments. `npm run generate:kerbs` enchaîne `node scripts/road-section.mjs --kerbs`, `python scripts/lyon_kerbs.py` puis `node scripts/fit-margins.mjs`. La première commande écrit `.geo/pcrs-roads.f64`, avant l’ajustement des bordures. La deuxième sonde trois normales par section éligible. Deux bords concordants permettent de modifier la demi-largeur de chaussée. Le générateur ajuste chaque trottoir indépendamment, parfois jusqu’au pied de façade. Il conserve le profil antérieur en cas de doute, notamment pour les ponts et tunnels. La dernière commande réduit progressivement les marges en conflit. Sorties dans `clearances.js`, `kerbs.js` et `margins.js`. Le contrôle facultatif `lyon_pavement.py --breaklines` compare les profils aux relevés routiers 3D et écrit `.geo/portal-observations.{json,npz}` sans modifier les tunnels.

**Chemins et transports.** `lyon_enclosures.py` met à jour les clôtures OSM. `station-platforms.py` rapproche les quais et arrêts OSM dans `platforms.js`. `lyon_steps.py` n’utilise que les contours de voirie de catégorie 03 pour les escaliers et rampes existants. Une paire de bords peut donner une largeur et deux altitudes sans donner chaque marche. `lyon_tracks.py` ajuste les axes du tram en plan si deux rails de même direction ont un écartement compatible avec 1,435 m. Il associe les quais aux arrêts connus, préserve les extrémités et évite les tabliers déjà profilés. `step-survey.js` et `track-survey.js` référencent les chemins par tuile, indice et extrémités. `path-decks.mjs` recalcule les raccords verticaux partagés dans `path-decks.js`.

**Murs.** `npm run generate:banks` enchaîne `node scripts/bank-probes.mjs --probes`, `python scripts/bank_survey.py` et `node scripts/banks.mjs`. Les coupes transversales et les niveaux des routes voisines permettent d’estimer les soutènements routiers dans `banks.js`. Le cache `.geo/bank-levels.bin` dépend des sondes `bank-probes.f32`.

`lyon_walls.py` lit les [murs PCRS](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-mur), les axes avant ajustement, le relief, le LiDAR et les ruptures de type MUR. Il exclut les entrées, chemins, bâtiments et doublons OSM. Les deux côtés sont sondés séparément. La hauteur de soutènement est déduite des niveaux adjacents. Les clôtures et murs isolés utilisent des hauteurs types. `survey-walls.mjs` découpe les propositions `.geo/survey-walls.f32` contre les volumes routiers du bon étage, écarte les doublons avec `banks.js` et produit `survey-walls.js`. Le script relit les maillages déjà calculés pour cette version s’ils existent et les recalcule au besoin.

## 5. Placer les équipements, le mobilier et les arbres

```powershell
python scripts/equipment.py
node scripts/equipment.mjs --write
python scripts/bench-bearings.py
python scripts/inventory.py --fetch --footprints
python scripts/tree-survey.py
python scripts/inventory-velov.py --fetch
node scripts/inventory-velov.mjs
```

- **Équipements.** `equipment.py` récupère deux sous-ensembles PCRS, Affleurant Point et Affleurant Enveloppe. Les pages, manifestes et tableaux `point.f64` et `enveloppe.f64` restent dans `.geo/equipment/`. Utiliser `--offline` pour refuser les téléchargements, `--layer point` ou `--layer enveloppe` pour ne traiter qu’une source. Le script réutilise les pages existantes. Pour une actualisation, conserver l’ancien dossier à part. La commande Node sans `--write` produit le rapport seul. Les grilles et regards sont ajustés à la chaussée ou au trottoir sur leurs quatre coins. Les réseaux et la forme guident le choix des modèles de poteaux, lampes et bornes incendie. Un support électrique ne prouve pas à lui seul la présence d’un luminaire.
- **Inventaires.** `inventory.py --fetch` récupère les bancs, bornes-fontaines, corbeilles, toilettes autonomes et conteneurs. `--footprints` récupère en plus l’habillage PCRS de catégorie 03. Le script assemble ensuite `inventory.js` à partir des JSON et de `footprints.json.gz` dans `.geo/inventory/` et de `.geo/points.pkl`. Sans option, il réutilise ces fichiers. Il rapproche les objets typés et les emprises compatibles avant de déduire une taille ou un axe. Une emprise rectangulaire laisse une ambiguïté de 180°. `benches.js` conserve les orientations explicites OSM. Le jeu estime le sens manquant.
- **Arbres.** `tree-survey.py` compare `pcrs-trees.npz` aux arbres des tuiles, dont les [arbres d’alignement](https://www.data.gouv.fr/datasets/arbres-dalignement-de-la-metropole-de-lyon). La différence MNS − MNT et seize rayons estiment hauteur et diamètre de couronne. Une correspondance proche peut compléter les dimensions d’un arbre OSM sans le déplacer. Le script appelle lui-même `tree-survey.mjs` sur `.geo/tree-survey.json`. Cette étape vérifie notamment voies, eau, bâtiments, mobilier et doublons entre tuiles. Elle limite les ajouts à 48 arbres par tuile, pour un maximum de 220 arbres et échantillons boisés lors des ajouts.
- **Vélo’v.** `inventory-velov.py` s’appuie sur les [stations ouvertes et montées](https://www.data.gouv.fr/datasets/stations-velov-de-la-metropole-de-lyon), leurs capacités et les emprises déjà téléchargées. Sans `--fetch` il relit `.geo/inventory/velov.json`. La passe Node convertit `velov-input.json` en `inventory-velov.js` en testant la place disponible. Le nombre de vélos affichés est simulé.

La fusion à la lecture suit l’ordre `equipmentPoints` → `inventoryPoints` → `treePoints`. Les supports de feux restent liés aux indices d’origine. Après un changement des points OSM ou des largeurs, relancer les étapes de placement dans cet ordre.

## 6. Relever les passages piétons, STOP et éclairages

```powershell
node scripts/ortho-roads.mjs
& $photo scripts/ortho.py --fetch --extract
node scripts/ortho-pack.mjs
python scripts/night-survey.py --fetch
```

**Marquages.** Le masque des chaussées exposées va dans `.geo/ortho-roads.bin`. `ortho.py` lit par plages HTTP l’aperçu à 10 cm de l’[orthophoto 2023 à 5 cm](https://www.data.gouv.fr/datasets/orthophotographie-2023-de-la-metropole-de-lyon). Les blocs locaux sont limités à 19,9 Go. Le script vérifie l’ETag et la taille sur le serveur. `--fetch --rows 2` permet de tester la lecture sans extraction. Rejouer `--extract` seul si le cache est complet. `ortho-pack.mjs` regroupe les bandes de `.geo/ortho-bands.bin` et refuse les configurations incompatibles avec les voies et les niveaux visibles. `ortho.js` contient des dimensions et positions quantifiées. Les passages OSM restent disponibles sous les arbres ou en cas d’ambiguïté.

**STOP et feux.** La détection d’une barre de STOP exige un point OSM `stop` sans nom et un seul marquage compatible. Elle ajuste la peinture. Les règles de conduite sont attachées aux approches par `src/signals.js` à partir des nœuds OSM et des panneaux AB4 et AB3a. Le positionnement des feux peut être affiné par un support PCRS compatible. Le générateur peut déplacer ce support vers le trottoir de 1,2 m au maximum. Il ne crée pas de règle à partir d’un support isolé. Le cycle simulé de 40 s comprend deux phases de 15 s de vert, 3 s d’orange et 2 s de dégagement. La position des feux n’indique ni leurs horaires réels ni les mouvements autorisés.

**Nuit.** `night-survey.py` lance `night-lamps.mjs` après le placement du mobilier. Celui-ci réutilise les bordures en cache quand elles sont disponibles et la fonction `fixtures` du jeu. Le repère de chaque lecture est la tête du lampadaire après les ajustements de pose, y compris les ajouts PCRS et les crosses des voies rapides. Les appareils écartés pour manque de place disparaissent aussi du relevé. Les échantillons portent sur la chaussée voisine au même niveau.

Le calcul compare deux prises de vue à 25 cm, en [début](https://www.data.gouv.fr/datasets/orthophoto-nocturne-2023-debut-de-nuit-de-la-metropole-de-lyon) et [milieu de nuit](https://www.data.gouv.fr/datasets/orthophoto-nocturne-2023-milieu-de-nuit-de-la-metropole-de-lyon). Les TIFF `night1.tif` et `night2.tif` sont contrôlés par SHA-256. Sans `--fetch` ils doivent être présents. Après un changement des implantations, du matériel, du relief ou des rues, relancer `python scripts/night-survey.py` sans `--cached`. Cette option réutilise aveuglément `.geo/night-readings.npz`. `night-survey.js` code six teintes et neuf intensités relatives. La mesure concerne la lumière reçue au sol, sans étalonnage en lux ni en kelvins.

Le relevé de décembre 2026 compte 52 729 lampes posées, dont 40 803 avec référence PCRS et 1 796 crosses de voies rapides. Les deux vols concordent sur 16 794 observations retenues, contre 5 671 avec les seuls points sources et les anciennes crosses. Le bloc Base64 passe à 77 136 octets, soit 4,59 octets par observation. Pour conserver cette couverture, le test limite la couche à 85 000 octets au total et à 5,25 octets par observation en moyenne.

## 7. Contrôler les sorties

```powershell
python test/fetch_pcrs_test.py
python test/lyon_survey_test.py
python test/kerbs_test.py
python test/portal_observations_test.py
node --test test/breaklines.test.js test/quays.test.js test/survey-walls.test.js test/path-survey.test.js test/equipment.test.js test/inventory.test.js test/tree-survey.test.js test/ortho.test.js test/night-survey.test.js test/traffic-rules.test.js
node scripts/check-signals.mjs
node scripts/check-stops.mjs
node scripts/inventory-audit.mjs
npm run check:map
npm run check:paths
npm run check:underpasses
npm run build
node scripts/check-breaklines.mjs --publish
```

`check-signals.mjs --missing` liste les points de circulation non rattachés. `check-stops.mjs` concerne les **arrêts de transport public**. Il compare facultativement `.geo/tcl-arrets.json` aux implantations OSM et consigne les écarts dans `.tests/city/stops.json`. Une position d’arrêt sur la voie peut être distincte du point d’embarquement.

Comparer les résultats aux rapports du même jeu de sources avant publication.

| Rapport sous `.geo/` | Points à examiner |
| --- | --- |
| `kerbs-report.json`, `decks-fit.json` | Sections éligibles, cotes disponibles, côtés ajustés, écarts de niveau |
| `terrain-breaks.json`, `terrain-breaks-audit.json` | Observations retenues puis continuité des arêtes du maillage livré |
| `banks-report.json`, `survey-walls.json`, `survey-panels.json` | Couverture laser, propositions, doublons et panneaux conservés |
| `equipment/report.json` | Supports appariés ou décalés, ajouts et rejets |
| `street-audit.json` | Intersections avec les gabarits routiers sur les maillages compilés |

Le contrôle des ruptures accepte aussi `--source` avant compilation. `npm run check:streets -- --force` relit le cache courant sans réutiliser le résultat de validation. Ces vérifications contrôlent la cohérence géométrique du jeu. Elles ne prouvent ni l’exhaustivité des relevés ni la conformité actuelle des rues.
