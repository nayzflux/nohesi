# Marquage au sol issu de l'orthophoto 2023

La [Métropole de Lyon et le CRAIG](https://www.data.gouv.fr/datasets/orthophotographie-2023-de-la-metropole-de-lyon) diffusent une orthophotographie de l'été 2023, produite par GEOFIT sous Licence Ouverte 2.0. On lit la pleine résolution du [BigTIFF CC46](https://data.grandlyon.com/files/grandlyon/imagerie/ortho2023/ortho/tiff/Vue_ensemble_5cm_CC46/Ortho2023_Dalle_unique_5cm_CC46.tiff). Un pixel représente 5 cm au sol. La précision planimétrique annoncée est de 10 cm. Les traits les plus fins, l'ombre, les arbres et les véhicules peuvent masquer la peinture.

## Étendue du relevé

Les 536 rangées ont été parcourues. La sélection sur 2 403 routes et 1 195 tuiles contient 26 975 tirets, 2 291 traits continus, 3 885 flèches et 127 cédez-le-passage. Les lignes mesurent 116,4 km avant découpage pour le rendu. Le fichier pèse 417 068 octets avant compression. Le balayage est complet sur les couloirs retenus. Les marques cachées, effacées ou ambiguës restent exclues.

## Relancer l'extraction

Depuis la racine du dépôt, avec Node et Python équipés de NumPy, OpenCV, pyproj, requests et SciPy. Les scripts réutilisent les bibliothèques de `.geo/lib` et de `F:/lyon-work/ortho/lib` disponibles sur cette machine. La variable `LYON_ROADPAINT` permet de changer le répertoire de travail par défaut `F:/lyon-work/roadpaint`. Le jeu et le build courant ont uniquement besoin du fichier généré `src/map/roadpaint.js`.

```powershell
node scripts/roadpaint-corridors.mjs
python -B scripts/geo/roadpaint_scan.py --fetch
python -B scripts/geo/roadpaint_extract.py
python -B scripts/geo/roadpaint_lines.py --workers 8
python -B scripts/geo/roadpaint_vectors.py
node scripts/roadpaint-pack.mjs --report
node scripts/roadpaint-pack.mjs --check
python -B scripts/geo/roadpaint_review.py
node --test test/roadpaint.test.js
npm run build
```

- Pour calculer les symboles en parallèle du téléchargement, ajouter `--follow` à `roadpaint_extract.py`. Chaque lot attend ses deux rangées de garde. Les profils longitudinaux acceptent de 1 à 16 processus et sont réunis dans le même ordre spatial avant le filtrage.
- Seul `--fetch` lit le réseau. Pour une calibration isolée, choisir un autre répertoire et ajouter `--rows 8` au scanner. L'ensemble actuel représente environ 8 Go de lectures réparties sur 536 rangées, une requête à la fois. Seuls les index et les masques de contraste des chaussées sont conservés. Le scanner s'arrête avant de dépasser 1,45 Go de cache.
- Après interruption, exécuter à nouveau les commandes à partir de `roadpaint_scan.py --fetch`. Chaque rangée complète est enregistrée par renommage atomique. Le scanner et l'extraction de flèches sautent les lots déjà terminés. Les lignes sont recalculées sur l'ensemble des masques contigus disponibles. Les rangées sans leurs voisines restent en attente. L'option `--overview` est réservée au diagnostic hors ligne sur les 10 cm existants. L'export lit seulement les candidats à 20 pixels/m.
- Après un changement des chaussées, des filtres de détection ou du millésime de l'image, choisir un nouveau répertoire de travail et reprendre au début. Le scanner vérifie l'empreinte des couloirs et la version de l'image. Le contrôle `--check` compare l'export local au fichier livré. Le rapport `accepted.json` conserve le détail des flèches et cédez-le-passage acceptés, les rangées traitées et les rejets. `traces.json` conserve les lignes candidates.

Pour contrôler les résultats, `roadpaint_review.py` reprojette chaque symbole de l'export sur les masques de contraste et mesure la fraction de son aire couverte par un pixel de peinture probable. La planche `review.png` dans le répertoire de travail montre un échantillon reproductible en vert sur le masque. Cette mesure évalue la superposition avec la source qui a servi à la détection. Elle ne permet pas de déduire le taux de détection ni d'attester une priorité actuelle.

## Ce qui apparaît dans le jeu

1. L'échantillonnage exclut tunnels, voies privées et séparateurs. Il ne décode que les fenêtres JPEG utiles pour les profils routiers et leur voisinage. Deux seuils de contraste local compensent une partie des ombres.
2. Les composantes blanches sont comparées à des silhouettes de flèches simples et combinées. Les carrés de cédez-le-passage sont groupés par droites d'au moins trois marques, proches du pas de 1 m de [l'instruction sur les marques sur chaussée](https://equipementsdelaroute.cerema.fr/IMG/pdf/iisr_7epartie_vc_20230411b_cle117286.pdf). Sans panneau concordant, quatre marques de bonne qualité sont requises. Une ressemblance isolée ne suffit pas.
3. Les profils longitudinaux sont échantillonnés tous les 12,5 cm à moins de 85 cm d'une limite de voie. Un trait continu doit mesurer au moins 7,5 m. Un tiret doit avoir un voisin de longueur, de décalage et d'espacement compatibles. Ces tests favorisent la précision. Ils ne couvrent pas les zébras d'îlot, les inscriptions ou l'intégralité des lignes de rive.
4. Le compilateur vérifie le sens, la largeur disponible, les chaussées supérieures, les passages piétons et les STOP proches. Le rendu découpe les flèches sur les pentes et applique aux lignes le même écrêtage aux intersections qu'aux marquages ordinaires. Il conserve la peinture procédurale hors des intervalles mesurés et dans les tunnels. Les scores stockés sont des indices de concordance (silhouette, régularité des carrés, proportion de profils visibles) et non des probabilités calibrées.
5. Les valeurs sont quantifiées au centimètre, angles au milliradian et scores au centième. Les objets portent une référence de voie avec altitude, les traits une empreinte de leur tracé. L'archive de jeu inclut les triangles dans les paquets de voirie, sans photographie.
