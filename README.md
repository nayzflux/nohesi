# Rhône Rush

Jeu de conduite solo sur une carte de Lyon et des communes voisines de 174 km², avec une boucle de 32,75 km. La Porsche 911 GT3 RS, le trafic et les décors sont modélisés dans Three.js. Le moteur associe le ralenti enregistré d’une 911 Carrera S aux montées en régime d’une GT3 RS. Le mixage combine les échantillons de chocs avec des bruits synthétisés de roulement, de freinage et de dérapage. Un clic ou une touche du clavier active le son si le navigateur bloque la lecture automatique.

## Jouer

Ouvrir `dist/index.html` dans un navigateur PC compatible WebGL 2 en gardant le dossier `assets` à côté. Avec l’archive ZIP, extraire tout le dossier avant d’ouvrir le fichier.

| Action | Clavier | Manette standard |
| --- | --- | --- |
| Accélérer | Z, W ou ↑ | RT |
| Freiner puis reculer à l’arrêt | S ou ↓ | LT |
| Tourner | Q, A, D ou ← → | Stick gauche |
| Changer de vue | C | Y |
| Entrer dans le cockpit ou revenir en poursuite | V | Y pour faire défiler les vues |
| Ouvrir le plan de Lyon | T | Icône du plan à l’écran |
| Vue aérienne en pause | B, glisser pour tourner, molette pour zoomer | Icône appareil photo |
| Orienter la caméra | Glisser la souris, X pour regarder derrière | Stick droit |
| Appel de phares | E | RB |
| Klaxon | Maintenir H | A |
| Rembobiner | Maintenir F | Maintenir LB |
| Replacer la voiture | R | X |
| Pause et réglages | Échap ou P | Start |
| Couper le son | M | Bouton à l’écran |

## Explorer Lyon

**T** ou **Pause → Plan** affiche la carte orientée au nord. Le cercle vert marque la position actuelle. Cliquer sur le nom d’un des 27 repères démarre une nouvelle session à cet endroit et conserve le record. La session s’ouvre par défaut au parking du Jardin des Curiosités. La commande « Nouvelle session » ramène au dernier départ choisi. La mini-carte tourne avec la voiture et surligne l’axe actuel.

Le plan se zoome à la molette et se déplace en le faisant glisser. Un clic n’importe où choisit la rue la plus proche. **S’y téléporter** y démarre une session. **Guider (GPS)** calcule un itinéraire qui respecte les sens uniques : un ruban fléché apparaît sur la chaussée, le tracé s’affiche sur la mini-carte et la prochaine direction est annoncée sous celle-ci. L’itinéraire est recalculé si on le quitte. **Arrêter le guidage** l’efface.

La boucle principale suit le quai Perrache, Fourvière, la M6, le périphérique nord et Laurent-Bonnevay, puis revient par Gerland et le pont Pasteur. On peut bifurquer vers les quais de Saône et du Rhône, Bellecour, le cours Gambetta, l’avenue Jean Jaurès, la rue Garibaldi et les boulevards des Belges et Stalingrad.

Les chaussées viennent de la BD TOPO IGN. Le relief associe le MNT de la Métropole au RGE ALTI et aux retours LiDAR 2023 classés comme sol. Les triangles de la grille de 2 m sont redécoupés au bord des rues de surface. Les ponts et tunnels gardent leurs propres niveaux. Le centre utilise les maquettes 2018, complétées par des emprises OpenStreetMap et des hauteurs issues notamment du MNS. Les façades sont dessinées par le jeu d’après un relevé des photographies de 2018 : nombre et position des travées et des étages, taille des fenêtres, couleur de l’enduit et de la toiture. Hors des neuf arrondissements, elles gardent les détails stylisés par quartier. Le mobilier reste stylisé. Les largeurs, pentes et raccords sont adaptés pour le jeu. Certaines rues et certains ouvrages peuvent être incomplets. Voir les [crédits cartographiques](public/licences/lyon.txt) et la [fiche de reprise](HANDOFF-LYON.md).

Pour afficher les positions TCL disponibles, exécuter `npm run build` puis `npm run live` avec la configuration locale décrite dans la fiche de reprise. Le ZIP fonctionne hors ligne avec des trams simulés.

## Ambiances

