# Lyon sur Unreal Engine 5.9

Cette branche contient le **[projet Unreal dans le dossier Lyon](Lyon/README.md)**. Pour lancer la ville, consulter le [guide de transfert des ressources locales](Lyon/Documentation/Transfert.md). Les instructions ci-dessous concernent le jeu web.

---

# Rhône Rush

Jeu de conduite solo et multijoueur en salon privé sur une carte de Lyon et des communes voisines de 174 km², avec une boucle de 32,75 km. La Porsche 911 GT3 RS, le trafic et les décors sont modélisés dans Three.js. Le moteur associe le ralenti enregistré d’une 911 Carrera S aux montées en régime d’une GT3 RS. Le mixage combine les échantillons de chocs avec des bruits synthétisés de roulement, de freinage et de dérapage. Un clic ou une touche du clavier active le son si le navigateur bloque la lecture automatique.

## Jouer

### Archive Windows avec serveur local

1. Installer Node.js 22 ou plus récent s’il manque, puis extraire **tout** le ZIP.
2. Pour les positions TCL en direct, ouvrir **Configurer TCL.cmd** une fois sur ce PC avec un compte Data Grand Lyon autorisé. Le mot de passe est protégé par Windows dans `%LOCALAPPDATA%\\RhoneRush\\tcl.xml`. Si ce fichier est absent, le lanceur reconnaît aussi la configuration locale de tui_map.
3. Double-cliquer sur **Jouer.cmd** et laisser la console ouverte. Le navigateur ouvre le jeu sur `127.0.0.1`, port 4178 ou un port libre. Fermer la console pour arrêter le serveur.

Les cartes, le jeu et le serveur multijoueur sont compilés. Aucun paquet npm ni relevé géographique à récupérer sur le PC de jeu. Les horaires sont intégrés. Les services en direct nécessitent Internet. Le serveur public et le mode réseau ne servent jamais les données du compte TCL local.

Pour créer cette archive à partir des sources, exécuter `npm ci`, `npm run build` puis `npm run package:windows -- chemin/vers/Rhone-Rush.zip`. Choisir un fichier de destination neuf dans un dossier existant. Le double-clic direct sur `dist/index.html` est réservé au build séparé `npm run build:offline`.

| Action | Clavier | Manette standard |
| --- | --- | --- |
| Accélérer | Z, W ou ↑ | RT |
| Freiner puis reculer à l’arrêt | S ou ↓ | LT |
| Tourner | Q, A, D ou ← → | Stick gauche |
| Changer de vue | C | Y |
| Entrer dans le cockpit ou revenir en poursuite | V | Y pour faire défiler les vues |
| Ouvrir le plan de Lyon | T | Icône du plan à l’écran |
| Vue aérienne en pause | B, glisser pour tourner, molette pour zoomer | Icône appareil photo |
| Poser un repère | Clic dans la vue aérienne, puis **Se téléporter ici** ou **Itinéraire** | — |
| Caméra libre | L, puis Z Q S D pour voler, E monter, X descendre, Maj maintenue pour aller quatre fois plus vite, molette pour régler la vitesse | — |
| Comparer avec Google Street View | G | — |
| Orienter la caméra | Glisser la souris, X pour regarder derrière | Stick droit |
| Appel de phares | E | RB |
| Klaxon | Maintenir H | A |
| Rembobiner | Maintenir F | Maintenir LB |
| Replacer la voiture | R | X |
| Pause et réglages | Échap ou P | Start |
| Couper le son | M | Bouton à l’écran |

## Courses et salons privés

L’accueil montre les quais en 3D. Choisir **Balade libre**, **Courses** ou **Multijoueur** au clavier ou à la souris. Le drapeau à damier du tableau de bord ouvre aussi les courses. **Pause → Session** permet de retourner à l’accueil. Les liens de test avec `?s=325100141` (quai Jayr) ou `?depart=farges` démarrent directement sur la route.

| Parcours | Format | Distance |
| --- | --- | --- |
| Les deux ponts | Circuit | 3,09 km |
| Montée de Fourvière | Sprint | 1,06 km |
| Vieux Lyon | Sprint | 2,96 km |
| Sous la colline | Sprint | 4,74 km |
| Gerland | Sprint | 4,70 km |
| Grand tour de Lyon | Circuit | 32,75 km |

Passer les portes dans l’ordre et dans le sens du tracé. Le jeu vérifie la position et le niveau au franchissement, y compris entre deux images. **R** replace la voiture à la dernière porte validée. En course, le guidage reste sur le tracé, la circulation automobile est désactivée par défaut et le rembobinage est indisponible. Le contre-la-montre mémorise le meilleur temps local par parcours.

Pour jouer sur le même PC, lancer `npm run build` puis `npm run preview` et ouvrir l’adresse indiquée dans deux fenêtres. Sur plusieurs PC du même réseau privé, lancer `npm run preview -- --host 0.0.0.0` puis utiliser la même adresse réseau privée de l’hôte dans tous les navigateurs. Éviter d’exposer ce serveur de test sur Internet. En mode fichier, la balade et le chrono solo restent disponibles.

1. L’hôte choisit le parcours ou la balade, saisit son pseudo, choisit la densité de trafic et active éventuellement **Collisions entre pilotes** avant de cliquer sur **Créer un salon**. Ces réglages restent modifiables par l’hôte en balade et avant le départ d’une course.
2. Les autres pilotes ouvrent le lien d’invitation ou saisissent le code à dix caractères dans **Multijoueur**, puis cliquent sur **Rejoindre**. Un lien généré depuis `127.0.0.1` ne fonctionne que sur le même PC.
3. En course, l’hôte donne le départ. Le serveur fixe un départ commun quatre secondes plus tard. Le chronomètre continue pendant l’ouverture des menus. Le classement départage les pilotes par porte validée puis par ordre d’arrivée. L’hôte peut ramener le groupe au salon. Si l’hôte part, un autre pilote prend sa place.

