# Réseau de conduite de la Métropole de Lyon

Version du 19 décembre 2026. **69 767 axes, 57 766 nœuds et 1 194 086 points en trois dimensions.** Ce référentiel sert à la simulation routière du jeu. Les interdictions locales, les chantiers et les hauteurs libres restent à vérifier avant toute utilisation réelle.

## Utilisation

Le fichier du moteur est [Cache/reseau/reseau.json](../Cache/reseau/reseau.json). Il contient 63 311 804 octets. L’empreinte SHA‑256 de la livraison est `59aec97a017528d793d39854f25da1531c8ef36bc33de30de3c6ebbb0bdc498b`.

Les points sont fournis en mètres absolus sous la forme `[E, N, H]`. E et N suivent le système RGF93 / Lambert‑93, EPSG:2154. H est l’altitude normale NGF‑IGN69. Un importeur Unreal peut soustraire l’origine locale en double précision, appliquer la convention d’axes du monde, puis convertir en centimètres. La projection et les altitudes restent indépendantes de la machine.

Le champ `roads` est une liste de tronçons. Chaque entrée donne les attributs suivants.

| Champs | Signification et précautions |
| --- | --- |
| `id`, `name`, `kind` | Identifiant stable de la BD TOPO IGN, nom et nature. Les 11 093 axes sans toponyme ou numéro exploitable conservent une chaîne vide. |
| `from`, `to`, `points` | Identifiants numériques des nœuds aux extrémités, puis géométrie orientée. Tous les tronçons incidents partagent exactement le même triplet à un nœud. Les identifiants numériques appartiennent à cette extraction. Pour les mises à jour, privilégier la clé IGN. |
| `oneway` | Lorsqu’il vaut vrai, aller du premier au dernier point. Les 7 162 sens inverses du WFS ont déjà été retournés. Une voie à double sens autorise aussi la lecture inverse. |
| `width`, `width_source`, `lanes` | Largeur du ruban de circulation en mètres et méthode de choix. Le nombre de voies peut être absent. Le ruban peut comprendre une voie de bus. Les trottoirs sont traités à part. |
| `level`, `bridge`, `tunnel` | Position relative au sol selon l’IGN. Une valeur positive identifie un passage supérieur, une valeur négative un passage inférieur. Cette indication est locale. Conserver les altitudes et les nœuds pour établir les connexions. |
| `estimated_z`, `z_review`, `clearance_adjusted` | Indicateurs de prudence pour les profils interpolés ou sensiblement modifiés. Toute cote résulte d’un traitement. Une valeur fausse ne garantit aucune précision centimétrique. |
| `importance`, `surface`, `number`, `pvo` | Classe de l’axe IGN, matériau disponible, numéro de route et identifiant de section de voirie métropolitaine lorsqu’il existe. |
| `speed_kmh`, `direction_conflict`, `bus_direction` | Limitation déclarée pour la section PVO rapprochée, désaccord de sens et sens de la voie de bus dans l’ordre exporté. Les valeurs de bus possibles sont `forward`, `backward` et `both`. |
| `toll`, `private`, `closure`, `ztl`, `zfe` | Péage, statut privé IGN, fermeture saisonnière et indices réglementaires issus des sources. Les données manquantes et l’évolution des règles limitent leur usage. |
| `width_limit_m`, `height_limit_m` | Restrictions annoncées par l’IGN. Les valeurs peuvent être absentes. |
| `main`, `returnable` | Appartenance du tronçon à la composante principale du graphe général, sans tenir compte des sens pour `main` et avec retour possible pour `returnable`. Le routeur impose ensuite ses filtres et les manœuvres interdites. |
| `fictive`, `ford`, `external` | Liaison topologique IGN, gué ou radier, ou liaison extérieure requise pour relier deux parties du réseau. Les liaisons fictives peuvent demander une modélisation particulière, notamment aux péages. |