Dans **Échap → Réglages → Météo**, choisir Éclaircies, Couvert ou Pluie. Pour essayer les vitrines et les reflets à Bellecour, sélectionner Pluie, désactiver le cycle jour / nuit et régler l’heure sur 23 h. La touche **V** donne accès au pare-brise avec ses essuie-glaces. La météo agit sur le rendu et le son. L’adhérence reste identique.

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

Les glissières de voie rapide et les garde-corps de pont cèdent à partir de 27 m/s de vitesse totale (environ 97 km/h), même en diagonale. Un frottement avec moins de 7 m/s de vitesse vers le point de contact laisse la barrière en place. Les arbres cassent à partir de 12 à 30 m/s selon le tronc. Les panneaux, bancs, feux et poubelles ont leurs propres seuils. **F** restaure les objets détruits. Les quais de tram, leurs rampes, les abris et les véhicules TCL ont des volumes de collision distincts. Tomber dans le Rhône ou la Saône replace la voiture sur la dernière rue.

## Circulation, aides et ambiance

Les véhicules civils gardent leurs distances, se rabattent, cèdent le passage à droite ou à l’axe principal, s’arrêtent aux feux rouges et aux stops, et poursuivent leur route aux carrefours avec le clignotant. Un appel de phares (**E**) ou un coup de klaxon (**H**) demande au véhicule de devant de se rabattre ; sur une voie unique, il serre le trottoir. Les civils klaxonnent quand on les frôle, qu’on leur coupe la route, qu’on arrive à contresens ou après un choc.

Dans **Pause → Réglages** :

- **Antipatinage et stabilité** corrige aussi le lacet au-delà d’un certain angle de dérive. **Aide au contre-braquage** oriente les roues avant vers la trajectoire dès que l’arrière décroche, au clavier et à la manette. Les deux cochées, une glissade se rattrape presque seule. Sans l’antipatinage, la voiture dérive largement avant de revenir. Sans aucune des deux, elle part en tête-à-queue.
- **Densité du trafic** va de la ville vide au double de la circulation normale.
- **Cycle jour / nuit** fait défiler une journée en vingt minutes ; **Heure** fixe le moment. La nuit allume les lampadaires, les fenêtres et les phares.
- **Effets de vitesse** étire les bords de l’image, ajoute des filets d’air et assombrit les coins à haute vitesse.

Les suspensions réagissent au revêtement, aux bordures, aux bosses et aux creux du profil de la route. Un freinage appuyé laisse des traces de pneus, plus sombres si l’ABS est coupé.

## Développement

Avec Node.js 22.12 ou 24 et npm, exécuter `npm ci`, puis `npm run dev`. Ouvrir l’URL locale indiquée par Vite.

- `npm test` vérifie la dynamique, la géométrie de la boucle et la conduite sur une partie du parcours, la connexion des axes, un virage à un carrefour, les collisions, les clignotants, le rembobinage et les combos, ainsi que le rattrapage des glissades, les suspensions, le GPS, les feux, les appels de phares, les klaxons et la tenue du trafic.
- `npm run build` prépare la version web dans `dist`. Les rues et les découpes du sol sont précalculées dans 3 024 fichiers compressés (environ 429 Mo sur disque). Le navigateur ne demande que les secteurs voisins. Le premier calcul prend plusieurs minutes. Les builds suivants réutilisent `.geo/streets` tant que les données et le générateur restent identiques.
- `npm run build:offline` produit le jeu autonome sans les fichiers de rues. En développement, en mode fichier ou si une tuile ne peut pas être chargée, le navigateur construit localement les rues.
- Les données préparées sont intégrées dans `src/map`. Pour les régénérer depuis les archives locales, `python scripts/lyon_refine.py` utilise le MNT, les tuiles existantes et les relevés LiDAR réduits à 1 m. `python scripts/bench-bearings.py` lit les orientations explicites des bancs dans `.geo/lyon.osm.pbf`. Sans orientation, le jeu estime la direction d’après les voies voisines.
- `npm run test:browser` teste le jeu compilé dans Chrome installé sur le PC. Les données de manette et de volant sont simulées.

## Contrôler la carte

