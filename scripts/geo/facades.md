# Relevé des façades lyonnaises

La source photographique est la [maquette texturée de 2018 de la Métropole de Lyon](https://www.data.gouv.fr/datasets/maquettes-3d-texturees-2018-des-communes-de-la-metropole-de-lyon). Les photographies obliques des neuf arrondissements restent dans le dossier de préparation. Le jeu reçoit des nombres et dessine le matériau en temps réel. Le relevé représente donc un état historique de la ville. Il n’utilise pas d’images de Google Street View.

## Du mur de la maquette à la fenêtre du jeu

1. **Repérage.** `npm run survey:walls` réunit les triangles coplanaires et exprime leur largeur et leur hauteur en mètres. Chaque mur est repéré dans son bâtiment. Pour les emprises simplifiées, une empreinte numérique du contour évite d’attribuer un relevé à une autre maison.
2. **Redressement.** `facade_index.py` indexe les surfaces et les coordonnées de texture CityGML. `facade_rectify.py` cherche les pans voisins de même orientation, redresse leurs photographies sur le plan du mur puis remplit un masque de visibilité. Le premier relevé travaille à dix échantillons par mètre après suréchantillonnage. Cette résolution de calcul ne garantit pas une précision de dix centimètres sur le terrain.
3. **Mesure.** `facade_detect.py` estime la couleur dominante en espace CIELAB. Le voisinage des pixels de même enduit délimite la zone lisible. Le contraste et l’orientation des bords servent à rejeter une partie de la végétation, des toits voisins et des ombres. Des profils horizontaux et verticaux indiquent les centres des ouvertures et l’espacement des étages.
4. **Reconstitution.** `facade_survey.py` consolide les murs d’un même bâtiment. Un étage occulté peut prolonger le rythme des niveaux visibles. Une paroi lisible et sans ouverture reste aveugle. Pour les murs masqués, les dimensions peuvent provenir du même bâtiment, ou d’un autre édifice lisible à moins de 90 m. Ailleurs, le jeu emploie les matériaux de quartier. Les niveaux de confiance restent distincts dans le champ `source`.
5. **Écarts à la grille.** `facade_profiles.py` relit uniquement les murs identifiés. Il exclut les devantures, mesure par colonne et ligne la part de pixels sombres sur la partie visible et conserve ces profils en cache local. `facade_openings.py` ajuste une travée ou un étage si le signal contient une seule ouverture assez contrastée, bien visible et de taille plausible. Il conserve les écarts de position et les dimensions par pas de 5 cm. Une travée peut donc être décalée, plus large ou plus étroite que sa voisine. Ce calcul ne permet pas de reconnaître chaque fenêtre individuellement.
6. **Matériau procédural.** Le jeu décode le relevé pour les tuiles proches. Il vérifie sur les triangles disponibles que la baie tient sur la maçonnerie à chaque étage, notamment sous les pignons et au-dessus des passages. Un seul matériau par tuile lit la grille, les écarts et les masques de support. La même géométrie guide les appuis, balcons et entourages de portes. Le millésime cadastral lorsqu’il est disponible, les proportions et une variation stable inspirent les arcs, les volets, les lambrequins et les meneaux. Les ornements, stores et éclairages sont interprétés.

## Régénération

Après la préparation des planches, de l’index et des fichiers de relevé décrite dans le README, exécuter depuis la racine du dépôt avec Python, NumPy, OpenCV, SciPy et pyproj installés.

```sh
python scripts/geo/facade_pack.py
python scripts/geo/facade_profiles.py --jobs 4
python scripts/geo/facade_openings.py
node scripts/facade-check.mjs
```

Le cache de profils se trouve dans `.geo/facade-profiles`. Le paramètre `--resume` permet de reprendre une extraction interrompue avec des sources identiques. Régénérer les deux fichiers de données dans le même ordre de murs, avec les mêmes relevés. Le fichier `src/map/previous-survey.js` conserve les lectures de la première extraction qui manquent dans la seconde. La maquette et les archives de travail restent dans `LYON_CITYGML` et `LYON_FACADES`.

Le contrôle de la seconde extraction trouve 58 199 murs avec une lecture directe de travées. Les 37 810 murs qui présentent des corrections individuelles cumulent 70 751 travées et 57 974 rangées ajustées. Sur les murs lus directement, la médiane de recouvrement entre la grille régulière initiale et le masque d’ouvertures est de 59 % dans chaque sens, avant corrections. Ce contrôle interne sur les photographies d’origine ne constitue pas une mesure indépendante de précision géométrique.
