# Conduire à Lyon

Double-cliquer sur **Jouer-Lyon.cmd** à la racine du dossier Lyon. Après le chargement, la voiture est sur le pont de la Guillotière, face à la Presqu’île. Pour un premier essai, passer en **cockpit avec C**, puis appuyer **deux fois sur T**. Regarder à droite à la souris pour voir la berge et le rétroviseur. **X** ramène le regard au centre.

## En route

| Action | Clavier et souris | Manette de type Xbox |
|---|---|---|
| Accélérer et freiner | Z et S, W et S ou flèches haut et bas | RT et LT |
| Reculer | Maintenir le frein à l’arrêt | Maintenir LT à l’arrêt |
| Tourner | Q et D, A et D ou flèches gauche et droite | Stick gauche |
| Frein à main et klaxon | Espace et K | A et clic stick gauche |
| Changer de caméra | C, ou Maj + C dans l’autre sens | Y |
| Tourner la tête | Souris, clic droit maintenu en vue extérieure | Stick droit |
| Recentrer, regarder derrière | X ou clic du milieu, Maj pour regarder derrière | Clic stick droit, RB pour regarder derrière |
| Régler la hauteur et le recul du siège | Page haut et Page bas, Début et Fin | Menu des réglages |
| Régler le champ en cockpit ou la distance en poursuite | Molette | Réglages du cockpit |
| Replacer la voiture | R | B |
| Pause et choix du départ | Échap ou P, M pour le parcours | Menu et View |
| Changer d’ambiance | T | Croix droite |
| Passer en caméra libre ou revenir à la voiture | F | Croix haut |

**F1** ouvre les trois pages d’aide. **O** ouvre les réglages. Cliquer sur les lignes et les flèches ou utiliser le clavier, la molette ou la croix directionnelle. Entrée ou A valide, Échap ou B remonte d’un niveau. La pause suspend la dynamique. **H** masque ou rétablit les instruments.

## Carte et destination

**M** ou **Échap → Carte et trajet** ouvre la carte des 58 communes. Zoomer à la molette autour du pointeur et déplacer la carte en maintenant le bouton gauche. Un clic du milieu ou le bouton **Recentrer** recadre le trajet ou le point de départ.

**Maj + clic gauche** sur une rue téléporte directement la voiture. On peut aussi cliquer normalement puis choisir **Téléporter la voiture**, appuyer sur **T** dans la carte ou utiliser le bouton **X** de la manette. Le jeu charge le secteur, cherche une chaussée libre sous les quatre roues et oriente la voiture dans le sens d’arrivée. Si aucune position ne convient, le véhicule reste à son emplacement précédent. **R** ramène à la dernière téléportation réussie jusqu’au choix d’un départ rapide.

**Cliquer sur une rue** pour calculer un trajet depuis la voiture. La ligne turquoise suit le réseau routier et indique la distance restante. Cliquer ailleurs pour changer de destination. **Entrée** ou **Conduire** revient au volant avec le tracé sur la mini-carte. **F** ou **Survoler** permet de voir le point d’arrivée en caméra libre, sans déplacer la voiture. Appuyer à nouveau sur **F** pour revenir. **Suppr** ou **Effacer** retire le trajet.

Les départs rapides **1 à 4** et les quatre lignes de gauche replacent la voiture sur l’axe Gambetta–Bellecour et annulent le trajet personnalisé. L’itinéraire est une aide à la conduite manuelle. Le calcul local tient compte des sens de circulation et des interdictions de tourner disponibles. Il vise la chaussée accessible la plus proche dans un rayon de 500 m. Si le conducteur s’écarte de plus de 30 m, le trajet est recalculé. Certaines routes, collisions et restrictions sont encore approximatives hors du secteur détaillé.

## Panoramas

En jeu, **F6** place la caméra au-dessus de l’esplanade de Fourvière et **F7** au-dessus du jardin des Curiosités. Les deux vues regardent vers la Part-Dieu. **F** revient à la voiture.

Les niveaux de détail du bâti vont jusqu’à 7,6 km et ceux du relief jusqu’à 12,5 km, suivant l’emprise disponible. Les distances sont mesurées depuis les limites de chaque groupe de maillages. Le photomaillage de comparaison reste indépendant. Pour reconstruire ces données après l’assemblage, lancer `python Outils/ville/horizon.py` avec les dalles sources de `Cache/terrain/meshes` et le contenu du jeu. Inclure `Territoire/horizon.json` et `Territoire/horizon/` dans le même paquet que la ville. Sans ce catalogue le chargement de proximité reste utilisable.

## Caméra libre

**F** ou **Échap → Caméra libre** libère la caméra. Utiliser ZQSD ou les flèches pour se déplacer, la souris pour viser, Espace et Ctrl pour monter et descendre. Maj accélère et Alt ralentit. La molette règle la vitesse, clic droit et molette règlent le champ. **V** alterne entre la ville reconstruite et le photomaillage de comparaison. **B au clavier** lance un suivi expérimental du parcours qui ignore les feux.

