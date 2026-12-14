# Contrôle de Gerland, de l’Astroballe et du vélodrome Georges-Préveral

Les emprises OpenStreetMap, l’orthophoto et les mesures LiDAR de la Métropole de Lyon et du CRAIG (2023) donnent les repères locaux, les profils et les hauteurs IGN69. Voir les sources dans [sports.py](./sports.py). Les formes sont reconstruites à partir de ces mesures. Les sièges, la signalétique, les équipements et les détails de façade sont des interprétations graphiques. Le jeu ne charge ni photos ni nuages de points.

* `src/map/sports.js` définit les repères des trois sites et le dessin des surfaces sur les textures du terrain.
* `src/sports-ground.js` raccorde le terrain à la piste relevée du vélodrome et sépare la voie de service de la coursive de Gerland. La sélection du niveau tient compte de l’altitude du véhicule.
* `src/sports.js` produit les volumes proches et lointains et les obstacles simplifiés. Le filtrage des murets PCRS se limite aux éléments remplacés par la rambarde extérieure du vélodrome.

## Reproduire les contrôles

Depuis la racine du dépôt, avec les relevés locaux configurés comme pour `doua_survey.py`, lancer les deux premières commandes pour produire les planches et comparer les géométries. Les tests Node s’exécutent indépendamment des relevés.

```sh
python scripts/geo/sports.py --sections --existing
python scripts/geo/sports.py --audit
node test/sports.test.js
node scripts/facade-review.mjs .tests/sports-final gerland=-109,3781,340,-.97,.78,15,168 astro=5728,-958,155,-.95,.58,15,178 velo=1740,-2695,210,0.3,.74,15,168 arch=-210,3805,52,-1.91,.24,16,174 bas=-10,3758,37,1.08,.055,14,164 couloir=-9,3756,12,1.08,.025,14,164.1 gate=5709,-940,51,-1.04,.17,14,186
```

L’audit projette les triangles sur une grille de 20 cm et compare leur altitude supérieure au relevé utilisé pour le calage. Les statistiques mesurent la cohérence interne sur les parties sélectionnées en plan. Elles ne couvrent ni les faces verticales, ni les parties cachées, ni le mobilier instancié. La couverture indique la part des cellules mesurées disposant d’une surface modélisée dans les secteurs contrôlés.

| Secteur | Couverture | Écart absolu médian | 90e centile |
| --- | ---: | ---: | ---: |
| Gerland, toitures latérales | 100 % | 3 cm | 8 cm |
| Gerland, voiles des virages | 99 % | 14 cm | 39 cm |
| Gerland, coursive | 91,2 % | 7 cm | 84 cm |
| Astroballe, toit principal | 99,9 % | 10 cm | 20 cm |
| Vélodrome, gradins | 100 % | 20 cm | 35 cm |

Le test des portiques de Gerland échantillonne la collision et le sol à plusieurs déports sur les quatre accès. Lors d’une reprise du relief, contrôler visuellement les passages bas et hauts, puis refaire le cache des rues. Le contrôle automatisé ne simule pas la conduite à grande vitesse.
