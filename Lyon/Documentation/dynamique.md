# Conduite de la berline

La berline emploie la géométrie du modèle original du projet. Les valeurs de masse, de motorisation, de pneus et d’assistance sont des choix de conception pour le jeu. Les résultats ci-dessous décrivent une simulation.

## Fichiers et unités

- `Jeu/Source/Rives/Dynamique.h` expose `Lyon::FConduite`. Le moteur Unreal possède cette structure et la met à jour depuis le thread de jeu.
- `Jeu/Source/Rives/Dynamique.cpp` fonctionne en C++20 sans bibliothèque externe. Le calcul se fait en double précision, à 240 pas par seconde. Une image de 200 ms provoque 48 sous-pas. Une interruption de plus de 250 ms est plafonnée afin de borner le rattrapage.
- `X` et `Y` sont en mètres au milieu de l’empattement, vers l’est et le sud respectivement. Un cap nul vise l’est. La position dans la scène Unreal s’obtient en multipliant par 100. Toutes les valeurs angulaires sont exprimées en radians, sauf `Rpm` en tours/minute.
- Le signe positif correspond à un braquage à droite, une vitesse latérale à droite, un lacet à droite, un roulis qui baisse le côté droit ou un tangage qui lève l’avant. `Roue` cumule l’angle moyen de roulement, positif en marche avant.
- `Vitesse` est la composante longitudinale signée en mètres/seconde. Pour afficher la vitesse totale en km/h, utiliser `3.6 * std::hypot(Vitesse, Lateral)`.
- Une réinitialisation complète se fait par affectation de `Lyon::FConduite{}`, puis des coordonnées et du cap. Elle remet à zéro le temps résiduel, les filtres de pédale, les ressorts de caisse et la boîte.

## Commandes

```cpp
Lyon::FConduite autoLyon;
autoLyon.Avancer(dt, gaz, frein, direction, freinMain, pente, humidite, stick);
autoLyon.Choc(nx, ny);
```

- Les deux pédales et l’humidité sont comprises entre 0 et 1. La direction varie de −1 à +1. Le mode stick applique une zone morte de 6,5 % et une réponse progressive. Le mode clavier filtre l’entrée binaire, avec un rappel plus rapide à la libération. Le braquage maximal de 32° diminue avec la vitesse.
- La pédale opposée au sens de marche freine. Maintenue à l’arrêt au-delà de 22 %, elle engage la marche arrière après 0,40 s ou la marche avant après 0,14 s. L’autre pédale doit être relâchée et le frein à main desserré. Le frein à main bloque progressivement l’essieu arrière. À l’arrêt, le frein automatique évite le recul au démarrage en côte.
- La pente longitudinale est positive dans la montée vers l’avant de la voiture. La mesurer par exemple avec `atan2(altitudeAvant - altitudeArriere, 2.85)` en mètres. Utiliser une mesure cohérente au niveau du tablier et des voies surélevées.
- `Choc` attend une normale horizontale dirigée de l’obstacle vers la voiture. La restitution par défaut vaut 0,08. Le modèle amortit le lacet et l’impulsion tangentielle. La détection du contact et la correction de position appartiennent à l’intégration moteur.
- `Charge` et `Glisse` fournissent des signaux continus entre 0 et 1 pour le son et les effets. `Rapport` vaut −1 pour la marche arrière, puis 1 à 8 en marche avant.

## Hypothèses et limites

| Élément | Valeur ou méthode |
|---|---|
| Dimensions de roulement | Empattement 2,85 m, voie 1,62 m, rayon de roue 0,352 m |
| Masse et inertie | 1 770 kg, 3 180 kg·m² autour de l’axe vertical, centre de gravité à 0,535 m |
| Motorisation | Courbe thermique de 504 Nm au plateau, ralenti à 810 tr/min, coupure progressive à partir de 6 770 tr/min |
| Boîte | Huit rapports automatiques, rétrogradation à la demande, réduction de couple pendant le passage |
| Pneus | Deux essieux avec dérive non linéaire et partage de l’adhérence entre forces longitudinales et latérales |
| Adhérence | Coefficient de 1,045 à sec et de 0,740 à 0,627 à saturation d’eau selon la vitesse |
| Aides | Antipatinage et ABS simplifiés, stabilisation au lacet modulée par le frein à main |
| Caisse | Transfert de charge longitudinal, sensibilité à la décharge latérale et deux ressorts amortis pour le rendu de caisse |