Un salon accueille six pilotes. Le serveur conserve les positions en mémoire et supprime une place après 90 secondes d’inactivité. Le serveur simule une circulation par salon. Les navigateurs interpolent les véhicules voisins et utilisent l’heure du salon pour les trams simulés. Le serveur partage les destructions, y compris avec les arrivants en balade, dans une limite de 2 048 objets par manche. Les 48 derniers gros débris peuvent gêner le trafic. Les pilotes qui apparaissent au même endroit doivent d’abord se séparer pour entrer en collision. Sans contacts, les adversaires sont translucides.

### Héberger une partie sur Internet

Après `npm ci` et `npm run build`, lancer `npm start` à la racine du projet. Par défaut, le serveur écoute sur `127.0.0.1:4180`. Sur le serveur de jeu, définir `RUSH_ORIGIN` avec l’origine HTTPS exacte, par exemple `https://jeu.example.org`, sans barre finale. Placer un proxy HTTPS devant Node qui conserve les en-têtes `Host` et `Origin` et transmet le site et `/api/race` au même processus. `PORT` et `RUSH_HOST` règlent le port et l’adresse d’écoute interne. Garder le port Node privé. Le serveur ne publie que le jeu compilé et les salons. Les identifiants TCL restent sur le poste local.

Les salons sont en mémoire et disparaissent au redémarrage. Un seul processus doit recevoir les requêtes des joueurs d’un salon. Le serveur limite les requêtes par adresse de connexion, commune aux clients du proxy. Le mode vise les courses entre amis. Le serveur horodate les arrivées et résout les impacts entre pilotes, mais fait confiance aux positions et aux portes déclarées par les navigateurs. La latence peut décaler les chocs.

## Explorer Lyon

**T** ou **Pause → Plan** affiche la carte orientée au nord. Le cercle vert marque la position actuelle. Cliquer sur le nom d’un des 27 repères démarre une nouvelle session à cet endroit et conserve le record. La balade démarre sur la M7 au bord du Rhône, direction Perrache. Le parking du Jardin des Curiosités reste accessible sur le plan ou avec `?depart=1`. La commande « Nouvelle session » ramène au dernier départ choisi. La mini-carte tourne avec la voiture et surligne l’axe actuel.

La recherche accepte les noms de rues et affiche un aperçu, la distance et une durée estimée avant de lancer le guidage. Le plan se zoome à la molette et se déplace en le faisant glisser. Un clic n’importe où choisit la rue la plus proche. **S’y téléporter** y démarre une session. **Guider (GPS)** calcule un itinéraire qui respecte les sens uniques. Le ruban suit la chaussée tous les 50 cm, avec un calcul de hauteur indépendant pour le centre et les deux bords. La géométrie reste fixe pendant le déplacement des chevrons. Le tracé s’affiche sur la mini-carte avec la prochaine direction. L’itinéraire est recalculé si on le quitte. **Arrêter le guidage** l’efface.

La boucle principale suit le quai Perrache, Fourvière, la M6, le périphérique nord et Laurent-Bonnevay, puis revient par Gerland et le pont Pasteur. On peut bifurquer vers les quais de Saône et du Rhône, Bellecour, le cours Gambetta, l’avenue Jean Jaurès, la rue Garibaldi et les boulevards des Belges et Stalingrad.

Les chaussées viennent de la BD TOPO IGN. Le relief associe le MNT de la Métropole au RGE ALTI et aux retours LiDAR 2023 classés comme sol. Les triangles de la grille de 2 m sont redécoupés au bord des rues de surface. Les ponts et tunnels gardent leurs propres niveaux. Le centre utilise les maquettes 2018, complétées par des emprises OpenStreetMap et des hauteurs issues notamment du MNS. Les façades sont dessinées par le jeu d’après un relevé des photographies de 2018 : nombre et position des travées et des étages, taille des fenêtres, couleur de l’enduit et de la toiture. Hors des neuf arrondissements, elles gardent les détails stylisés par quartier. Le mobilier reste stylisé. Les largeurs, pentes et raccords sont adaptés pour le jeu. Certaines rues et certains ouvrages peuvent être incomplets. Voir les [crédits cartographiques](public/licences/lyon.txt) et la [méthode de relevé des façades](scripts/geo/facades.md).