Les attributs facultatifs sont omis en l’absence de renseignement ou d’alerte. Un croisement dessiné en plan ne crée jamais de nœud à lui seul. La rue Servient et l’axe `TRONROUT0000002330831949` se croisent avec le même niveau relatif négatif et des altitudes différentes.

## Mesures et contrôles

| Indicateur | Valeur |
| --- | ---: |
| Emprise de 58 communes du Grand Lyon | 537,4555 km² |
| Tronçons IGN rencontrant la Métropole, toutes natures confondues | 96 634 |
| Axes en service, accès VL déclaré libre ou à péage | 69 537 |
| Liaisons routières extérieures ajoutées, toutes issues de la BD TOPO | 230 |
| Longueur strictement découpée aux communes | 5 683,873 km |
| Dont axes hors chemins et routes empierrées | 4 956,138 km |
| Longueur des tronçons entiers avec extrémités et raccords | 5 784,350 km |
| Composante principale, pourcentage du linéaire complet | 97,854 % |
| Noyau orienté avec retour possible, pourcentage du linéaire complet | 96,284 % |
| Arcs orientés, dont des alternatives parallèles | 116 948 |
| Tronçons à sens unique | 22 586 |
| Passages supérieurs et inférieurs, comptés par tronçon | 887 et 114 |
| Croisements sans nœud contrôlés | 1 117 |
| Croisements de niveaux distincts avec ordre vertical inversé | 0 |
| Ruptures de coordonnées aux nœuds | 0 |
| Trajets vérifiés entre deux communes distinctes | 3 306 sur 3 306 |

Ce métrage mesure les axes, y compris les chaussées séparées. Il diffère du linéaire administratif d’une voirie. Les 230 liaisons extérieures ajoutent 24,931 km au graphe, notamment pour Grigny-sur-Rhône, Givors et les échangeurs du nord. La restauration de la grille décimétrique IGN après transformation du WFS déplace de 3,1 cm la longueur d’un tronçon très proche de la frontière. Les mesures par commune peuvent aussi compter une même chaussée en limite commune.

Les 1 013 axes hors composante principale sont conservés avec leur géométrie. Ils comprennent 486 chemins, 199 routes empierrées, 309 routes à une chaussée et 19 tronçons de rond-point. Il s’agit notamment de voies dont les accès adjacents sont restreints ou situés au-delà de l’emprise disponible. Aucun raccord en ligne droite n’a été inventé pour les réunir.

Les essais entre communes utilisent un nœud routable proche du centre géométrique de chaque commune et testent les deux directions entre chaque paire. Ils contrôlent la connexité générale. Chaque rue, rampe de sortie et manœuvre devra encore être comparée aux relevés locaux. Deux exemples traversent la rue de la Barre et le pont de la Guillotière en sens opposés.

- [Bellecour vers Gambetta](../Cache/reseau/trajet-bellecour-gambetta.json) parcourt 1 676,395 m en 36 tronçons.
- [Gambetta vers Bellecour](../Cache/reseau/trajet-gambetta-bellecour.json) parcourt 1 358,148 m en 30 tronçons.

## Traitements et limites

### Couverture, largeur et circulation

L’acquisition WFS couvre 64 dalles complètes après subdivision des réponses tronquées. Les clés IGN permettent de dédoublonner les 141 235 réponses brutes. Les tests comparent tous les identifiants et les 392 155 sommets originaux avec les sources. Les tronçons classés physiquement impossibles pour les VL, restreints aux ayants droit ou hors service sont écartés. Les axes déclarés privés mais d’accès libre sont signalés et filtrés lors du calcul de parcours.

Le rapprochement de 37 569 sections PVO avec les axes IGN tient compte de l’orientation, de la longueur commune projetée, des toponymes et de la proximité de trois points de chaque axe. Les correspondances ambiguës à une intersection sont écartées. On obtient 51 455 appariements, avec une distance médiane pondérée de 0,567 m et un 95e centile de 2,491 m. Ce sont des indicateurs de rapprochement entre deux référentiels.

