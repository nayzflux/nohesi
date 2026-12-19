# Tours de la Part-Dieu

## État au 19 décembre 2026

Le travail sur les tours spécifiques est suspendu pour préserver la version jouable. La couche générale du bâti reste inchangée. Aucun masque ni maillage de substitution du Crayon, d’Incity ou d’Oxygène n’est livré à ce stade. To-Lyon a déjà sa propre couche dans Cache/bati/actualisations/to-lyon et sa documentation dans bati.md.

Les trois modèles CityGML spécifiques de la Métropole et huit photographies de textures ont été extraits de l’archive du 3e arrondissement dans Donnees/tours/citygml. Les fichiers sources sont 62_TOUR_CRAYON.gml, 123_TOUR_INCITY_GML.gml et 64_TOUR_OXYGENE.gml. Leurs dossiers Appearance contiennent respectivement deux, deux et quatre images. Chaque fichier porte un relevé de provenance dans le fichier voisin .source.json. L’outil Outils/tours/sources.py avec l’option --fetch réalise cette extraction sélective. Le journal des transferts se trouve dans Donnees/tours/volumes.jsonl.

Source des modèles et textures [Métropole de Lyon, maquettes 3D texturées 2018, Licence Ouverte 2.0](https://www.data.gouv.fr/datasets/maquettes-3d-texturees-2018-des-communes-de-la-metropole-de-lyon/).

## Reprise

1. Vérifier la projection et les altitudes des trois modèles, les UV des textures et la correspondance avec les identifiants de Cache/bati/empreintes.gpkg.
2. Contrôler chaque silhouette, les couronnements et les gabarits par comparaison avec le [lidar 2023](https://www.data.gouv.fr/datasets/nuage-de-points-lidar-2023-de-la-metropole-de-lyon/) et le photomaillage disponible. Quantifier les écarts avant toute substitution.
3. Reconstituer uniquement les extérieurs, avec reliefs et matériaux de la trame des façades, vitrages et détails de toiture mesurés. Conserver les textures d’origine comme référence.
4. Suivre la convention de To-Lyon pour les sorties Cache/tours/{crayon,incity,oxygene}/meshes et remplacement.json, en Lambert-93 et IGN69. Contrôler les normales, les dimensions, les masques de remplacement et les raccords au sol avant activation dans la version jouable.
