# Palais de la Mutualité et place Antonin-Jutard

## Version jouable du 19 décembre 2026

Le paquet gelé dans `Cache/mutualite` comprend 15 maillages NPZ, 190 790 triangles, 264 vitrages avec UV par baie, l’atlas de couverture `textures/Jutard_Ortho.jpg` de 2 048 × 2 048 pixels et `masque.geojson`. Le masque suit les trois emprises CityGML. Il laisse le sol de la place et la chaussée aux lots de voirie. Retirer les volumes génériques des bâtiments suivants avant assemblage.

| Identifiant 2018 | Éléments |
| --- | --- |
| 69383AL84 | Palais, façade principale à pan coupé, retours, ailes, relief, drapeaux et marquise, campanile à quatre cadrans |
| 69383AL83 | Immeuble à pan coupé, 1 rue Montebello, place et quai, verrière en toiture |
| 69383AL82 | Immeuble du 31 quai Victor-Augagneur |

Les trois petits massifs, leurs joues inclinées et leurs bancs complètent les arbres et le manège produits séparément. Leurs formes, leurs couleurs et les positions des assises restent estimées par lecture d’images. Les plans sont en Lambert-93, EPSG:2154, avec des altitudes IGN69 en mètres. Le sommet du campanile conserve la cote de 207,7847 m du modèle municipal. Les huit pans simplifiés du faîtage sont remplacés par une couverture bombée nervurée et un épi.

Les ouvertures sont découpées dans les murs et les portes sont fermées. Chaque vitrage est une surface de coordonnées UV normalisées pour le matériau de parallaxe Unreal, sans pièce intérieure. Les cadrans sont fixes à 10 h 10. Les figures en pierre sont une interprétation simplifiée de la composition pyramidale de Pierre Aubert. Les couleurs, les profils de corniches et les profondeurs de modénature sont reconstruits. Les façades arrière secondaires et les souches de cheminées restent simplifiées.

L’export a contrôlé les indices, les coordonnées finies, les domaines UV et les dégénérescences. Les planches `temoin_portail.jpg`, `temoin_jutard.jpg` et `temoin_massifs.jpg` représentent les maillages isolés avec leurs couleurs de sommet dans une vue orthographique de contrôle. Les matériaux définitifs, les reflets, les arbres et les revêtements de sol relèvent du moteur et des autres lots.

## Reprise ultérieure

Avec l’environnement Python géospatial du projet et les données de façade, de bâti, de voirie et de relevés déjà en place, le script `Outils/mutualite/assembler.py` produit le lot initial par défaut. `Outils/mutualite/temoin.py` génère les trois planches de contrôle. Chaque script reste sur un cœur. Le repérage facultatif `reperage.py` restitue des élévations de travail à partir des sources en cache.

Le lot jouable conserve les pieds de murs CityGML de 2018. La comparaison au plan de corps de rue simplifié figure dans `mesures.json`. Le décalage atteint presque un mètre côté rue Montebello. Une version en mémoire testée avec les mêmes trois bâtiments rapproche les pieds de façades des lignes PCRS et conserve les hauteurs. La distance médiane des échantillons au trait le plus proche passe de 0,343 à 0,006 m et le 95e centile de 0,885 à 0,459 m. Il s’agit d’un indicateur d’ajustement au plan, sans garantie de précision absolue.

L’option expérimentale `--revision` ajoute cet ajustement, les deux oculi du rez-de-chaussée, la porte cintrée, le balcon en pierre de l’immeuble d’angle et six souches de cheminées. Cette variante a été vérifiée en mémoire avec 266 vitrages. Aucun de ses maillages ni son masque recalé n’ont remplacé le paquet jouable. À la reprise, générer cette variante dans une copie de travail, vérifier les raccords aux trottoirs et aux volumes voisins, les UV par composante connexe ainsi que les vues depuis le pont, puis intégrer simultanément masques et maillages. Le sélecteur entre les deux versions a été introduit après le gel et doit encore faire l’objet d’une vérification de reproductibilité.

## Sources et réutilisation

Données de la Métropole de Lyon, mises à jour indiquées le 15 décembre 2026 dans les fiches locales, sous [Licence Ouverte 2.0](https://alliance.numerique.gouv.fr/licence-ouverte-open-licence/). Les millésimes des observations restent distincts des dates de publication.

- [Maquettes 3D texturées de 2018](https://www.data.gouv.fr/datasets/maquettes-3d-texturees-2018-des-communes-de-la-metropole-de-lyon/) pour les emprises, les volumes, les cotes et le rythme des travées.
- [Façades PCRS](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-facade/) pour le contrôle des alignements.
- [Orthophotographie de 2023](https://www.data.gouv.fr/datasets/dalles-dorthophotographie-2023-de-la-metropole-de-lyon/) pour les toits et les massifs.
- [Nuage de points LiDAR 2023](https://www.data.gouv.fr/datasets/nuage-de-points-lidar-2023-de-la-metropole-de-lyon/) pour le terrain.
- [© Panoramax / grand-lyon / LO 2.0](https://explore.panoramax.fr/?pic=4d950a23-e8e8-47d8-a628-9e3e41d14ddc), prise de vue du 13 avril 2023, mise à jour le 2 juin 2025, et [© Panoramax / ecartip / LO 2.0](https://explore.panoramax.fr/?pic=0a0419d1-1177-45c0-975e-4b917bdf514a), prise de vue du 5 août 2026, mise à jour le 25 août 2026, pour le repérage des élévations et de la place.
- [Inventaire régional IA69002067](https://patrimoine.auvergnerhonealpes.fr/dossier/pdf/e5e0f8a1-4b66-4c23-8b5d-1ab240ef1fca/palais-de-la-mutualite-centre-d-action-sociale.pdf) et [Ville de Lyon](https://www.lyon.fr/lieu/contemporaine-19eme-20eme/palais-de-la-mutualite) pour l’histoire de l’édifice et la description de la sculpture. Aucune photographie de ces publications n’entre dans les ressources livrées.

L’atlas diffusé reprend exclusivement l’orthophotographie des couvertures de la Métropole de Lyon, avec une marge de retrait de 27 cm et prolongation des couleurs de toiture hors emprise. Conserver dans les crédits la source, la date de mise à jour et la mention de transformation de cette donnée ouverte. Les vues de repérage et les panoramiques restent des documents de travail locaux et sont à exclure du conditionnement du jeu.