| Provenance de la largeur | Axes |
| --- | ---: |
| Largeur circulée PVO | 34 806 |
| Largeur de chaussée PVO | 182 |
| Largeur IGN cohérente avec la classe et le nombre de voies | 28 864 |
| Estimation par nombre de voies | 881 |
| Estimation par classe | 5 034 |

À défaut de largeur plausible, une voie courante est estimée à 3,10 m, une bretelle à 3,25 m et une voie autoroutière à 3,50 m. Un chemin est estimé à 3 m et une route empierrée à 3,50 m. Ces choix sont explicites dans `exporter.py`. Les rubans ne décrivent ni les dévers ni les polygones de carrefour.

Le sens VL IGN est conservé. Pour 4 732 tronçons, il diffère de la section PVO rapprochée. Les limitations PVO ont été reprises sur 46 720 tronçons lorsque le sens concorde. Le routeur applique 374 transitions interdites provenant de 518 objets IGN du secteur élargi. Une fiche décrit deux branches interdites. Les autres transitions concernent des axes absents ou des directions déjà exclues. L’inventaire IGN est partiel. Les arrêtés locaux et les évolutions après la date d’extraction restent à intégrer.

### Altitudes et ouvrages

Les points IGN sont conservés en plan, avec subdivision linéaire des segments à environ six mètres maximum. Le MNT métropolitain, livré en EPSG:3946 à 50 cm, est rééchantillonné aux coordonnées projetées par interpolation bilinéaire. Le RGE ALTI fournit les 8 178 observations hors de cette couverture. Le corridor pilote utilise les rasters LiDAR du projet pour distinguer sol, tabliers et trémies.

La pente des ouvrages s’appuie sur la géométrie 3D de la BD TOPO et une interpolation par le réseau entre les portails lorsque les observations manquent. Un solveur ajuste les pentes et la variation des pentes en conservant une variable de hauteur unique à chaque nœud. Les bornes de pente sont des hypothèses de modélisation, jusqu’à 9,5 % pour les autoroutes, 13,3 % pour les bretelles, 22,5 % pour certaines rues et 35 % pour les chemins.

À Perrache, la toiture du centre d’échanges apparaît par endroits dans le relief à plus de 186 m. Seize axes, dont les sept trémies, sont estimés à partir de 32 appuis aux extrémités sélectionnés parmi les points cotés FPC. Les clés des observations et leur décalage sont consignés dans [appuis-perrache.json](../Cache/reseau/appuis-perrache.json).

Le contrôle géométrique détecte les axes superposés sans carrefour. Il a conduit à une correction locale à 186 croisements. Les restrictions IGN disponibles servent de seuil de séparation avec une réserve de modélisation de 45 cm. Ailleurs, le seuil de 4,85 m est le 10e centile des séparations observées entre 3,8 et 9 m. Dix-sept couples de bordures PCRS contribuent à l’ajustement. Les corrections sont bornées en pente et à 220 m autour des zones concernées. L’écart minimum de 2,916 m aux croisements de niveaux distincts représente une séparation verticale **entre axes**. Une mesure de hauteur libre demanderait les géométries exactes des tabliers et des sous-faces.

Le profil des grands tunnels du périphérique nord, les entrées de la Croix-Rousse, le tunnel de la rue Terme et les échangeurs complexes réclament des relevés supplémentaires. Des cotes IGN incohérentes peuvent rejoindre ponctuellement la surface d’une colline. Des écarts locaux entre profil et appui dépassent 10 m sur neuf axes de la Métropole. Les 942 profils `estimated_z` et les 235 drapeaux `z_review` signalent les corrections sensibles. Les fichiers de contrôle élargissent la priorité à 299 axes intérieurs en tenant aussi compte des écarts aux appuis.

## Commandes de travail

