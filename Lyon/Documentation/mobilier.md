# Signalisation et mobilier de la Guillotière

[Ouvrir la carte interactive](../Cache/mobilier/implantation.html) · [Vue de contrôle](../Cache/mobilier/controles/carte.png) · [Résultats des vérifications](../Cache/mobilier/verification.json)

Le premier lot couvre les deux têtes du pont de la Guillotière et leurs abords immédiats, de la rue de la Barre à l’arrêt Guillotière – Gabriel Péri. La [carte](../Cache/mobilier/implantation.html) permet de sélectionner chaque repère, d’inspecter son origine et de faire avancer les feux. Les marquages et le tracé nominal y proviennent des maillages de voirie et du pont. La carte fonctionne hors ligne avec ses [vues Blender](../Cache/mobilier/controles/).

**419 implantations** sont répertoriées. Pour 252 d’entre elles, le point de départ est une entité ponctuelle du PCRS ou de l’inventaire public. Les autres comprennent les positions reconstituées au LiDAR ou sur vues de rue, les rangées subdivisées et 40 vélos illustratifs. Un repère peut réunir plusieurs objets, par exemple un candélabre, deux feux et un panneau. Le [tableau des ancrages](../Cache/mobilier/implantation.geojson) indique pour chaque entrée la source choisie, le support, l’altitude et, le cas échéant, le GID ou la correction de position.

## Ce qui a été construit

| Secteur | Éléments à examiner |
|---|---|
| [Sortie ouest du pont](../Cache/mobilier/controles/ouest.jpg) | Potence, répétiteur, mâts mixtes, panneaux vers la Presqu’île, support clair du câble du pont. Le tablier et ses propres luminaires sont fournis par le [lot pont](pont.md). |
| [Quai Jules-Courmont](../Cache/mobilier/controles/courmont.jpg) et [Gailleton](../Cache/mobilier/controles/gailleton.jpg) | Murets et couvre-murs des deux [trémies](../Cache/mobilier/controles/tremie.jpg) au-dessus du sol, bancs en pierre, grilles et station de vélos partagés côté Hôtel-Dieu. Les voiles enterrés relèvent de la voirie. |
| [Débouché est](../Cache/mobilier/controles/est.jpg) | Feux de chaussée et piétons, six couronnes lumineuses, jalonnement automobile et cyclable, potelets et [flèches directionnelles](../Cache/mobilier/controles/direction.jpg). Le panneau gris vide sous les destinations autoroutières correspond à la face observée en août 2026. |
| [Place Antonin-Jutard](../Cache/mobilier/controles/carrousel.jpg) | Manège à 14 pans de 10,70 m de diamètre, sommet à 179,97 m IGN69. Toile, volets, frontons, guirlandes, barrières et caisse sont modélisés. Les médaillons peints et la décoration sont des créations originales. |
| [Quai Victor-Augagneur](../Cache/mobilier/controles/station.jpg) | Station de vélos partagés et groupes d’arceaux. Les équipements des berges basses sont traités dans le [lot Rhône](rhone.md). |
| [Cours Gambetta](../Cache/mobilier/controles/abri.jpg) | Abri AB00012, plan du quartier, assise et vitrages. Deux [panneaux de stationnement](../Cache/mobilier/controles/parking.jpg) disposent de repères d’affichage. Les campagnes publicitaires sont remplacées par des affiches originales. |

Les 30 supports de signaux réunissent 19 points de commande pour véhicules, dont le feu vélo, et 24 pour piétons. Ils incluent 28 supports PCRS de signalisation, un mât mixte et un support vélo estimé. Le lot comporte aussi 13 ensembles de panneaux directionnels, 22 mâts d’éclairage indépendants en plus des couronnes, 12 segments de murets de trémie, 74 potelets, 65 points de grilles ou potelets associés, 5 bancs de pierre, 8 corbeilles, 4 hydrants et une borne-fontaine. Les boîtiers et visières, les supports, les montures, les roues et les assises sont des volumes.

## Calage et limites

Les entrées et les livrables sont en Lambert-93, EPSG:2154, en mètres. L’altitude est absolue en NGF-IGN69. L’azimut en degrés part du nord et augmente vers l’est. Pour les signaux, il pointe vers l’observateur. Les scripts utilisent une origine de travail à E 842 000 m et N 6 519 000 m, remise à sa valeur absolue avant export.

Le calage vertical privilégie l’interpolation barycentrique sur les triangles finaux des trottoirs puis des chaussées. Le modèle de terrain à 25 cm prend le relais hors de ces surfaces. Le lot contrôlé compte 314 points sur trottoir ou îlot, 89 dans les bandes de stationnement et 16 repères sur le modèle de terrain, dont quatre extrémités de murets. Le sommet des murets suit la surface voisine. Les corrections de la couronne EL55 et du toit de l’abri EM3 sont conservées dans le manifeste.

