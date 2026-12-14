# Galeries et abris de La Doua

Le relevé complète les coques de bâtiments et les 23 sites dédiés du campus.
Il couvre 122 objets de l’inventaire OSM et deux abris de touche repérés dans le
relevé aérien. Les clés des bâtiments et les numéros des maquettes municipales
restent inchangés.

## Reproduction

Depuis la racine, utiliser le même environnement Python que pour
`doua_survey.py`, le fichier `.geo/lyon.osm.pbf`, l’inventaire
`F:/lyon-work/campus/survey/inventory.pkl` et les dalles LiDAR 2023 de la
Métropole de Lyon. La première commande compare le fichier livré avec le
résultat du générateur. La deuxième le reconstruit.

```powershell
python -B scripts/geo/campus_links.py --check
python -B scripts/geo/campus_links.py
node --test test/campus-links.test.js test/campus.test.js
```

Le cache des vues aériennes et le photomaillage de 2023 sont utiles pour
réexaminer les cas particuliers. Le générateur des vues utilise les fichiers
locaux en lecture seule et écrit ses planches dans
`F:/lyon-work/campus/links`. Les numéros des élévations correspondent aux
cases de la planche de référence, dans l’ordre des surfaces décroissantes.

```powershell
python -B scripts/geo/campus_links.py --plates
python -B scripts/geo/campus_links.py --mesh 0 1 2 3 4 5 6 7 8 9
node scripts/campus-review.mjs --street grignard arcade marquee jacquard sapin ramp rotunda cycles themis dugouts
```

Les planches alignent l’orthophoto, les hauteurs laser et les toits présents
avant les ajouts. La comparaison prend pour référence la capture
`roof-level.csv` et le tampon `roof-level.f32` réalisés avant activation du
module. Conserver cette référence pour comparer les rendus ultérieurs.

```powershell
python -B scripts/geo/doua_survey.py --tag campus-links --update
python -B scripts/geo/campus_links.py --audit campus-links
```

Le contrôle mesure les points LiDAR valides sur la grille de 40 cm à
l’intérieur des contours. Il compare le sommet des triangles du jeu à la
hauteur du premier retour. Les ouvertures sous les galeries se contrôlent
séparément avec les tests de collision.

## Choix de modélisation

Les lignes de `src/map/campus-links.js` stockent l’identifiant d’aire
osmium, le type d’ouvrage, son origine dans le jeu, sa largeur, sa
profondeur, l’altitude médiane et, pour les pans irréguliers, un contour.
Toutes les dimensions sont en centimètres. Les deux identifiants négatifs
désignent les abris centraux supplémentaires. La classification vient de
l’examen des élévations, les hauteurs des dalles LiDAR et les pentes des
profils de retour. Les couleurs, les cadres de menuiserie et les détails de
structure sont des approximations stylisées. Le jeu ne livre aucune photo.

La galerie Grignard porte deux étages vitrés sur vingt travées. L’auvent bas
se poursuit jusqu’à Astrée. Le patio Jacquard garde son puits de lumière.
La rampe du Double Mixte suit la pente mesurée et sa collision est découpée
en quatorze tranches pour permettre le passage sous la partie haute. Les
toitures ouvertes ont des appuis indépendants des dalles surélevées.

Quelques écarts subsistent par rapport au plan cadastral.

- L’abri 170045778 empiétait sur la voie 16142 du jeu. Il est décalé de
  3,42 m vers l’est. La comparaison à son ancien emplacement reste vide.
- Le bord libre de l’auvent de Pasteur est raccourci de 46 cm, la rampe
  du Double Mixte de 20 cm. Le premier balcon 170046170 commence un
  étage plus haut pour dégager le gabarit de la rue.
- À Ostermeyer, les six abris suivent les positions et les longueurs
  visibles en 2023. Les contours plus anciens de quatre petites structures
  donnent localement une couverture partielle.
- Les objets sans retour laser et sans trace lisible sur les vues aériennes
  ne sont pas ajoutés sur la seule foi d’un ancien contour.