À lancer depuis la racine du projet Lyon. Le fichier [requirements.txt](../Outils/reseau/requirements.txt) indique les versions employées sous Python 3.13. Un autre environnement avec ces bibliothèques peut être utilisé.

```powershell
$geo = "$HOME\Dev\NoHesi\Outils\geo\Scripts\python.exe"
& $geo -B Outils\reseau\tests_reseau.py
& $geo -B Outils\reseau\navigation.py --depart 842500 6519260 --arrivee 843340 6518980 --sortie essai
& $geo -B Outils\reseau\verifier.py --integral
```

Le trajet rejoint le nœud accessible aller-retour le plus proche de chaque position, dans un rayon de 250 m par défaut. Il minimise la longueur 3D sur un graphe tenant compte de l’arc d’entrée. Les demi-tours sont autorisés uniquement en impasse. Les données de trafic en direct restent indépendantes de ce calcul.

| Option du routeur | Effet |
| --- | --- |
| `--rayon 100` | Limiter la recherche d’un nœud à 100 m |
| `--non-revetu` | Inclure les chemins et les routes empierrées |
| `--prive` | Inclure les axes marqués privés mais d’accès VL libre |
| `--sans-peage` | Écarter les axes à péage |
| `--sans-ztl` | Écarter les axes repérés dans une zone à trafic limité |
| `--sans-desaccord` | Écarter les conflits de sens recensés |

Les voies marquées par une fermeture saisonnière sont toujours exclues du routeur. La sortie est créée dans `Cache/reseau/trajet-essai.json`. Les parcours restent destinés au jeu.

### Reconstruction

```powershell
& $geo -B -u Outils\reseau\construire.py --relecture --integral
& $geo -B -u Outils\reseau\construire.py
& $geo -B -u Outils\reseau\construire.py --fetch
```

La première commande reconstruit hors ligne dans `Cache/reseau/relecture` et compare l’empreinte à la livraison. La deuxième reconstruit le cache actif hors ligne. La troisième autorise uniquement la collecte manquante et la vérification des licences. Elle réutilise les réponses déjà présentes. Pour une nouvelle édition des jeux de données, conserver les archives précédentes et utiliser un emplacement de projet séparé. Les identifiants de voies et des appuis FPC de Perrache doivent alors être réévalués.

Le mode `--sans-pilote` permet une reconstruction autonome depuis les seules sources du lot. Combiné à `--relecture`, il utilise le dossier séparé `Cache/reseau/relecture-autonome`. Les quatre rasters du corridor sous `Cache/releves` améliorent le rendu local et sont nécessaires pour reproduire exactement la livraison. L’option `--integral` relit toutes les empreintes des fichiers bruts, y compris les 5 399 905 347 octets du MNT. Ce MNT est partagé avec le lot terrain. Les traitements de ce lot occupent environ 5,6 Go avant cache de relecture et 6,03 Go avec les deux contrôles indépendants, dans le budget de 8 Go.

La [relecture hors ligne incluant le LiDAR](../Cache/reseau/relecture/construction.json) a reproduit la même empreinte SHA‑256 en 131,5 secondes sur la machine de préparation. Elle a contrôlé les empreintes des 146 archives et validé les douze tests. La [relecture autonome](../Cache/reseau/relecture-autonome/construction.json) a aussi réussi les douze tests et les 3 306 couples de communes en 150,2 secondes. Les durées sont indicatives. Les profils au voisinage des ouvrages peuvent différer entre ces deux modes.

### Conservation pour le prochain PC

Le [manifeste de transfert](../Outils/reseau/transfert.lock.json) indique les chemins relatifs, tailles et empreintes des fichiers nécessaires pour reproduire exactement cette édition. Il inclut les sources du réseau, les scripts, les versions Python et les quatre rasters du pilote. Le grand MNT n’apparaît qu’une fois. L’inventaire vérifié comprend 326 fichiers totalisant 5 490 780 048 octets, auxquels il faut joindre le manifeste lui-même. Les caches générés et les copies de contrôle peuvent être reconstruits.