Pour afficher les positions TCL disponibles, exécuter `npm run build` puis `npm run live` avec un fichier local `~/.config/tui_map/transit_auth.json` contenant les champs `username` et `password`. Ne jamais versionner ce fichier. Le serveur local charge les variantes de lignes [bus et trolleybus](https://www.data.gouv.fr/datasets/lignes-de-bus-du-reseau-transports-en-commun-lyonnais) et [tramways](https://www.data.gouv.fr/datasets/lignes-de-tramway-du-reseau-transports-en-commun-lyonnais) de SYTRAL Mobilités. Il combine les relevés GPS successifs et le sens annoncé pour retrouver le parcours, même lorsque les sommets du tracé retour sont ordonnés comme à l’aller. Le navigateur aligne les véhicules sur les voies et les rails proches. Un relevé sans tracé compatible utilise directement le déplacement GPS. Le déplacement interpolé a un décalage d’environ un relevé. Hors ligne et en salon, les trams sont simulés.

Le flux attribue des identifiants de bus à la ligne 7601. Le jeu représente ces véhicules par une [navette Navigône](https://www.tcl.fr/se-deplacer/navigone) sur la Saône. La coque suit le plan d’eau et passe sous les ponts. Les voitures anticipent les bus et les rames de tramway, avec une collision par caisse si elles ne freinent pas à temps. Les véhicules du flux suivent leur trajet même si un joueur les bloque.

Les feux suivent un cycle simulé de 40 secondes, commun aux pilotes du salon. Les voitures civiles utilisent le sens de circulation des voies, les STOP, les priorités et les cédez-le-passage rattachés au réseau. Sur une rue à double sens, un panneau B1 ne complète le réseau que si son extrémité est identifiable sur un seul tronçon court sans carrefour intermédiaire. Les feux sans rattachement clignotent en orange. `node scripts/check-signals.mjs --missing` donne les coordonnées des points à vérifier.

Les gabarits des petites rues s’adaptent aux façades mesurées. Lorsqu’une chaussée traverse encore le bas d’un bâtiment, une paroi reculée et un plafond referment la découpe. La caméra et la collision suivent le passage libéré. Deux tubes voisins se partagent la largeur disponible pour conserver leur paroi centrale. La grille du terrain est maintenue sous les trémies et ses sommets sont abaissés au contact des trottoirs. Les écarts de largeur, les raccords et les matériaux sont des approximations.

À distance, le jeu remplace les secteurs détaillés par les silhouettes simplifiées du terrain et des bâtiments. Les volumes secondaires et les arbres s’affichent jusqu’à environ 1,1 km et les plus grandes masses jusqu’à 1,8 km. La création des secteurs est répartie sur plusieurs images. Une téléportation peut encore provoquer un chargement visible.

## Ambiances

Dans **Échap → Réglages → Météo**, choisir Éclaircies, Couvert ou Pluie. Pour essayer les vitrines et les reflets à Bellecour, sélectionner Pluie, désactiver le cycle jour / nuit et régler l’heure sur 23 h. La touche **V** donne accès au pare-brise avec ses essuie-glaces. La météo agit sur le rendu et le son. L’adhérence reste identique.

### Lyon en direct

Dans **Échap → Réglages → Lyon en direct**, trois cases suivent la ville réelle :

- **Heure réelle** : le soleil du jeu se lève, culmine et se couche aux heures réelles du jour à Lyon. Le réglage d’heure et le cycle jour / nuit sont alors inactifs.
- **Météo réelle** : le temps observé est ramené aux trois ciels du jeu. Brouillard et neige apparaissent en ciel couvert.
- **Trafic réel** : la densité suit la charge habituelle de l’heure et du jour de la semaine, épaissie autour de la voiture là où la Métropole signale un trafic dense, saturé ou bloqué. Les états de trafic ne sont pas des comptages : le nombre de véhicules reste une estimation.

La nuit, la couronne de la tour Incity prend la couleur de l’indice de qualité de l’air prévu pour le lendemain, sur l’échelle Atmo à six classes, et son animation s’accélère quand l’air se dégrade. La pyramide du Crayon enchaîne cinq programmes de couleurs. L’indice vient du modèle européen CAMS et peut différer de l’indice officiel d’Atmo Auvergne-Rhône-Alpes.

Le navigateur n’interroge jamais ces services : il demande un résumé au serveur du jeu (`/api/live`), qui les consulte à son rythme, sans compte ni clé. Ouvert comme simple fichier, ou sans réponse du serveur, le jeu garde l’heure réelle, la charge habituelle de l’heure et un air « moyen ».

En conduite, **Ombres et haute résolution** active aussi les lumières de proximité, les ombres de contact et les reflets sur sol mouillé. Les reflets utilisent le contenu visible à l’écran et s’estompent sur les bords. La vue aérienne et le mode léger conservent les ondulations des cours d’eau et la couleur du ciel sans ce calcul.

## Conduite et score

**V** active le cockpit 3D. Le volant, les mains et les avant-bras suivent la direction. Le braquage visible est limité pour conserver les mains sur la jante. Le rétroviseur central montre le trafic derrière la voiture. Le cadran central montre le régime, le rapport et la vitesse. Les deux cadrans latéraux indiquent le freinage, l’accélération, les aides, les forces en G et la distance. La console de droite affiche la rue actuelle et le GPS.

Enchaîner les dépassements pour monter jusqu’à ×10. Un dépassement vaut 100 points, un passage serré 250 et le passage entre deux véhicules 500. Après quatre secondes sans dépassement, les points sont ajoutés au score. Un choc fait perdre le combo en cours. Les réglages et le record restent dans le stockage local du navigateur si celui-ci l’autorise. Changer d’adresse ou de navigateur peut changer le profil de sauvegarde.

Maintenir **F** pour revenir jusqu’à huit secondes en arrière à vitesse double. Relâcher pour reprendre la conduite. La position des véhicules, les mouvements des roues, les clignotants, le score et le combo sont restaurés. Le record personnel reste acquis. Replacer la voiture ou démarrer une session efface l’historique.

En bas de l’écran, le point indique la direction dans laquelle le corps du pilote est entraîné. Il devient orange en cas de glissement important. Les deux barres représentent la pression de freinage et l’accélérateur. Masquer cet affichage dans **Pause → Réglages → Forces et pédales**.

Les véhicules civils annoncent leurs changements de file 1,25 seconde à l’avance et allument leurs feux de détresse après un choc significatif. Le freinage intense peut entraîner des traces et de la fumée, notamment si les roues se bloquent après avoir coupé l’ABS.

Dans **Pause → Réglages → Inertie du volant**, laisser la case cochée pour un braquage progressif et un retour amorti au centre. Décocher pour transmettre immédiatement les commandes à la direction. Ce réglage s’applique au clavier, à la manette et au volant. Il est sauvegardé localement. Les limites de braquage à haute vitesse au clavier et à la manette restent actives dans les deux modes.

Dans **Pause → Réglages**, on peut couper l’ABS ou l’antipatinage et réduire la qualité graphique. Pour le volant, sélectionner le périphérique, repérer les axes qui réagissent, puis associer direction, accélérateur et frein. Centrer le volant, relâcher les pédales, lancer le calibrage, parcourir toute la course de chaque axe puis enregistrer. La pédale de frein maintient la voiture à l’arrêt. Utiliser S pour reculer au clavier. Le navigateur doit exposer les trois axes du même appareil. Le retour de force est hors de cette première version.

La voiture n’est plus tenue sur la chaussée par un mur invisible. Une bordure se franchit, un trottoir, une place ou un parc se traversent, avec moins d’adhérence et plus de traînée sur la terre. La caisse repose sur ses ressorts : elle suit le sol, encaisse une bordure et décolle sur une bosse ou au bord d’un mur. Les parois de tunnel, les bâtiments et les talus trop raides arrêtent la voiture.

Les glissières de voie rapide et les garde-corps de pont cèdent à partir de 27 m/s de vitesse totale (environ 97 km/h), même en diagonale. Un frottement avec moins de 7 m/s de vitesse vers le point de contact laisse la barrière en place. Les arbres cassent à partir de 12 à 30 m/s selon le tronc. Les panneaux, bancs, feux et poubelles ont leurs propres seuils. En balade solo, **F** restaure les objets détruits pendant la période rembobinée. Les quais de tram, leurs rampes, les abris et les véhicules TCL ont des volumes de collision distincts. Tomber dans le Rhône ou la Saône replace la voiture sur la dernière rue.

## Circulation, aides et ambiance

Les véhicules civils gardent leurs distances, se rabattent, cèdent le passage à droite ou à l’axe principal, s’arrêtent aux feux rouges et aux stops, et poursuivent leur route aux carrefours avec le clignotant. Un appel de phares (**E**) ou un coup de klaxon (**H**) demande au véhicule de devant de se rabattre ; sur une voie unique, il serre le trottoir. Les civils klaxonnent quand on les frôle, qu’on leur coupe la route, qu’on arrive à contresens ou après un choc.

**G** ouvre Google Street View dans un nouvel onglet, dans la même direction que la caméra du jeu, avec la même inclinaison et le même angle de champ. Street View n’a d’images que là où une voiture de prise de vue est passée et affiche un écran noir ailleurs : le point de vue est donc ramené au milieu de la rue publique la plus proche, celle où roule la voiture quand il y en a une à son niveau. En vue aérienne, l’onglet s’ouvre sur la rue la plus proche du lieu survolé. Le jeu se met en pause quand l’onglet prend la main.

### Radars et police

En balade libre, une quarantaine de radars tourelles bordent les grands axes : M6, M7, boulevard Laurent Bonnevay, périphérique nord, A42, A43 et les avenues à deux voies par sens. `src/radars.js` les place par règle à partir du réseau relevé, à droite de la chaussée, hors des tunnels, des ponts et des bretelles. La limitation contrôlée est celle du tronçon dans les données de la Métropole, avec la tolérance française de 5 km/h, puis 5 % au-delà de 100 km/h. À l’approche, une pastille rappelle la limitation et la distance ; elle ne signale que les radars de la chaussée où l’on roule, pas celui d’en face. Le premier se trouve sur la M7, 400 m après le départ par défaut.

Un flash (deux éclairs blancs et le double clic du boîtier) lance une patrouille. La voiture de police part 130 m derrière et suit la trajectoire réellement parcourue par le joueur : elle passe donc partout où il est passé. Elle rejoint d’abord à fond, plus vite que la voiture poursuivie, jusqu’à se coller derrière ; ensuite elle plafonne à 260 km/h et freine pour les virages. Elle est conduite, pas tirée sur un rail : elle vise un point un peu plus loin sur la trace, choisit parmi cinq lignes en travers de la chaussée la plus dégagée et slalome ainsi dans le trafic, pendant que les voitures qui vont dans son sens se rangent. Derrière un barrage de voitures elle attend ; si elle touche quand même une voiture, celle-ci est bousculée et sonnée comme par le joueur, et la patrouille perd de la vitesse. Les radars apparaissent sur la mini-carte. Une seconde voiture la rejoint après trente secondes ou un second flash. Gyrophares et sirène deux-tons s’entendent et se voient dans les rétroviseurs du cockpit ; dans les autres vues, un rétroviseur s’affiche en haut de l’écran pendant la poursuite.

- Rester à plus de 300 m pendant six secondes sème la patrouille : **+1 500** points.
- S’arrêter avec la police à moins de 17 m pendant deux secondes vaut une interpellation : le combo est perdu et **2 000** points sont retirés.
- Un contact avec une voiture de police compte comme un choc.

Les courses et les salons n’ont ni radars actifs ni patrouille. **Radars et police**, dans les réglages, les coupe aussi en balade libre.

Dans **Pause → Réglages** :

- **Antipatinage et stabilité** corrige aussi le lacet au-delà d’un certain angle de dérive. **Aide au contre-braquage** oriente les roues avant vers la trajectoire dès que l’arrière décroche, au clavier et à la manette. Les deux cochées, une glissade se rattrape presque seule. Sans l’antipatinage, la voiture dérive largement avant de revenir. Sans aucune des deux, elle part en tête-à-queue.
- **Densité du trafic** va de la ville vide à une circulation très dense. Le jeu remplit chaque voie séparément et donne la priorité à la route empruntée. Le réglage maximal correspond à **Très dense** en salon.
- **Cycle jour / nuit** fait défiler une journée en vingt minutes ; **Heure** fixe le moment. La nuit allume les lampadaires, les fenêtres et les phares.
- **Effets de vitesse** élargit progressivement le champ de vision, étire les bords de l’image et ajoute des filets d’air. La caméra recule à l’accélération et plonge au freinage. Le mouvement est plus discret en cockpit. Décochez cette option pour stabiliser le cadrage.

Les suspensions réagissent au revêtement, aux bordures, aux bosses et aux creux du profil de la route. Un freinage appuyé laisse des traces de pneus, plus sombres si l’ABS est coupé.

## Développement

Avec Node.js 22.12 ou 24 et npm, exécuter `npm ci`, puis `npm run dev`. Ouvrir l’URL locale indiquée par Vite.

- `npm test` vérifie la dynamique, la géométrie de la boucle et la conduite sur une partie du parcours, la connexion des axes, un virage à un carrefour, les collisions, les clignotants, le rembobinage et les combos, ainsi que le rattrapage des glissades, les suspensions, le GPS, les feux, les appels de phares, les klaxons et la tenue du trafic.
- `npm run build` prépare la version web dans `dist`. Les rues et les découpes du sol sont précalculées dans 3 024 fichiers compressés (environ 429 Mo sur disque). Le navigateur ne demande que les secteurs voisins. Le premier calcul prend plusieurs minutes. Les builds suivants réutilisent `.geo/streets` tant que les données et le générateur restent identiques.
- `node scripts/check-guidance.mjs` sonde les trois colonnes du ruban GPS sur les six courses et les itinéraires vers les 27 repères. Si le test rapide ne trouve aucune voie, la sonde interroge les triangles de la chaussée.
- Avec `npm run live` actif, `node scripts/check-transit.mjs` compare le mouvement et le cap des bus et trams sur six relevés successifs, sans sauvegarder les positions.
- Après le build, `npm run test:race` vérifie dans deux sessions Chrome le lien d’invitation, les options du salon, le trafic commun, le départ, la conduite, la succession de l’hôte et le retour au solo. `node scripts/test-race.mjs --server` répète le scénario sur le serveur autonome. La suite Node simule aussi le franchissement des portes sur les six tracés.
- Après changement des axes ou des modèles, relancer `node scripts/fit-streets.mjs --write` avant la compilation. Vérifier les découpes avec `node scripts/check-building-walls.mjs`. Les scripts `python scripts/lyon_enclosures.py` et `python scripts/shop-details.py` utilisent l’extrait OSM préparé par `lyon_sources.py` pour reconstruire les clôtures et les métadonnées commerciales.
- `npm run build:offline` produit le jeu autonome sans les fichiers de rues. En développement, en mode fichier ou si une tuile ne peut pas être chargée, le navigateur construit localement les rues.
- Les données préparées sont intégrées dans `src/map`. Pour les régénérer depuis les archives locales, `python scripts/lyon_refine.py` utilise le MNT, les tuiles existantes et les relevés LiDAR réduits à 1 m. `python scripts/bench-bearings.py` lit les orientations explicites des bancs dans `.geo/lyon.osm.pbf`. Sans orientation, le jeu estime la direction d’après les voies voisines.
- `npm run test:browser` teste le jeu compilé dans Chrome installé sur le PC. Les données de manette et de volant sont simulées.

## Contrôler la carte

- `npm run check:underpasses` recherche les murs ou les bordures qui coupent les voies inférieures, tunnels compris. `node scripts/check-guards.mjs` examine les glissières et les garde-corps.
- `npm run build` relit les tuiles compressées et les soutènements du jeu. Le contrôle découpe les faces contre les volumes des voies proches, y compris celles des tuiles voisines. Un obstacle solide dans les 2,2 m utiles ou une surface de chaussée dans le gabarit d’une autre voie fait échouer le build. Ce contrôle inclut les chevauchements latéraux, même hors tunnel. Les autres contacts de parois et de mobilier restent à examiner dans `.geo/street-audit.json`. Le cache compare les empreintes des fichiers. Pour tout recalculer, utiliser `npm run check:streets -- --force` après compilation.
- `node scripts/check-city-decks.mjs --json` détaille les ouvrages CityGML conservés ou remplacés. Le filtre compare des échantillons répartis par aire avec les positions et hauteurs des routes. Il peut se tromper sur des ouvrages très proches.
- Vérifier les raccords du pont Galliéni et du quai Docteur Gailleton avec `node --test test/path-decks.test.js test/urban.test.js test/architecture.test.js`. Pour le contrôle visuel, ouvrir `?s=698200181`, `?s=698200236`, `?s=698200278` puis `?s=490300310` dans le tunnel de Vivier-Merle.
- `npm run check:paths` contrôle les chemins, pistes cyclables et voies ferrées de 26 secteurs. `node scripts/check-decks.mjs` vérifie la séparation des niveaux aux croisements.
- `npm run check:map` balaie les virages aux carrefours, puis cherche les intersections entre la chaussée et les triangles du terrain sur cinq lignes par tronçon. Le premier contrôle parcourt des courbes entre axes avec un pas maximal de 30 cm, vérifie les contacts et les changements de hauteur supérieurs à 10 cm, et compare la voiture à la route. Il couvre les virages entre deux axes distincts avec des approches assez droites et longues dans le sens croissant des deux tracés. Les bretelles parallèles et les demi-tours demandent une vérification complémentaire.
- `npm run check:map` contrôle aussi la surface commune des chaussées (`scripts/check-surface.mjs`) : écart de hauteur le long de chaque couture entre deux rues, points sans chaussée ou couverts deux fois. Sans argument il échantillonne une tuile sur douze ; `node scripts/check-surface.mjs -331 -2753 150` examine un rayon autour d’un point.
- `node scripts/drive-review.mjs .tests/glissiere 500 "0-1:0,0" 0,0.12,0.28,0.47 3.32,22.5,115.2` reproduit le choc oblique sur la M7. Les trois derniers paramètres indiquent le décalage latéral en mètres, l’angle en degrés et la vitesse initiale en km/h.
- `node scripts/drive-review.mjs .tests/essai 1558,650 "0-2:1,0 2-3:0.4,0.5" 2.5,3` conduit la voiture selon un scénario (intervalle : gaz, direction, frein) depuis un point de la carte et enregistre une capture aux instants demandés.
- `npm run review:map -- .tests/essai at=1558,689 at=1558,689:25 at=1558,689g s=1480` ajoute des vues libres : aérienne à un point, à une autre distance, caméra de poursuite sur la rue la plus proche, ou à une position de route.
- `npm run review:map` lance Chrome avec Vite, vérifie les appuis des devantures et produit 25 captures à heure et position fixes dans `.tests/map/index.html`. Le trafic est désactivé sauf dans la vue `circulation`. La série couvre la pluie de jour et de nuit, le tunnel, les quais, les essuie-glaces et le mode léger.
- Avant une modification, lancer `npm run review:map -- .tests/before`. Après la modification, relancer `npm run review:map` pour activer le curseur avant/après. Pour un contrôle ciblé, utiliser par exemple `npm run review:map -- .tests/essai carrefour carrefour-sol confluence`. La variable d’environnement `MAP_BASELINE` permet de choisir un autre dossier de référence. Les captures restent locales.

Les véhicules sont à 84 % de leur taille initiale, y compris les volumes de collision. Les largeurs supplémentaires atteignent 42 cm par côté en ville et 12 cm sur voie rapide. Le champ de vision de base en poursuite passe à 51°. Les hauteurs des deux tubes routiers de la Croix-Rousse sont interpolées entre les portails pour éviter les remontées vers la colline.

## Régénérer les niveaux et les soutènements

Les données générées sous `src/map/` sont versionnées. Le build normal fonctionne sans les nuages de points. Pour recalculer la géométrie à partir des sources, travailler à la racine avec les extractions IGN et lyonnaises du projet dans `.geo/`.

1. Après modification des axes ou de `scripts/road-overrides.json`, lancer `python scripts/pack-lyon.py roads`. Les repères locaux sont en mètres vers l’est et le sud. Les altitudes sont en mètres NGF. Le fichier distingue les corrections de tracé, les profils estimés sous terre, les noms de tunnels et les points de passage du circuit. Pour un changement du seul ajustement vertical, `python scripts/lyon_decks.py --cached` réutilise le relevé des sections si les axes sont inchangés. Le solveur conserve les jonctions et distingue les recouvrements entre niveaux, même sans croisement des axes. Lorsque le tracé d’une bretelle convergente traverse le gabarit d’un tunnel, `scripts/lyon_portals.py` décale latéralement les points intérieurs du tube pour réserver la place des deux voies. Ce décalage est une estimation géométrique. Les écarts aux objectifs de hauteur figurent dans `.geo/decks-fit.json`.
2. Après modification des axes ou des bâtiments, recalculer les contraintes de largeur avec `node scripts/fit-streets.mjs --write`. Récupérer les deux couches PCRS avec `npm run fetch:pcrs` puis générer les profils avec `npm run generate:kerbs`. Lancer ensuite `node scripts/path-decks.mjs` pour les chemins, les tabliers partagés et les rails.
3. Définir `LYON_LIDAR` (par défaut `F:/lyon-lidar`). Si le dossier `survey-1m` manque, le produire avec `python scripts/lyon_survey.py --offline` à partir de l’index CRAIG et des dalles locales. Le calcul des berges utilise les dépendances Python de `lyon_profiles.py` et de `lyon_dem.py`.
4. Lancer `npm run generate:banks`. Sur les deux côtés des rues de surface éligibles, le générateur sonde le sol tous les 2 m au maximum. Il cherche une marche suivie d’un replat ou un niveau routier adjacent. Les retours non classés ne complètent le profil que si une chaussée supérieure le confirme. Les îlots entre sens opposés ont un profil bas distinct. Les hauteurs entre mesures restent des estimations. Examiner `.geo/banks-report.json`. Après un changement des seules altitudes routières, `node scripts/banks.mjs` peut réutiliser les coupes laser si les positions et normales correspondent.
5. Exécuter `npm test`, `npm run check:map`, `npm run check:paths` et `npm run build`. Le contrôle du build couvre tous les packs routiers et les soutènements. Les bâtiments, les chemins et le relief ont leurs propres contrôles. Les points de vue et les tests nommés servent uniquement à la vérification.

## Bordures et trottoirs

Le WFS de la Métropole fournit les [limites de voirie](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-limite-de-voirie) et les [pieds de façade](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-facade). Les deux extractions et leurs empreintes restent dans `.geo`. Pour reproduire le calcul hors ligne, utiliser `python scripts/fetch-pcrs.py --offline` puis la même commande avec `--facades`. Remplacer `--offline` par `--refresh` pour renouveler les pages.

Le générateur utilise NumPy, Shapely 2 et pyproj. Il recoupe les lignes Lambert-93 avec trois normales par tronçon. Une limite doit suivre la rue sur au moins deux coupes et rester compatible sur les deux tronçons d’un même sommet. L’altitude sert à vérifier le niveau. Une cote nulle ne valide jamais un franchissement. Les profils PCRS excluent les tunnels, ponts, voies rapides, voies privées et extrémités arrondies. Les deux fils d’eau doivent concorder pour réduire la largeur carrossable. Le bord extérieur de chaque trottoir est ajusté séparément, à partir de la voirie ou du soubassement. En cas de doute, le jeu conserve les largeurs antérieures. Le profil reste symétrique côté chaussée et le dévers réel n’est pas reproduit.

Le solveur distingue le décalage des débuts de ponts sur des axes parallèles et les bifurcations qui partagent un même nœud. Après le PCRS, `fit-margins.mjs` teste les emprises inclinées en 3D et répartit un retrait progressif entre les deux chaussées si elles se gênent. Un lacet secondaire très serré peut se réduire à une largeur de passage en file indienne. Cette approximation ne change ni le sens ni le nombre de voies du graphe. Les cas que cette étape seule ne résout pas sont comptés avant la découpe des carrefours. Le contrôle final examine les triangles réellement livrés.

Le navigateur reçoit uniquement les profils compressés en centimètres dans `src/map/kerbs.js` et `src/map/margins.js`. Les maillages précalculés, les roues et le GPS utilisent les mêmes sections. Les statistiques sont dans `.geo/kerbs-report.json`. Les quatre compteurs d’observations correspondent aux limites de voirie sans et avec altitude, puis aux façades sans et avec altitude. Tester les coupes synthétiques avec `python test/kerbs_test.py`.

## Régénérer le relevé des façades

Le relevé est intégré dans `src/map/facades.js`, `previous-survey.js` et `openings.js`. Sur les 58 199 murs mesurés directement, 37 810 reçoivent des ajustements propres aux travées et aux étages. Les textures sont dessinées par le jeu, sans distribuer de photographie. La [méthode de mesure et les limites](scripts/geo/facades.md) détaillent le redressement des vues obliques de la Métropole, l’estimation des parties masquées et la synthèse des fenêtres. Le relevé date de 2018 et ne fait pas appel à Google Street View.

1. `python scripts/geo/fetch_citygml.py --full` puis `python scripts/geo/survey_textures.py` rapatrient les maquettes CityGML et les planches de textures des neuf arrondissements (une vingtaine de gigaoctets sous `LYON_CITYGML`, `F:/lyon-citygml` par défaut).
2. `npm run survey:walls` liste les murs tels que le jeu les construit, dans leur repère et dans leur ordre (`F:/lyon-work/facades/walls`, ou `LYON_FACADES`).
3. `python scripts/geo/facade_index.py` indexe les contours texturés de la maquette. `python scripts/geo/facade_survey.py` redresse la photographie de chaque mur, y lit la couleur de l’enduit, les travées, les étages et la taille des fenêtres, puis accorde les murs d’un même bâtiment. `--sheet CLÉ` produit des planches comparant chaque photographie à son relevé.
4. `python scripts/geo/facade_pack.py` corrige l’éclairage selon l’orientation, réduit les couleurs à deux palettes et écrit `src/map/facades.js`.
5. Exécuter `python scripts/geo/facade_profiles.py --jobs 4`, puis `python scripts/geo/facade_openings.py` et `node scripts/facade-check.mjs` pour ajuster et vérifier les ouvertures.

Python 3 avec NumPy, SciPy, OpenCV et pyproj suffit. `node scripts/facade-review.mjs .tests/facades nom=x,z,distance,angle,inclinaison` photographie un îlot en vue rasante.

Les photographies obliques montrent surtout le haut des murs. Les étages cachés par les toits d’en face prolongent le rythme observé jusqu’au rez-de-chaussée. Un mur entièrement masqué reprend les proportions du reste du bâtiment, ou à défaut du bâtiment lisible le plus proche. Les bâtiments sans photographie, hors de Lyon, gardent les matériaux du quartier. Les références architecturales incluent les [fenêtres à meneaux du Vieux Lyon](https://www.patrimoine-lyon.org/secteur_unesco/situation-contexte/architecture-locale) et les [quais de Confluence](https://www.lyon-confluence.fr/fr/phase-1-des-rives-et-des-ambiances).

## Organisation

- `src/physics.js` et `src/chassis.js` calculent à 240 Hz les efforts du pneu, le transfert de charge, les suspensions et les aides. Chaque roue reçoit la hauteur et le type du sol à 120 Hz. Le châssis, le cockpit et les phares suivent le tangage et le roulis. Le regard pivote depuis le siège. Sur une rupture de pente les roues peuvent décoller. Un choc décentré ou un appui sur le flanc peut provoquer un tonneau. Le toit et les flancs prennent appui au sol, sans simulation du contact du toit avec un plafond. La touche **R** remet la voiture sur roues.
- `src/lyon.js` décode les tuiles de `src/map/` et `src/atlas.js` dessine le plan et la mini-carte.
- `src/cockpit.js` affiche l’habitacle dans une seconde scène Three.js et le reflet de la caméra arrière. `src/driver.js` anime le volant et les bras du pilote. `src/instruments.js` alimente les écrans du tableau de bord.
- `src/surface.js` donne la hauteur de la chaussée en tout point : chaque rue apporte son profil, la surface est leur moyenne pondérée, et les poids s’annulent là où une rue s’arrête. Deux rues qui se rejoignent tombent donc sur la même hauteur sans retouche à la main ; une rue sur un autre niveau est écartée par sa hauteur. `src/polygons.js` découpe des contours convexes en gardant, le long de chaque coupe, la rue qui se trouve de l’autre côté. `src/ground.js` répond à « qu’y a-t-il sous cette roue ? » : chaussée, trottoir ou terrain.
- `src/pavement.js` attribue chaque mètre carré de chaussée à une seule rue, découpe trottoirs et bordures contre toutes les chaussées voisines et pose les marquages sur la surface commune. `src/storefronts.js` recherche un mur porteur pour chaque commerce et écarte les supports discontinus ou trop proches de la route.
- `src/road.js` définit le tracé, les limites des voies et l’index des carrefours. `src/game.js` gère les véhicules civils et le score. `src/signals.js` rattache les feux, stops et cédez-le-passage aux rues et donne la couleur de chaque feu. `src/gps.js` calcule les itinéraires et `src/guide.js` les dessine sur la route.
- `src/collisions.js` simule les chocs entre rectangles orientés à 120 Hz dans le plan de la route. Les chocs contre les murs, les talus et le bord de la carte sont dans `src/game.js`. Les masses, la vitesse relative, le frottement et le point de contact déterminent les impulsions. La carrosserie reste rigide.
- `src/optics.js` termine la lumière de l’image en haute qualité, à partir de la couleur et de la profondeur : ombres du quartier, occlusion ambiante de près et de loin, halo, rayons de soleil, brume vers le soleil, exposition, courbe filmique et étalonnage. `src/shadows.js` dessine deux grandes cartes d’ombres (150 m et 520 m autour de la caméra) avec la passe d’ombres du moteur, sans les rattacher à une lumière : l’image est assombrie après coup, du rapport entre la lumière du ciel et celle du soleil, si bien qu’aucun matériau n’est modifié. Elles ne sont redessinées qu’une image sur 6 et sur 24. `src/glow.js` prépare le halo et les rayons sur des copies réduites de l’image. Le réglage **Ombres et haute résolution** coupe toute cette chaîne.
- `src/lights.js` relève à chaque image les sources proches de la caméra (24 lampadaires ou tubes de tunnel, 6 feux tricolores allumés, les phares de 7 voitures et les feux arrière de 3) et les confie à `src/optics.js`, qui ajoute leur lumière pixel par pixel d’après la profondeur et la pente de la surface : nappes au sol, murs et arbres éclairés, lueur verte ou rouge d’un feu. La hauteur de la lampe au-dessus du sol distingue le mât routier, qui jette un large cône vers le bas, de la lanterne de square, qui éclaire tout autour et moins loin. La lumière prise par l’air est sommée exactement le long de chaque ligne de visée : le cône d’un lampadaire part de l’ampoule, s’ouvre vers le sol et s’arrête au premier mur. Les lampes elles-mêmes sont de petites faces claires, pas des boules de lueur, et le halo reste discret.
- Une tuile de ville se construit par petites étapes, quelques millisecondes par image : le découpage du terrain le long des rues (`borderSteps`), la pose du sol (`surfaceSteps`), les bâtiments un par un (`architectureSteps`), le placement puis le dessin du mobilier (`fixtureSteps`, `furnitureSteps`). Les fonctions d’origine (`borders`, `surface`, `architecture`, `fixtures`, `furniture`) déroulent les mêmes étapes d’une traite pour les outils et les tests. Dans le jeu compilé, rues, relief et découpes viennent déjà des paquets précalculés par `scripts/bake-streets.mjs` ; le serveur de développement les recalcule, d’où des à-coups que le jeu compilé n’a pas.
- `src/far-look.js` habille le décor lointain, qui reste un seul maillage coloré par secteur : les murs des bâtiments portent des rangées de fenêtres dessinées par le matériau (travées de 2,7 m, étages de 3,05 m, éteintes le jour, un tiers allumées la nuit, fondues en teinte moyenne quand elles deviennent plus petites qu’un pixel), et un arbre est fait de deux à quatre masses de feuillage irrégulières au lieu d’un diamant. La vue aérienne centre désormais le quartier détaillé sur le point regardé, pas sur la caméra, et passe par la même chaîne de finition que les autres vues.
- `src/tree-model.js` construit chaque arbre à partir de sa hauteur et de son envergure relevées : tronc évasé au pied, charpentières qui quittent le fût, et un houppier de six à dix touffes de feuilles réparties en spirale dans sa hauteur, chacune avec sa taille et sa teinte ; le rapport envergure/hauteur donne un port élancé, arrondi ou étalé. `src/foliage.js` dessine la touffe (un petit cœur sombre et vingt plaques de feuilles au contour déchiqueté, qui laissent passer le ciel) et l’éclaire comme un volume : les feuilles se cachent le ciel les unes aux autres, la lumière contourne la touffe et en traverse une partie par l’arrière, et les arbres reçoivent les ombres. L’eau de `src/terrain.js` tire l’inclinaison de son miroir de la pente d’une surface de vagues (houle, clapot, rides), reflète le ciel de l’heure selon l’angle du regard et porte le sillage scintillant du soleil.
- `src/sky.js` dessine le ciel sur un dôme qui suit la caméra : dégradé de l’heure, bande chaude et ceinture rose du crépuscule, lune, Voie lactée et étoiles tirées au hasard dans les cases d’un cube, sans alignement. Les nuages sont un volume : une couche de cumulus entre 1 500 m et 3 100 m, semée par une carte du temps, érodée par un bruit cellulaire 3D calculé au chargement, puis parcourue le long de chaque ligne de visée avec ombrage par l’épaisseur traversée et diffusion vers l’avant. La chaîne reprend, en version allégée, celle que décrit [Cloud Lab](https://github.com/lovisdotio/cloud-lab) de Lovis Odin, sans en reprendre le code. Le résultat est gardé dans une carte de l’hémisphère, redessinée par bandes d’une image à l’autre, si bien que le ciel coûte une lecture de texture par pixel.
- `src/radars.js` place les radars et mesure la vitesse au passage de leur ligne. `src/police.js` conduit les voitures de patrouille le long de la trace du joueur et décide de l’issue de la poursuite. `src/police-view.js` affiche les mâts, les voitures, leurs gyrophares et le rétroviseur des vues extérieures. `src/streetview.js` construit le lien Street View.
- `src/flashback.js` conserve les états récents de la simulation. Les particules de `src/effects.js` ont une durée de vie indépendante de cet historique.
- `src/view.js`, `graphics.js`, `scenery.js` et `cars.js` construisent et affichent la scène. `src/survey.js` décode le relevé des façades et `src/facades.js` les dessine dans un seul matériau par tuile.
- `src/main.js` relie la simulation aux commandes, au son et aux instruments.

Les rasters LiDAR lus par `scripts/lyon_dem.py` et les maquettes CityGML lues par `scripts/lyon_monuments.py` s’obtiennent avec `python scripts/geo/fetch_dem.py` et `python scripts/geo/fetch_citygml.py --full`. Ils écrivent dans `F:/lyon-lidar` et `F:/lyon-citygml`, ou dans les dossiers donnés par `LYON_LIDAR` et `LYON_CITYGML`.

Les [crédits audio](public/licences/audio.txt) et les avis de licence de Three.js, de fflate et des polices Barlow sont dans `public/licences`. Dans le jeu compilé, ils sont regroupés dans `licences`.