- `npm run check:underpasses` recherche les murs ou les bordures qui coupent les voies inférieures, tunnels compris. `node scripts/check-guards.mjs` examine les glissières et les garde-corps.
- `npm run check:paths` contrôle les chemins, pistes cyclables et voies ferrées de 26 secteurs. `node scripts/check-decks.mjs` vérifie la séparation des niveaux aux croisements.
- `npm run check:map` balaie les virages aux carrefours, puis cherche les intersections entre la chaussée et les triangles du terrain sur cinq lignes par tronçon. Le premier contrôle parcourt des courbes entre axes avec un pas maximal de 30 cm, vérifie les contacts et les changements de hauteur supérieurs à 10 cm, et compare la voiture à la route. Il couvre les virages entre deux axes distincts avec des approches assez droites et longues dans le sens croissant des deux tracés. Les bretelles parallèles et les demi-tours demandent une vérification complémentaire.
- `npm run check:map` contrôle aussi la surface commune des chaussées (`scripts/check-surface.mjs`) : écart de hauteur le long de chaque couture entre deux rues, points sans chaussée ou couverts deux fois. Sans argument il échantillonne une tuile sur douze ; `node scripts/check-surface.mjs -331 -2753 150` examine un rayon autour d’un point.
- `node scripts/drive-review.mjs .tests/glissiere 500 "0-1:0,0" 0,0.12,0.28,0.47 3.32,22.5,115.2` reproduit le choc oblique sur la M7. Les trois derniers paramètres indiquent le décalage latéral en mètres, l’angle en degrés et la vitesse initiale en km/h.
- `node scripts/drive-review.mjs .tests/essai 1558,650 "0-2:1,0 2-3:0.4,0.5" 2.5,3` conduit la voiture selon un scénario (intervalle : gaz, direction, frein) depuis un point de la carte et enregistre une capture aux instants demandés.
- `npm run review:map -- .tests/essai at=1558,689 at=1558,689:25 at=1558,689g s=1480` ajoute des vues libres : aérienne à un point, à une autre distance, caméra de poursuite sur la rue la plus proche, ou à une position de route.
- `npm run review:map` lance Chrome avec Vite, vérifie les appuis des devantures et produit 25 captures à heure et position fixes dans `.tests/map/index.html`. Le trafic est désactivé sauf dans la vue `circulation`. La série couvre la pluie de jour et de nuit, le tunnel, les quais, les essuie-glaces et le mode léger.
- Avant une modification, lancer `npm run review:map -- .tests/before`. Après la modification, relancer `npm run review:map` pour activer le curseur avant/après. Pour un contrôle ciblé, utiliser par exemple `npm run review:map -- .tests/essai carrefour carrefour-sol confluence`. La variable d’environnement `MAP_BASELINE` permet de choisir un autre dossier de référence. Les captures restent locales.

Les véhicules sont à 84 % de leur taille initiale, y compris les volumes de collision. Les largeurs supplémentaires atteignent 42 cm par côté en ville et 12 cm sur voie rapide. Le champ de vision de base en poursuite passe à 51°. Les hauteurs des deux tubes routiers de la Croix-Rousse sont interpolées entre les portails pour éviter les remontées vers la colline.

## Régénérer le relevé des façades

Le relevé est déjà intégré dans `src/map/facades.js` (environ 2 Mo) pour le jeu hors ligne. Aucune photographie n’est distribuée : le jeu ne reçoit que quelques octets par mur et les dessine lui-même, de jour comme de nuit.

1. `python scripts/geo/fetch_citygml.py --full` puis `python scripts/geo/survey_textures.py` rapatrient les maquettes CityGML et les planches de textures des neuf arrondissements (une vingtaine de gigaoctets sous `LYON_CITYGML`, `F:/lyon-citygml` par défaut).
2. `npm run survey:walls` liste les murs tels que le jeu les construit, dans leur repère et dans leur ordre (`F:/lyon-work/facades/walls`, ou `LYON_FACADES`).
3. `python scripts/geo/facade_index.py` indexe les contours texturés de la maquette. `python scripts/geo/facade_survey.py` redresse la photographie de chaque mur, y lit la couleur de l’enduit, les travées, les étages et la taille des fenêtres, puis accorde les murs d’un même bâtiment. `--sheet CLÉ` produit des planches comparant chaque photographie à son relevé.
4. `python scripts/geo/facade_pack.py` corrige l’éclairage selon l’orientation, réduit les couleurs à deux palettes et écrit `src/map/facades.js`.