Une fois le lot copié en gardant cette arborescence et le manifeste lui-même, vérifier les fichiers avec Python 3.13 avant même d’installer les dépendances. Les données restent sur la machine tant qu’aucune copie externe n’est organisée.

```powershell
python -B Outils\reseau\transfert.py
```

Le contrôle lit les fichiers sans les modifier. Le paramètre `--sans-pilote` vérifie uniquement les sources du réseau et les outils. L’option `--inventorier` est réservée à l’établissement du manifeste d’une nouvelle livraison validée.

## Fichiers de contrôle

- [Mesures communales](../Cache/reseau/communes.csv), [3 306 parcours](../Cache/reseau/liaisons-communes.csv) et [synthèse](../Cache/reseau/couverture.json).
- [Profils à vérifier dans un SIG](../Cache/reseau/controle-profils.geojson), [détail des appuis](../Cache/reseau/controle-profils.csv) et [désaccords de sens](../Cache/reseau/desaccords-sens.csv).
- [Croisements mesurés entre axes](../Cache/reseau/croisements.csv), [hypothèses de séparation](../Cache/reseau/franchissements.json) et [manœuvres interdites](../Cache/reseau/manoeuvres.json).
- [Inventaire](../Cache/reseau/inventaire.json), [statistiques finales](../Cache/reseau/statistiques.json), [contrôles](../Cache/reseau/verification.json) et [catalogue des licences](../Donnees/reseau/sources.json).

## Sources à créditer

Les huit jeux ont été contrôlés dans le catalogue public le 19 décembre 2026. Ils sont diffusés sous [Licence Ouverte 2.0](https://www.data.gouv.fr/pages/legal/licences/etalab-2-0). Les fichiers `*.meta.json` conservent les dates, requêtes de service et empreintes des réponses. Le catalogue local indique la page, le producteur et la date de mise à jour des jeux.

- IGN, [BD TOPO®](https://www.data.gouv.fr/datasets/bd-topo-r), tronçons et non-communications, et [RGE ALTI®](https://www.data.gouv.fr/datasets/rge-alti-r), complément via le [service altimétrique officiel](https://cartes.gouv.fr/aide/fr/guides-utilisateur/utiliser-les-services-de-la-geoplateforme/calcul-altimetrique/).
- Métropole de Lyon, [communes](https://www.data.gouv.fr/datasets/communes-de-la-metropole-de-lyon-a-partir-de-2024), [chaussées et trottoirs](https://www.data.gouv.fr/datasets/chaussees-et-trottoirs-de-la-metropole-de-lyon), [MNT 2023](https://www.data.gouv.fr/datasets/modele-numerique-de-terrain-2023-de-la-metropole-de-lyon) et [nuage LiDAR 2023](https://www.data.gouv.fr/datasets/nuage-de-points-lidar-2023-de-la-metropole-de-lyon).
- Métropole de Lyon, [points cotés FPC](https://www.data.gouv.fr/datasets/points-cotes-au-sol-3d-de-la-metropole-de-lyon) et [limites de voirie PCRS](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-limite-de-voirie).

Mention proposée pour les crédits du jeu, à conserver avec les liens du catalogue et les dates de mise à jour.

> Données extraites le 19 décembre 2026 sous Licence Ouverte 2.0. IGN, BD TOPO® du 12 novembre 2026 et RGE ALTI® du 1er octobre 2026. Métropole de Lyon, communes, chaussées et trottoirs et LiDAR du 15 décembre 2026, MNT du 11 août 2025, points cotés FPC et limites de voirie PCRS du 19 mai 2026. Campagne LiDAR Sintégra pour le CRAIG et la Métropole de Lyon avec cofinancement de l’Union européenne via le FEDER. Dates des mises à jour du catalogue. Géométries, profils et règles de simulation adaptés par le projet Lyon.
