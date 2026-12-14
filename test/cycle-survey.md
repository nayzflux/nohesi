# Couche cyclable du Grand Lyon

## Sources et mise à jour

La [Métropole de Lyon](https://www.data.gouv.fr/datasets/amenagements-cyclables-de-la-metropole-de-lyon)
diffuse ses aménagements sous Licence Ouverte 2.0. Le script interroge la
collection WFS `metropole-de-lyon:pvo_patrimoine_voirie.pvoamenagementcyclable`
en Lambert-93. La date de réponse et l'empreinte SHA-256 du GeoJSON figurent
en tête de `src/map/cycle-survey.js`. Le jeu conserve les identifiants
`gid` pour retrouver un aménagement dans le registre. Il utilise aussi
[OpenStreetMap](https://www.openstreetmap.org/copyright) (© contributeurs,
ODbL), la chaussée issue de l'IGN et les altitudes déjà calculées pour le jeu.

Depuis la racine, sur les mêmes données OSM, de terrain et de rues que celles
utilisées pour générer la carte, exécuter dans cet ordre les commandes suivantes.

```sh
python -B scripts/geo/cycle_source.py
python -B scripts/geo/cycle_survey.py
node scripts/cycle-paint.mjs
python -B scripts/geo/cycle_test.py
node --test test/cycle.test.js
node scripts/cycle-check.mjs
```

La première commande utilise le cache `F:/lyon-work/cycles` ou celui indiqué
par `LYON_CYCLES`. Ajouter `--refresh` à cette commande pour obtenir un nouveau
millésime. Les suivantes fonctionnent hors ligne. Relancer le rapprochement et
le calcul des marquages après toute modification des chaussées, des tuiles OSM,
des profils, des traversées ou des rails. Le contrôle final peut aussi fonctionner
sur un simple clone avec les dépendances Node et les fichiers générés.

## Confiance et limites

* Le compilateur vérifie le décompte WFS, l'unicité des identifiants, le système
  de projection et le statut « Validé ». Il reprojette via WGS84 avec le même
  repère que le jeu. Les projets et les fiches en cours de validation sont exclus.
* Il compare l'axe officiel avec les segments IGN effectivement rendus.
  Deux des trois points de contrôle doivent avoir une projection intérieure
  et une tangente compatible. Sans nom concordant, le seuil de distance passe
  de 5,25 à 1,9 m sur route. Les pistes indépendantes peuvent être éloignées
  de l'axe central. Leur emprise provient d'un tracé déjà modélisé.
* Le sens du dessin administratif ne donne pas le sens de circulation.
  Les tags OSM gauche/droite sont retournés quand les axes sont inversés.
  Le double sens cyclable d'une rue à sens unique reçoit un pictogramme
  de contresens. Une bande confirmée reçoit un séparateur discontinu quand
  la largeur le permet. Les couloirs de bus et la circulation partagée
  reçoivent des pictogrammes. Une voie verte sur chemin existant conserve
  le sol piéton. Les pistes séparées à double sens ont leur propre axe peint.
* Les tunnels routiers et les voies rapides ou privées sont ignorés.
  Un pont routier exige une correspondance OSM sur pont et un même nom
  officiel. Une autre ambiguïté de niveau écarte le segment. Les masques
  des rails utilisent les niveaux résolus des tabliers ou le sol pour le
  réseau de surface. Une intersection en plan reste autorisée quand les
  supports sont distincts en altitude.
* Les marquages routiers respectent les intervalles disponibles sur le
  polygone réel de la chaussée, les autres routes, les passages piétons,
  les barres d'arrêt et les rails. Les intervalles et centres sont compilés
  en fractions de segment sur 16 bits. Des empreintes protègent les liens
  aux axes et au fichier d'observations. Les UV et hauteurs se calent
  ensuite sur les chaussées du jeu au chargement.
* Un `gid` associé indique au moins une correspondance. Cela ne garantit
  ni la couverture de sa longueur entière ni une restitution exacte de
  la couleur, de la largeur ou de l'emplacement des pictogrammes. Il peut
  manquer des pistes, notamment sans axe distinct sur le côté confirmé.
  Les escaliers, goulottes et tabliers piétons gardent leur traitement
  spécifique. Le registre ne crée aucun droit de circulation automobile.

Le contrôle exhaustif `cycle-check.mjs` examine les marques routières
rejouées. Il vérifie leurs coordonnées, l'appui des quatre coins sur un
polygone convexe appartenant au segment, et les croisements de rails et
passages piétons au même niveau. Pour les cheminements, ce contrôle vérifie
les correspondances de données. Le test d'intégration contrôle en outre
un échantillon de rubans texturés et le découpage d'un rail sous un tablier.