## Image et pilotage

- Commencer avec la direction équilibrée. Choisir la réponse vive pour accélérer le braquage, ou souple pour les corrections fines. La zone morte du stick est réglable.
- La souris est libre en cockpit par défaut. On peut exiger le clic droit, inverser l’axe vertical, ajuster la sensibilité et déplacer le siège. Les préférences sont locales dans la section `Rives.Preferences` des réglages utilisateur Unreal.
- L’interface utilise la définition de la fenêtre. La qualité Équilibré règle la résolution interne de la 3D selon la taille de l’écran. Natif rend la scène à 100 %. Fluidité allège le rendu. Le menu permet de repasser en fenêtre.
- Les trois miroirs en cockpit utilisent des caméras arrière individuelles. Ils visent 30 Hz par défaut, au choix 15, 30, 60 Hz ou désactivés. Seuls les miroirs dans le champ sont actualisés. La portée est limitée à 520 m et la voiture est exclue des captures. Les angles sont fixes par rapport à la carrosserie.
- L’ambiance Soir allume les phares et 81 foyers sur le secteur détaillé. Le pont en compte 20, le mobilier urbain 40, les berges 17 et l’Hôtel-Dieu 4. Les positions proviennent des modèles. Les intensités et les cônes sont estimés et les sources de rue ne projettent pas d’ombres individuelles. La couverture reste locale.

## Vérifications reproductibles

Depuis la racine du projet sur Windows, avec Unreal 5.9 et les données de territoire locales. Fermer le jeu avant de recompiler.

```powershell
$profil = @('-LyonDistance=.63','-NoLyonNatif','-NoLyonPCG')
.\Outils\Moteur.ps1 compiler
.\Outils\Moteur.ps1 commandes -Options $profil
.\Outils\Moteur.ps1 test -Options $profil
New-Item -ItemType Directory -Force Jeu\Saved\Prises | Out-Null
Copy-Item Documentation\prises-interface.json Jeu\Saved\Prises\definitif.json
Copy-Item Documentation\prises-scintillement.json Jeu\Saved\Prises\reference.json
$prise = $profil + @('-LyonCapture','-UseFixedTimeStep','-FPS=60','-LyonTimeout=360')
$env:LYON_LARGEUR='1920'
$env:LYON_HAUTEUR='1080'
.\Outils\Moteur.ps1 capture -Options ($prise + @('-LyonNom=Interface','-LyonSerie=definitif','-LyonFrames=62'))
$env:LYON_LARGEUR='1600'
$env:LYON_HAUTEUR='900'
.\Outils\Moteur.ps1 capture -Options ($prise + @('-LyonNom=Bilan','-LyonSerie=reference','-LyonFrames=38'))
```

Les PNG se trouvent dans `Jeu/Saved/Lyon`. Dans l’environnement SIG, `python Outils/ville/scintillement.py Bilan` mesure les écarts de luminance de chaque vue fixe. Les images du quai sont mesurées au-dessus du reflet animé de l’eau. La sonde de commandes injecte des événements dans Unreal. Elle vérifie les transitions et la réponse logicielle. La latence physique des périphériques et de l’écran reste à mesurer. Le banc de dynamique à 30 km/h passe de 163 à 108 ms pour atteindre la moitié du braquage au clavier et de 121 à 71 ms en entrée analogique maximale.

L’ancien raccourci F1 d’Unreal pouvait déclencher le rendu filaire. Le jeu le réserve à l’aide. Les surfaces superposées, les détails plus fins qu’un pixel et les ombres virtuelles sont à surveiller séparément. Le mode Development conserve les diagnostics. Un avertissement de saturation de la file des ombres virtuelles subsiste ponctuellement au changement de vue. Les grandes sections sont découpées par défaut à 118 m. L’option `-LyonCellules=0` permet une comparaison sans découpage.

Pour transférer cette version, garder ensemble le code, les matériaux et tout `Jeu/Content/Territoire`, dont `plan.pln`, `guidage.nav`, `communes.json`, les paquets de la berline et les fichiers `eclairage-*.json`. Le plan se régénère avec `Outils/ville/plan_conduite.py` depuis le cache SIG. Le graphe se régénère après le plan avec `Outils/ville/guidage.py` depuis `Cache/reseau`. Le générateur `Outils/ville/assembler.py mobilier rhone hotel` extrait les optiques et regroupe les foyers proches sur les couronnes. Les gros fichiers restent hors Git. Ne pas suivre la jonction du laboratoire `Cache/Essais-Conduite/Jeu/Content` lors d’une copie du cache. Elle pointe sur le contenu du projet principal.