Le calcul plan agrège les pneus par essieu. Les quatre contacts de roue, le profil vertical du sol, les bosses, les ruptures de pente et les obstacles relèvent du moteur de jeu. Le modèle ne simule ni la déformation des pneus, ni leur température, ni l’usure, ni les dommages de carrosserie. Les paramètres restent à confronter à la conduite manuelle à l’écran et à des mesures de véhicule si une référence réelle est retenue.

## Vérification indépendante du rendu

Depuis la racine du projet, avec les outils de compilation Visual C++ x64 installés, exécuter `./Outils/dynamique/essai.ps1`. Le script source l’environnement MSVC si nécessaire et crée toutes les sorties dans `Cache/dynamique`. L’option `-SansTrajet` exécute uniquement le banc sur surfaces analytiques.

| Mesure sur plan horizontal | Résultat simulé |
|---|---:|
| 0 à 100 km/h | 4,40 s |
| 0 à 200 km/h | 15,51 s |
| Vitesse stabilisée à pleine charge | 248,51 km/h |
| Freinage de 100 km/h à l’arrêt à sec | 39,30 m |
| Freinage de 100 km/h à l’arrêt sur mouillé | 58,53 m |
| Recul stabilisé | 47,13 km/h |
| Rayon de trajectoire au milieu des essieux à 5 km/h | 4,98 m |
| Écart maximal de position sur 20 s à commandes identiques de 5 à 240 Hz | 0 m |

Les essais de freinage débutent à la commande de frein, sans temps de réaction du conducteur. Les essais de cadence synchronisent les changements de commande à la seconde entière pour isoler l’intégrateur. Ils complètent 20 000 contacts virtuels de direction et de restitution variables et 187 500 images simulées avec changement de cadence, de virage, de pente et de niveau d’eau. Les courbes d’accélération, de freinage et de dérive sont consignées dans `courbes.csv`. Les valeurs de synthèse figurent dans `mesures.json`.

## Vérification sur les tracés du projet

Le pilote du banc suit les polylignes `Cache/voirie/route.json`, `Cache/pont/route_inverse.json` et `Cache/pont/route.json` lorsqu’elles sont présentes. Le contrôleur lit la position et le cap, regarde devant l’essieu arrière, puis commande uniquement accélérateur, frein et direction. Il vise 30 km/h afin de comparer les scénarios. Les relevés d’altitude donnent la pente sur l’empattement. Les arrêts aux feux et la signalisation ne font pas partie de cette expérience hors circulation.

| Cas simulé | Longueur | Écart latéral maximal au tracé |
|---|---:|---:|
| Cours Gambetta vers Bellecour | 1 169,20 m | 3,41 cm |
| Pont de la Guillotière vers la Presqu’île | 205,52 m | 3,48 cm |
| Pont de la Guillotière vers la rive gauche | 205,52 m | 3,54 cm |

Les maximums des 24 passages sont arrondis par excès au dixième de millimètre. Chaque itinéraire est simulé à 5, 30, 60 et 240 Hz sur route sèche puis mouillée. Le contrôleur se met à jour à la cadence de rendu simulée, donc ses corrections changent d’une fréquence à l’autre. Les résultats par trajet figurent dans `parcours.csv`. Les trajectoires à 60 Hz sont enregistrées tous les six pas dans `trajectoires.csv`.

### Appui sur la surface

Avec l’environnement Python géospatial du projet et une version 2 de Shapely, exécuter `python Outils/dynamique/contacts.py --pas 0.05 --strict`. Les trajectoires à 60 Hz sont rééchantillonnées tous les 5 cm par interpolation entre les traces enregistrées. Les 2,5 premiers et derniers mètres de chaque trace sont écartés pour que toute la voiture reste dans la zone évaluée. La position des quatre roues et la largeur de pneu viennent de `Cache/auto/auto.json`. Chaque rayon vertical cherche sur les triangles routiers le niveau le plus proche de celui attendu, pour distinguer chaussée et sous-face du pont.

Sur les six traces sèches et mouillées, les 250 128 projections de centres de roue et les 500 256 projections de bords de pneu ont toutes rencontré une surface routière. Aucune intersection potentielle avec les éléments de type `barrier` de la voirie et du pont n’a été relevée. L’écart vertical maximal entre l’axe fourni et la chaussée sous le centre du véhicule était de 7,2 mm. Le détail par trajet est conservé dans `contacts.json`.

Tous ces écarts mesurent la cohérence interne des tracés avec les commandes et les triangles du jeu. Ils ne quantifient ni la précision géodésique des sources, ni les écarts aux emprises réelles de chaussée. Le contrôle de gabarit utilise un rectangle de carrosserie sans rétroviseurs et une plage de hauteur. Les contacts d’Unreal, le mobilier, le trafic et les autres éléments de décor restent à valider dans la scène.