Le toit d’AB00012 donne un rectangle orienté de 3,865 × 1,832 m au centre E 843 181,999 et N 6 519 016,734. Sa cote médiane est 172,035 m IGN69. Ces décimales assurent la reproductibilité du calcul. La précision réelle dépend du levé. Le modèle de l’arrêt indique les destinations confirmées sur les lignes [C9](https://www.tcl.fr/lignes/bus-chrono-c9) et [C12](https://www.tcl.fr/lignes/bus-chrono-c12), sans horaires simulés.

Le manège a été observé ouvert sur une [vue du 2 juin](https://panoramax.ign.fr/api/pictures/8d96613e-0010-4e8d-ada6-719ff10ba102/hd.jpg) et fermé le [5 août 2026](https://panoramax.ign.fr/api/pictures/dbadfb54-4870-4ac9-8e25-017670f730a6/hd.jpg). Sa toiture reste visible sur le [passage du 18 août 2026](https://panoramax.ign.fr/api/pictures/ade11c8e-e30f-4029-b29a-8964d8e7b7c9/hd.jpg). La scène retient la configuration fermée du 5 août. Son état actuel reste inconnu.

Les cotes de détail, les orientations de signaux, les positions de corbeilles, deux bancs du côté Gailleton, le nombre de projecteurs par couronne et les alignements peu visibles comportent des estimations. Les potelets sont interprétés à partir de points d’habillage sans typologie fine. Les repères ne couvrent pas encore l’ensemble de la métropole.

## Phases et informations datées

- Les [huit groupes](../Cache/mobilier/phases.json) séparent l’ouest et l’est, l’axe du pont et le quai, les véhicules et les piétons. Pour chaque groupe, calculer `t = (secondes + offset) % duration`. Les plages sont fermées à gauche et ouvertes à droite. En dehors de la plage verte et de l’éventuelle plage orange, le rouge est actif. Les feux piétons s’arrêtent six secondes avant les véhicules parallèles. La période de 69 secondes et l’avance de dix secondes à l’est sont des choix de simulation. Aucun signal du contrôleur CRITER n’a été reproduit.
- Les [positions de vélos](../Cache/mobilier/stations.json) distinguent les capacités et les emplacements illustratifs. La station 2018 dispose de 50 bornes sur des points d’habillage individualisés. Les 40 bornes de la station 3097 forment une rangée reconstituée. Les 34 vélos partagés et 6 vélos privés sont statiques. Les 34 arceaux publics de stationnement vélo ont été disposés d’après les capacités publiées et les rangées visibles.
- Les [deux écrans de parking](../Cache/mobilier/afficheurs.json) sont définis par leur centre, normale, axes, quatre coins et dimensions, à 5 mm devant la peinture. Les cadres correspondent aux identifiants LPA0751 pour Fosse aux Ours et LPA0724 pour Antonin Poncet. Le [lecteur de référence](../Outils/mobilier/afficheurs.py) rapproche les enregistrements `parking` du [lot direct](direct.md) sur les quatre identifiants et vérifie les dates, la capacité et la fermeture. Une observation périmée ou inconnue laisse l’écran vide. Les chiffres ne sont pas inclus dans les textures. L’affichage en jeu nécessite le raccordement des cadres au lecteur du moteur.

## Intégration et contrôles

Le répertoire [meshes](../Cache/mobilier/meshes/) contient **36 lots, 129 443 sommets et 209 739 triangles**, dont 34 452 avec le rôle `barrier`. Les NPZ se lisent sans objets Python. Les sommets sont en float64, les triangles en int32, orientés dans le sens antihoraire depuis l’extérieur, et les couleurs sRGB en uint8. Les faces texturées utilisent des couleurs blanches et des UV float32 dans le carré unité, origine en haut à gauche. Un [atlas](../Cache/mobilier/textures/mobilier_guillotiere.jpg) sRGB de 4 096² contient 65 vignettes avec marges étendues de 12 px. Le nom de groupe des lentilles synchronisées est stocké dans `group`. Les vitrages nécessitent un matériau translucide.

Le [vérificateur](../Outils/mobilier/verifier.py) relit les fichiers sur disque. Il a validé le volume signé des 5 253 composantes fermées par indices et l’orientation relative des faces adjacentes, y compris les 2 748 composantes ouvertes. Ces dernières comprennent entre autres les images, les toiles et des tubes sans bouchons. Il contrôle aussi les UV, les 16 intervalles distincts du cycle, les contacts de supports et la séparation avec le masque du pont. La distance minimale en plan de la trajectoire nominale à une face `barrier` de ce lot est de **3,0995 m** au segment 775. Ce test ne mesure pas l’enveloppe dynamique de la voiture ni les autres lots.

### Reproduire sur une autre machine

Après les [relevés](releves.md) et la génération de la voirie, lancer ces commandes depuis la racine du projet. Les points nécessaires au mobilier sont figés dans [reperes.json](../Outils/mobilier/reperes.json). Les 48 panoramas et les LAZ ne sont nécessaires qu’à une nouvelle interprétation visuelle ou au contrôle des mesures. Les fichiers de voirie nécessaires incluent `Cache/voirie/meshes/{trottoirs,chaussees}.npz`, `Cache/voirie/ouvertures.geojson`, les emprises de surface et `Donnees/voirie/{adraxevoie,fpcplandeau}.geojson`. La carte ajoute la route, le masque du pont et les marquages quand ils sont présents.

~~~powershell
$geo = Join-Path $HOME 'Dev/NoHesi/Outils/geo/Scripts/python.exe'
& $geo -B Outils/mobilier/modele.py
& $geo -B Outils/mobilier/verifier.py
& $geo -B Outils/mobilier/afficheurs.py
& $geo -B Outils/mobilier/carte.py
~~~

La génération se fait sans réseau. Les [empreintes des entrées](../Cache/mobilier/generation.json) permettent d’identifier un changement de maillage. Les polices de la machine peuvent modifier le rendu de la typographie de l’atlas.

Pour réexaminer les retours LiDAR, lancer `survey.py lidar` puis `analyse.py` dans le même environnement. Pour comparer une nouvelle livraison de la Métropole, lancer `sources.py --fetch` dans un cache de données vierge puis `reperes.py`. Ce dernier écrit `reperes_proposes.json` et `reperes_changements.json` dans `Cache/mobilier` en préservant les identifiants existants. Examiner les déplacements, suppressions et nouvelles entités avant de changer la référence. Les vues de contrôle utilisent Cycles et son éclairage de travail. Exemple pour Blender 5.3 sous Windows, sans modifier la scène ouverte du poste.

~~~powershell
$blender = 'C:/Program Files/Blender Foundation/Blender 5.3/blender.exe'
& $blender --background --factory-startup --disable-autoexec --threads 3 --python-exit-code 1 --python Outils/mobilier/controle.py -- abri abri_face parking carrousel feu ouest est direction courmont station tremie gailleton guillotiere
~~~

## Reprise après le gel du 19 décembre 2026

Les lots destinés au jeu sont gelés. Les empreintes des deux maillages de voirie et de la route ont évolué après la génération de production. Une comparaison isolée avec la livraison de 09 h 04 UTC confirme les 419 mêmes ancrages, aucun changement de support et aucun écart de cote supérieur à 1 mm sur les sommets de collision. Les écarts de décor sont inférieurs à 2 mm. Le dégagement minimal reste de 3,0995 m. Le vérificateur de production signalera donc des entrées modifiées jusqu’à la prochaine génération.

À la prochaine révision, relancer le modèle et ses contrôles après le gel de la voirie, puis réassembler ensemble les lots du moteur. Vérifier les affichages datés dans le jeu, les orientations des branches secondaires et l’occupation des stations avant d’étendre le relevé au prochain carrefour.

## Sources et crédits

Données consultées le 19 décembre 2026. Les relevés LiDAR Sintégra et l’orthophotographie GEOFIT proviennent de la Métropole de Lyon et du CRAIG, avec cofinancement FEDER, millésime 2023 sur ce secteur. Voir les [attributions et précisions des relevés](releves.md).

La Métropole de Lyon fournit sous Licence Ouverte 2.0 les [affleurants ponctuels](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-affleurant-point), les [points d’habillage](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-habillage-point), l’[inventaire du mobilier](https://www.data.gouv.fr/datasets/mobilier-urbain-de-la-metropole-de-lyon), les [parcs vélos](https://www.data.gouv.fr/datasets/parcs-de-stationnement-velos-de-la-metropole-de-lyon) et les [fontaines](https://www.data.gouv.fr/datasets/fontaines-deau-potable-de-la-metropole-de-lyon). La source des bancs en pierre est la lecture des retours LiDAR et des photographies. La couche de bancs diffusée sous ODbL a été écartée. Le plan de l’abri est dessiné à partir de la [trame viaire](https://www.data.gouv.fr/datasets/troncons-de-la-trame-viaire-de-la-metropole-de-lyon) et des [plans d’eau](https://www.data.gouv.fr/datasets/plans-deau-importants-de-la-metropole-de-lyon). Les identifiants et capacités de stations et de parkings proviennent des sources métropolitaines, JCDecaux et Lyon Parc Auto détaillées dans les [crédits du lot direct](direct.md).

Les [références Panoramax IGN](../Outils/mobilier/vues.json) énumèrent les 48 vues sélectionnées avec date, auteur de la séquence, URL, licence Etalab 2.0, coordonnées et empreinte. Les auteurs déclarés sont Grand Lyon, IGN DDC DTCE et Ecartip. Les prises de vue s’étendent du 13 avril 2023 au 18 août 2026. Les photographies servent à la vérification des formes et des implantations. Le jeu ne contient aucun panorama ni extrait photographique de ces sources dans le lot mobilier.