Python 3 avec NumPy, SciPy, OpenCV et pyproj suffit. `node scripts/facade-review.mjs .tests/facades nom=x,z,distance,angle,inclinaison` photographie un îlot en vue rasante.

Les photographies obliques montrent surtout le haut des murs. Les étages cachés par les toits d’en face prolongent le rythme observé jusqu’au rez-de-chaussée. Un mur entièrement masqué reprend les proportions du reste du bâtiment, ou à défaut du bâtiment lisible le plus proche. Les bâtiments sans photographie, hors de Lyon, gardent les matériaux du quartier. Les références architecturales incluent les [fenêtres à meneaux du Vieux Lyon](https://www.patrimoine-lyon.org/secteur_unesco/situation-contexte/architecture-locale) et les [quais de Confluence](https://www.lyon-confluence.fr/fr/phase-1-des-rives-et-des-ambiances).

## Organisation

- `src/physics.js` calcule la dynamique à 240 Hz, le patinage, les transferts de charge, les suspensions et les aides. Le modèle tient compte de la pente longitudinale et reste à affiner par essais de conduite.
- `src/lyon.js` décode les tuiles de `src/map/` et `src/atlas.js` dessine le plan et la mini-carte.
- `src/cockpit.js` affiche l’habitacle dans une seconde scène Three.js et le reflet de la caméra arrière. `src/driver.js` anime le volant et les bras du pilote. `src/instruments.js` alimente les écrans du tableau de bord.
- `src/surface.js` donne la hauteur de la chaussée en tout point : chaque rue apporte son profil, la surface est leur moyenne pondérée, et les poids s’annulent là où une rue s’arrête. Deux rues qui se rejoignent tombent donc sur la même hauteur sans retouche à la main ; une rue sur un autre niveau est écartée par sa hauteur. `src/polygons.js` découpe des contours convexes en gardant, le long de chaque coupe, la rue qui se trouve de l’autre côté. `src/ground.js` répond à « qu’y a-t-il sous cette roue ? » : chaussée, trottoir ou terrain.
- `src/pavement.js` attribue chaque mètre carré de chaussée à une seule rue, découpe trottoirs et bordures contre toutes les chaussées voisines et pose les marquages sur la surface commune. `src/storefronts.js` recherche un mur porteur pour chaque commerce et écarte les supports discontinus ou trop proches de la route.
- `src/road.js` définit le tracé, les limites des voies et l’index des carrefours. `src/game.js` gère les véhicules civils et le score. `src/signals.js` rattache les feux, stops et cédez-le-passage aux rues et donne la couleur de chaque feu. `src/gps.js` calcule les itinéraires et `src/guide.js` les dessine sur la route.
- `src/collisions.js` simule les chocs entre rectangles orientés à 120 Hz dans le plan de la route. Les chocs contre les murs, les talus et le bord de la carte sont dans `src/game.js`, avec la suspension verticale. Les masses, la vitesse relative, le frottement et le point de contact déterminent les impulsions. La carrosserie reste rigide.
- `src/flashback.js` conserve les états récents de la simulation. Les particules de `src/effects.js` ont une durée de vie indépendante de cet historique.
- `src/view.js`, `graphics.js`, `scenery.js` et `cars.js` construisent et affichent la scène. `src/survey.js` décode le relevé des façades et `src/facades.js` les dessine dans un seul matériau par tuile.
- `src/main.js` relie la simulation aux commandes, au son et aux instruments.

Les rasters LiDAR lus par `scripts/lyon_dem.py` et les maquettes CityGML lues par `scripts/lyon_monuments.py` s’obtiennent avec `python scripts/geo/fetch_dem.py` et `python scripts/geo/fetch_citygml.py --full`. Ils écrivent dans `F:/lyon-lidar` et `F:/lyon-citygml`, ou dans les dossiers donnés par `LYON_LIDAR` et `LYON_CITYGML`.

Les [crédits audio](public/licences/audio.txt) et les avis de licence de Three.js, de fflate et des polices Barlow sont dans `public/licences`. Dans le jeu compilé, ils sont regroupés dans `licences`.
