# Arbres de Bellecour à la Guillotière

Ce lot couvre 1,17 km² dans le rectangle Lambert-93 [842350, 6518650, 843650, 6519550]. Les racines, le fût et trois ordres de branches constituent des maillages en volume. Les rameaux terminaux portent un atlas de feuilles découpées. Les 20 formes servent à instancier les arbres d’alignement et certains arbres relevés au plan de corps de rue simplifié (PCRS). Les silhouettes sont des reconstructions. Le port et les détails de chaque branche ne sont pas un scan individuel de l’arbre.

![Rendu Blender des implantations du quai Victor Augagneur sur sol d’étude](../Cache/arbres/apercu-quai.png)

Ce rendu utilise les positions et proportions du quai Victor Augagneur sur un sol neutre. Il permet de contrôler les alignements, les troncs et les ombres indépendamment du reste de la ville. L’éclairage et la translucidité dans Unreal Engine peuvent différer.

## Données

| Jeu | Usage | Extrait |
|---|---|---|
| Métropole de Lyon, [arbres d’alignement](https://www.data.gouv.fr/datasets/arbres-dalignement-de-la-metropole-de-lyon) | Genre, essence, année de plantation, dernier relevé, hauteur, couronne, fût et circonférence | 1 519 emplacements |
| Métropole de Lyon, [PCRS arbre](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-arbre) | Axe du tronc et date de levé | 1 383 axes |
| Métropole de Lyon et CRAIG, [LiDAR 2023](https://www.data.gouv.fr/datasets/nuage-de-points-lidar-2023-de-la-metropole-de-lyon) | Altitude des couronnes et contrôle de présence | 12 tuiles CC46, 16 157 967 retours sélectionnés |
| Données locales des modules relevés, voirie, Rhône et terrain | Altitude de sol, position par rapport aux façades, fosses, berges et chaussées | Sol IGN69 au pas de 25 cm puis contrôle sur les triangles |
| ambientCG, [Bark009](https://ambientcg.com/view?id=Bark009) et [Bark016](https://ambientcg.com/view?id=Bark016) | Écorces claire et rugueuse | CC0, gestion commune dans [matieres.md](matieres.md) |

Les trois premiers jeux sont sous [Licence Ouverte 2.0](https://www.data.gouv.fr/pages/legal/licences/etalab-2-0). Crédit suggéré à conserver dans le jeu et dans les distributions de données dérivées.

> Données arborées et PCRS © Métropole de Lyon, extraction du 19 décembre 2026. Derniers relevés présents dans les extraits le 4 décembre 2026 pour les alignements et le 1er décembre 2024 pour les axes PCRS. LiDAR 2023 de la Métropole de Lyon, acquis en groupement avec le CRAIG. Licence Ouverte 2.0. Données reprojetées, rapprochées et modélisées pour le projet Lyon.

Les réponses WFS 2.0.0 de la Métropole datent du 19 décembre 2026 à 08 h 12 UTC. Le service a été interrogé avec une marge de 16 m pour rapprocher les arbres à cheval sur le bord de l’emprise. Le fichier **Donnees/arbres/sources.json** consigne les deux URL, les empreintes SHA-256, l’heure des réponses et le nombre d’objets. Les millésimes des observations diffèrent. Le résultat est une photographie datée de l’état connu.

## Rapprochement et contrôles

1. Les fiches de gestion et axes PCRS sont appariés par distance croissante avec une correspondance unique entre deux objets. Le seuil maximal vaut 3,85 m, réduit à 1,80 m pour les plantations en 2024 ou après. Les fiches de souches et les emplacements vides consomment leur éventuel axe avant exclusion. Un ancien relevé ne recrée donc pas automatiquement un arbre abattu.
2. Les points des classes 4, 5 et 8 du LiDAR de la Métropole sont reprojetés de CC46 vers Lambert-93. La cote maximale par cellule de 25 cm alimente **cime.tif**. Le modèle distingue les altitudes IGN69 des hauteurs au-dessus du sol.
3. La hauteur observée près du pied utilise le quantile 98,5 % des retours de cime dans un disque de 1,35 à 3,80 m. Trente-six transects radiaux donnent un ordre de grandeur de la largeur et de l’orientation. La date de mesure, les tailles récentes et les plantations postérieures au vol limitent l’influence de ce signal. L’orientation de l’ellipse tient aussi compte de la façade la plus proche.
4. Les arbres absents de l’inventaire de gestion sont retenus seulement si un point PCRS et une couronne cohérente se recoupent, sans concurrent proche. Ils gardent une essence inconnue. Les souches, emplacements libres, doublons et certains relevés anciens sans indice récent sont exclus. Un contrôle final impose un écart minimal de 2,25 m entre les axes de ce secteur.
5. Les altitudes viennent d’abord de la médiane locale du sol LiDAR. La passe **ancrage.py** intersecte ensuite les triangles de la voirie, des rives et du terrain, après prise en compte des retraits du terrain sous les aménagements. La cote LiDAR d’origine reste disponible pour chaque sujet. Les différences supérieures à 25 cm sont listées dans **ancrage.json**.

L’export compte **1 388 arbres**, dont 1 066 appariés à un axe PCRS, 221 issus du seul inventaire et 101 issus du PCRS avec une cime LiDAR. On retrouve 542 platanes, 140 tilleuls, 78 érables, 68 chênes et 57 marronniers. Les effectifs détaillés et les exclusions figurent dans **implantation.json**. Les sujets inconnus utilisent une silhouette de feuillu. Les inventaires ne montrent pas d’alignement sur le tronçon de la rue de la Barre étudié. Aucun rang fictif n’y a été ajouté.

Les 1 388 axes rencontrent un sol reconstruit. Dans cette révision, 1 128 reposent sur le terrain de base, 187 sur les aménagements de voirie et 73 sur les berges. L’écart absolu médian aux cotes du sol LiDAR est de 1,8 cm, et 95 % des écarts sont inférieurs ou égaux à 9,1 cm. Un platane du quai Victor Augagneur suit la cote reconstruite du trottoir, inférieure de 49,8 cm à la cote locale du MNT. Cette différence est signalée dans **ancrage.json**.

Le contrôle par empreintes trouve une séparation minimale de 2,348 m entre troncs et aucune intersection avec les polygones d’eau ou de chaussées disponibles. Le test porte sur un rayon de 0,77 fois le plus grand diamètre entre la mesure et le modèle à l’échelle. Ce contrôle concerne le réseau de chaussées déjà reconstruit. Les autres voies restent à vérifier à mesure de leur génération.

![Comparaison des ellipses de couronne avec les retours LiDAR 2023](../Cache/arbres/couverture.png)

Les ellipses de couronne occupent environ 8,70 ha, dont 87,47 % recoupent une cellule LiDAR végétale à plus de 2 m. Dans l’autre sens, elles couvrent 60,26 % des cellules végétales de plus de 2 m et 75,16 % au-dessus de 20 m. Ces taux comparent des empreintes horizontales. Ils ne mesurent ni la proportion d’arbres retrouvés ni la qualité visuelle du rendu. Le LiDAR inclut des parcs, des cours privées, des haies et d’autres objets sans axe public. Le masque ne doit pas effacer toute la végétation restante. Les bordures de houppiers élagués, les plantations récentes et les zones orange de la carte restent à reprendre à partir de relevés complémentaires.

## Géométrie et intégration

| Niveau | Répertoire sous Cache/arbres | Triangles par modèle | Usage |
|---|---|---|---|
| 0 | modeles | 13 358 à 26 546 | Tronc cannelé, collet, cicatrices de taille, ramifications fines, rameaux courbes |
| 1 | lod1 | 2 770 à 4 854 | Charpente et ramifications secondaires, groupes de feuilles simplifiés |
| 2 | lod2 | 721 à 1 165 | Charpente simplifiée et groupes de feuilles plus larges à distance |

Les trois niveaux totalisent 120 fichiers NPZ pour 34,5 Mo. L’identifiant, le point de pivot, le port et les dimensions nominales sont communs. Un passage avec fondu entre niveaux limite le saut perceptible de densité. Les seuils de transition dépendent du diamètre projeté à l’écran et du profil de rendu choisi dans le moteur.

![Les trois niveaux de détail du même platane](../Cache/arbres/apercu-compare.png)

Chaque modèle possède **bark.npz** et **leaf.npz**. Les sommets sont en coordonnées locales Est, Nord, haut, en mètres. Le sol est à 0 m et le collet se prolonge légèrement sous la surface. Les tableaux contiennent vertices float64, faces int32, color uint8 sRGB, normals float32 et uv float32. Les deux scalaires de chaîne sont role = decor et material = planebark, bark ou leaf.

- Les deux écorces utilisent des coordonnées UV métriques et une teinte de sommet cible. Leur couleur de texture doit être compensée par la moyenne linéaire du matériau.
- L’atlas **leaf.png** est un RGBA 2 048 × 2 048 d’origine procédurale. Les seize cases proviennent de profils de feuilles, pétioles, nervures et ramifications géométriques. Les UV vont de 0 à 1, V nul en haut. Le masque double face utilise un seuil de 0,38. La couleur de sommet se multiplie en espace linéaire avec l’atlas décodé en sRGB. Les couleurs débordent dans les pixels transparents pour limiter les franges lors de la réduction de résolution.
- **instances.json** contient id, e, n, h, scale, yaw, hauteur et rayon. Le lacet est antihoraire vu de dessus en degrés. Les rayons x et y sont locaux au modèle. Les champs source_id, alignement, pcrs, genre, essence, releve, plantation et origine permettent de remonter aux inventaires. Les emprises de plantation séparées de la largeur du houppier sont dans **emprises.geojson**.

![Détail du fût et des ramifications](../Cache/arbres/apercu-close.png)

Les formes de feuillage représentent la saison feuillée. Le modèle ne simule pas encore l’évolution saisonnière, l’élagage individuel, le vent ni les collisions. Le shader, les transitions des niveaux de détail et la mise en instance dans le jeu dépendent de l’assembleur Unreal.

## Reproduire sur une autre machine

Dans un terminal PowerShell ouvert à la racine du projet Lyon, utiliser un environnement Python muni des dépendances de **Outils/geo-requirements.txt**. Les fichiers sources et le cache ne sont pas versionnés. Pour conserver exactement les mêmes extraits WFS, transférer **Donnees/arbres** et le manifeste avec les autres sources. Relancer la collecte sans les extraits locaux téléchargera les données disponibles au jour de la reprise.

~~~powershell
$geo = Join-Path $HOME 'Dev\NoHesi\Outils\geo\Scripts\python.exe'
& $geo -B Outils/arbres/sources.py --fetch
& $geo -B Outils/arbres/cime.py
& $geo -B Outils/arbres/atlas.py
& $geo -B Outils/arbres/modeles.py
& $geo -B Outils/arbres/implantation.py
~~~

La première commande télécharge seulement les extraits absents. Utiliser **sources.py** sans option pour vérifier les empreintes locales. Réserver **--refresh** à une mise à jour volontaire des deux inventaires. Les tuiles LAZ et les rasters sol.tif et qualite.tif doivent être produits par le module de relevés. Les couches fpcplandeau et facadepcrs de la voirie servent aux vérifications spatiales.

Pour repérer les plantations, retraits, modifications de gabarit et corrections de position depuis la dernière collecte, lancer **sources.py --comparer**. La commande interroge uniquement les deux extraits WFS, rapproche les objets par identifiant métier et écrit **Cache/arbres/evolution.json**. Elle laisse les extraits existants et la scène intacts. Le contrôle effectué le 19 décembre 2026 à 08 h 40 UTC n’a trouvé aucune modification depuis l’extraction de 08 h 12 UTC. La fréquence utile dépend des mises à jour du gestionnaire.

Les emprises servent à générer les fosses de la voirie. Une fois les sols définitifs produits, réexécuter la détermination des positions pour actualiser les indicateurs de chaussée, puis procéder au recalage et aux contrôles. La dernière passe d’ancrage doit toujours suivre celle d’implantation.

~~~powershell
& $geo -B Outils/arbres/implantation.py
& $geo -B Outils/arbres/ancrage.py --appliquer
& $geo -B Outils/arbres/controles.py
~~~

Pour inspecter les altitudes avant d’écrire, exécuter **ancrage.py** sans option. La comparaison de terrain reproduit les retraits géométriques de **Outils/ville/assembler.py**. Mettre les deux calculs en cohérence si ces retraits changent. **controles.py** vérifie les types, les valeurs finies, les indices, les aires, la hauteur nominale, les normales unitaires et leur cohérence avec les faces, les plages UV ainsi que la séparation et les empiètements. Les synthèses sont dans **controles.json**, **ancrage.json** et **modeles.json**.

Le rendu de contrôle est facultatif. Blender en arrière-plan lit les NPZ et les deux écorces réunies par le module de matières. Il ne modifie aucun fichier de scène utilisateur.

~~~powershell
$blender = 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe'
$env:BLENDER_USER_EXTENSIONS = Join-Path $PWD 'Cache\arbres\blender-extensions'
& $blender -b --factory-startup --disable-autoexec -t 3 --python-exit-code 1 -P Outils/arbres/apercu.py -- --mode quai --width 1000 --samples 9
~~~

Les autres modes disponibles sont **trees**, **close**, **compare** et **vignette**. Le paramètre **--tree** accepte un identifiant présent dans **modeles.json**.

## Extension aux 58 communes

L’extension répartit **885 653 poses** dans **2 387 dalles**. Parmi elles, 87 999 proviennent des arbres d’alignement, dont 58 650 également appariés au plan topographique. Les 92 257 axes PCRS supplémentaires portent une couronne confirmée par le sursol. Les 705 397 autres positions sont estimées, dont 693 801 à partir de CoSIA et 11 596 à partir du contraste colorimétrique de l’orthophoto. Au total, 102 676 axes se trouvent dans une emprise de parc, jardin ou place. Ces nombres excluent le pilote.

Le lot métropolitain utilise les mêmes axes Lambert-93 et altitudes IGN69 que le pilote. Il couvre le territoire des 58 communes autour du secteur initial. **Cache/arbres/metropole.json** décrit les dalles, leur emprise, leur poids, leurs effectifs, les origines et les décomptes par code INSEE. Le chemin **Cache/arbres/metropole/E842500_N6519000.json** illustre la convention de nommage du coin sud-ouest d’une dalle de 500 m. Cet exemple est entièrement à l’intérieur du pilote et contient volontairement un tableau vide. Le fichier **E844000_N6520000.json** propose un exemple peuplé.

Le rectangle pilote est exclu des résultats régionaux. Son fichier **instances.json**, ses 20 modèles et ses altitudes restent indépendants. Les arbres hors du rectangle passent par un contrôle de proximité avec les 1 388 axes du pilote. Le chargement progressif peut sélectionner directement la liste de dalles par leur emprise.

### Sources régionales et crédits

| Source | Donnée exploitée |
|---|---|
| Métropole de Lyon, [arbres d’alignement](https://www.data.gouv.fr/datasets/arbres-dalignement-de-la-metropole-de-lyon), [PCRS arbre](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-arbre), [PCRS mur](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-mur) | 112 643 fiches, 207 394 axes et 440 324 murs avant filtrage. Une fiche et 35 murs dépourvus de géométrie sont écartés. |
| Métropole de Lyon, [parcs et jardins](https://www.data.gouv.fr/datasets/parcs-et-jardins-de-la-metropole-de-lyon) et [parcs, places et jardins avec indice de canopée](https://www.data.gouv.fr/datasets/parcs-places-et-jardins-avec-indice-de-canopee-de-la-metropole-de-lyon) | 626 emprises et 1 219 enveloppes. Les recouvrements sont possibles. Un arbre n’est compté qu’une fois dans les espaces concernés. |
| Métropole de Lyon, [modèle numérique de surface](https://www.data.gouv.fr/datasets/modele-numerique-de-surface-2023-de-la-metropole-de-lyon) et [modèle numérique de terrain](https://www.data.gouv.fr/datasets/modele-numerique-de-terrain-2023-de-la-metropole-de-lyon) | Levé LiDAR de juillet et août 2023, complément du mont Verdun de septembre 2024. Cotes relatives du sursol. |
| Métropole de Lyon et CRAIG, [orthophotographie 2023](https://www.data.gouv.fr/datasets/orthophotographie-2023-de-la-metropole-de-lyon) | Donnée couleur CC46 à 40 cm déjà présente. Le contraste vert sert à confirmer ou compléter localement la classification. |
| IGN, [CoSIA](https://www.data.gouv.fr/datasets/cosia) Rhône 2023 | Les classes 8 et 9 distinguent conifères et feuillus. Cette classification de la couverture du sol reste une prédiction. |
| Métropole de Lyon, [communes](https://www.data.gouv.fr/datasets/communes-de-la-metropole-de-lyon-a-partir-de-2024), [surfaces en eau](https://www.data.gouv.fr/datasets/surface-en-eau-de-la-metropole-de-lyon), IGN [BD TOPO](https://www.data.gouv.fr/datasets/bd-topo-r) | Contour du territoire et obstacles. Les masques routiers et les emprises de bâtiments sont issus des modules correspondants du projet, compléments bâtis de 2026 inclus. |

Les sources ouvertes ci-dessus sont utilisées sous la [Licence Ouverte 2.0](https://www.data.gouv.fr/pages/legal/licences/etalab-2-0). Mention à conserver en complément du crédit du pilote.

> Métropole de Lyon, données d’alignement, PCRS, parcs, communes et hydrographie, extraites le 19 décembre 2026. Orthophotographie 2023 et LiDAR de la Métropole de Lyon, en groupement avec le CRAIG. Modèles de terrain et de surface mis à jour le 11 août 2025. IGN, CoSIA Rhône 2023, livraison du 26 juin 2025, et BD TOPO 2026. Données adaptées et complétées par modélisation.

Les manifestes **Donnees/arbres/metropole/*.json** indiquent les pages du service et les empreintes des fichiers. Les réponses conservées représentent 1 309 063 146 octets de données transférées avant compression du cache local. Le total inclut les extraits de MNS et les pages WFS validées. Il exclut les requêtes de découverte, une page réessayée et les données déjà présentes sur la machine. L’extraction du MNS utilise les blocs Deflate des aperçus du GeoTIFF public, au pas voisin de 2 m sur l’ensemble du territoire et de 1 m sur une bande centrale de 12,3 km de haut. Les lectures HTTP partielles permettent de conserver le pixel et la géoréférence de chaque niveau choisi sans rapatrier le fichier complet de 6,58 Go. Le MNS, le MNT et l’orthophoto sont lus en CC46 puis recalés sur une grille de travail de 1 m en Lambert-93. Une cellule de cette grille peut résulter d’une interpolation du niveau de 2 m.

### Origines et limites

Les clés **id**, **e**, **n**, **h**, **scale**, **yaw**, **rayon** et **hauteur** ont le même sens que dans le pilote. Le champ **parc** est ajouté avec la valeur vraie lorsque l’axe appartient à l’un des périmètres publics de places, parcs ou jardins. Les poses inventoriées gardent un identifiant public, préfixé par A pour une fiche d’alignement et par P pour un point PCRS seul.

| Champ origine | Position et dimensions | Détermination botanique |
|---|---|---|
| alignement+pcrs | Axe topographique associé à la fiche de gestion. Hauteur et largeur contrôlées par le sursol. | Genre et essence de la fiche. |
| alignement | Position de la fiche de gestion et gabarit d’inventaire. | Genre et essence de la fiche. |
| pcrs+mns | Axe du plan topographique confirmé par une couronne. Largeur et hauteur estimées. | Genre inconnu. |
| cosia+mns | Maximum local de la hauteur sur une couronne reconnue par CoSIA. | Silhouette compatible avec le type de feuillage. Genre inconnu. |
| ortho+mns | Maximum de hauteur avec réponse verte dense et cohérente hors classes arborées. | Hypothèse plus fragile. Genre inconnu. |

Les deux dernières catégories sont des **hypothèses de volume et de position des troncs**. Une seule grande couronne peut présenter plusieurs sommets. Plusieurs arbres jointifs peuvent aussi être confondus. L’effectif géométrique ne donne donc pas la population réelle d’arbres. Le champ **genre** reste nul sans attribution d’inventaire. Un identifiant de modèle comme micocoulier ou cedre_etage décrit une forme utilisée par le moteur.

Les souches et emplacements libres sont retirés après le rapprochement. Les hauteurs des arbres nouvellement plantés restent fondées sur les mesures de gestion. Les points issus du seul PCRS sont vérifiés sur le modèle de surface. Les maxima de hauteur sont recherchés sur des voisinages plus étendus pour les grandes couronnes. Seize transects de hauteur estiment le diamètre et l’orientation du houppier. Une suppression des recouvrements conserve d’abord les axes publics et ensuite les maxima les mieux soutenus.

Les obstacles incluent les chaussées et portails, les murs, l’eau et le bâti. La marge de départ est de 0,8 fois le plus grand diamètre entre la mesure et le modèle à l’échelle. Une réserve supplémentaire dépend de l’obstacle et augmente de 42 cm pour les emplacements inférés. Les pieds sont placés directement sur les triangles du terrain régional. Les branches et les feuilles peuvent surplomber une voie. Les surplombs de façade demandent encore une vérification visuelle au cas par cas.

Deux silhouettes supplémentaires, **cedre_etage** et **pin_etale**, complètent les 20 modèles du pilote. Chacune comporte trois niveaux de détail et les mêmes deux emplacements de matériau. Les rameaux fins de l’atlas commun approchent un feuillage persistant à distance. Le détail des aiguilles reste simplifié. Ces modèles ne sont jamais référencés par les instances du pilote.

### Reproduire les dalles

Les modules de terrain, voirie régionale, hydrographie et bâti, ainsi que l’inventaire du pilote doivent être disponibles localement. Les deux commandes d’extraction du MNS contrôlent la version du GeoTIFF et s’arrêtent si le fournisseur modifie son organisation. Les scripts de calcul limitent les bibliothèques numériques à un fil. L’export reprend au dernier bloc achevé et vérifie si les masques routiers ont changé.

~~~powershell
& $geo -B Outils/arbres/territoire_sources.py --fetch
& $geo -B Outils/arbres/territoire_mns.py --fetch
& $geo -B Outils/arbres/territoire_mns.py --fetch --centre
& $geo -B Outils/arbres/coniferes.py
& $geo -B Outils/arbres/territoire.py
~~~

Sans **--fetch**, les vérifications de sources sont hors ligne. **territoire.py --refresh** relance la modélisation complète à partir des sources en cache. Une modification des masques de bâtiments, des surfaces en eau ou du terrain impose de renouveler cette passe. Les dalles mixtes sont traitées avec une marge de 44 m pour comparer les sujets de part et d’autre de leurs limites. Le dossier **Cache/arbres/metropole_calcul** contient les contrôles de blocs et les poses binaires intermédiaires. Le moteur peut se limiter à l’index et aux dalles JSON.

### Ajustement et vérification

Le second passage recherche, dans 24 directions, la végétation située en bordure des ellipses projetées. Il croise la couverture CoSIA avec la hauteur du sursol. Sur les diamètres déduits du seul PCRS ou de CoSIA, une couronne peut s’étendre jusqu’à 24 % sur l’un des axes locaux si la végétation se poursuit au-delà de son contour. Toute extension conserve le même pied, la même hauteur et la même orientation. Les obstacles sont de nouveau contrôlés avec le rayon du collet du modèle. Le bloc conserve sa version initiale si moins de 75 % de sa surface supplémentaire est confirmée. Cette passe laisse les fiches de gestion et le pilote intacts.

~~~powershell
& $geo -B Outils/arbres/territoire_calage.py --appliquer
& $geo -B Outils/arbres/territoire_controles.py
~~~

Sans **--appliquer**, le calage ne fait qu’évaluer un échantillon de douze blocs. La vérification contrôle les fichiers réellement publiés, leur concordance avec les poses intermédiaires, les distances entre sujets, les marges des troncs, les cotes des triangles de terrain, les identifiants de source et les limites du pilote. Le rapport **Cache/arbres/metropole_controles.json** contient aussi une empreinte globale des dalles. Les valeurs d’écart aux données CoSIA et au MNS indiquent la cohérence interne de la reconstruction. Ces deux sources participent déjà à la détection.

Pour examiner directement les arbres les plus proches d’un endroit et retrouver les mesures d’origine, **localiser.py** accepte les coordonnées nationales ou un couple longitude et latitude. L’option **--details** recherche les fiches dans les extraits locaux.

~~~powershell
& $geo -B Outils/arbres/localiser.py --xy 843196.38 6518996.84 --nombre 1 --details
& $geo -B Outils/arbres/localiser.py --xy 844019.794 6520309.31 --nombre 1 --details
& $geo -B Outils/arbres/localiser.py --wgs84 4.8521 45.7772 --rayon 80 --nombre 8
~~~

### État du 19 décembre 2026 et suite

Le calage des couronnes est terminé. Sur 9,48 km² de projection supplémentaires, 8,81 km² concordent avec la végétation haute de CoSIA et le modèle de surface. Les 885 653 poses régionales sont figées dans les dalles JSON. Le pilote reste séparé, avec 1 388 poses.

Le rapport **Cache/arbres/metropole_controles.json** indique **passed=false**. Sur les 885 653 poses vérifiées, les marges nominales des troncs ne croisent ni chaussée, ni mur, ni bâtiment, ni eau. Les enveloppes circulaires conservatrices autour de la géométrie des fûts signalent cependant 20 contacts potentiels, dont 16 avec un mur, 3 avec une chaussée et 1 avec l’eau. Les cercles englobant les racines indiquent 157 alertes côté chaussée, 99 côté mur et 8 côté eau. Ces nombres comptent des intersections d’enveloppes avec les masques. Un contrôle des triangles réels est nécessaire pour confirmer chaque cas. Traiter ces alertes régionales avant de valider la version suivante. Le pilote reste inchangé.

Aucun identifiant en commun avec les arbres du pilote. Le plus petit écart entre axes régionaux atteint 1,9002 m et l’écart minimal au pilote vaut 4,881 m. Les altitudes sont cohérentes avec les triangles de terrain, avec un écart maximal de 0,00003 m sur les données intermédiaires. Sur les 1 340 points de comparaison du pilote, la médiane des écarts absolus de hauteur atteint 0,249 m pour le modèle de surface à 1 m et 0,348 m pour le niveau à 2 m. Ce contrôle local ne garantit pas la précision individuelle des arbres hors pilote.

Pour la prochaine passe, comparer par parc les volumes de feuillage et les données de canopée de la Métropole. Le script suivant est préparé mais son exécution et la validation de ses résultats sont reportées.

~~~powershell
& $geo -B Outils/arbres/territoire_parcs.py
~~~

Le fichier attendu **Cache/arbres/parcs.csv** donnera les effectifs par polygone et une comparaison avec l’indice publié par la Métropole lorsqu’il existe. La projection utilise les ellipses des arbres régionaux et du pilote, compte une seule fois les zones de recouvrement et inclut les branches d’un arbre voisin si elles entrent dans le périmètre. Un sujet peut appartenir à deux fiches de parc distinctes. Les totaux par polygone ne doivent donc pas être additionnés. La comparaison synthétique retient les emprises d’au moins 500 m² dont 99 % ou plus sont dans le domaine. Les dates de relevé et les définitions de la canopée peuvent différer.


