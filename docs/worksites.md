# Chantiers et coupures dans Rhône Rush

Dans une partie locale en conduite libre, active le trafic réel dans les réglages. Le serveur du jeu doit être accessible en HTTP ou HTTPS. Le réglage est désactivé à l’installation. Une partie hors ligne, l’ouverture du fichier sans serveur, une course ou un salon multijoueur retirent les effets des travaux du jeu. Les conditions de Lyon suivent la date réelle à Paris, y compris si l’horloge du jeu est réglée manuellement.

La carte colore les sections concernées en orange, ou en rouge si une coupure est retenue. Un panneau de chantier et des cônes apparaissent là où le trottoir laisse assez de place. Une interdiction dans un seul sens reçoit le disque rouge à barre blanche. Une coupure dans les deux sens reçoit le disque à centre blanc. Cette signalétique est indicative et sans collision. Elle ne barre jamais matériellement la chaussée.

Le GPS privilégie un détour et conserve l’accès à une destination sans autre itinéraire. Les véhicules civils anticipent le ralentissement, évitent de se créer dans une coupure et évitent d’y tourner. Un véhicule déjà engagé peut ressortir au ralenti. Ces règles de jeu ne constituent pas une aide à la circulation réelle.

## Données et attribution

Données de la **Métropole de Lyon**, consultées le 14 décembre 2026 et actualisées en cours de partie. Les couches suivantes sont interrogées via le GeoServer de la Métropole, dans les limites géographiques de la carte.

| Jeu de données | Usage | Licence indiquée sur data.gouv.fr |
| --- | --- | --- |
| [Chantiers perturbants](https://www.data.gouv.fr/datasets/chantiers-perturbants-de-la-metropole-de-lyon) | Emprises PVO, rue, dates, nature des perturbations et statut de validation | Licence Ouverte 2.0 |
| [Travaux engagés](https://www.data.gouv.fr/datasets/travaux-engages-sur-la-metropole-de-lyon) | Confirmation géographique et temporelle des chantiers dans LYVIA, mesures de police lorsqu’elles sont précisées | Licence Ouverte 2.0 |
| [État du trafic en temps réel](https://www.data.gouv.fr/datasets/etat-du-trafic-de-la-metropole-de-lyon-disponibilites-temps-reel) | Tronçons noirs du flux pvotrafic, consolidé dans CRITER | Other (Public Domain) |

Les emprises sont reprojetées dans le repère du jeu et arrondies au décimètre. La concordance avec les axes de la BD TOPO IGN et les décisions de guidage sont calculées par Rhône Rush. Les panneaux sont des interprétations stylisées. Leurs positions sont estimées, la Métropole ne les fournit pas.

## Validation et limites

- Seuls les chantiers PVO en cours, entre leurs dates de début et de fin incluses, sont éligibles. Les plages horaires explicites, les horaires coupés et les intervalles simples de jours sont contrôlés à l’heure de Paris. Les consignes ambiguës ou directionnelles et les restrictions de jour sans horaire sont écartées.
- Un enregistrement PVO validé est retenu directement. Une mention « À vérifier » exige un chantier LYVIA ouvert aux mêmes dates de consultation, dans la même commune et la même rue, avec une surface commune échantillonnée.
- Une interdiction PVO non validée reste une simple alerte de travaux, sauf si LYVIA confirme explicitement l’interdiction sans avertissement de restriction horaire. Une coupure doit couvrir le centre et, pour une chaussée à plusieurs voies, les deux côtés de la chaussée.
- Les tronçons noirs `N` proviennent de la requête de trafic existante. Il faut une mesure déclarée à jour de moins de cinq minutes, une ligne orientée, une concordance avec la géométrie de la voie et au moins 15 m de correspondance. Le sens est déduit de l’ordre des coordonnées. Les correspondances ambiguës sont abandonnées.
- Les routes privées, les ponts, les tunnels et les niveaux décalés ne sont pas déduits d’une emprise 2D. La signalisation 3D requiert aussi un trottoir dégagé dans une tuile dont le mobilier est déjà placé. Le contrôle porte sur les rails, quais, bâtiments, clôtures et véhicules qui doivent pouvoir emprunter la voie. Certaines alertes n’apparaissent donc que dans le calcul de l’itinéraire et sur le plan.
- Aucun mur ou obstacle invisible n’est ajouté. Les temps supplémentaires du GPS et les vitesses des civils sont des estimations pour le jeu.

## Actualisation et vérification

Le serveur interroge deux URL fixes, sans compte ni clef. Les requêtes simultanées sont mutualisées. Le navigateur interroge uniquement son serveur sur `/api/worksites` et reçoit les identifiants, noms normalisés, contours, niveaux de confirmation et dates de validité utiles au jeu. Les contacts et pièces jointes de la Métropole ne sont pas transmis. Le serveur réinterroge normalement les couches toutes les cinq minutes si quelqu’un joue. La page vérifie toutes les deux minutes ou à l’échéance suivante. Les données expirent après dix minutes au maximum, plus tôt si une plage horaire se termine. Une erreur du service PVO retire les chantiers. Une erreur de LYVIA exclut ceux qui nécessitent sa confirmation. Les coupures CRITER expirent séparément selon l’heure de mesure.

Exécuter `node --test test/worksites.test.js` à la racine du dépôt. Les tests injectent des données synthétiques, notamment une coupure sur la rue Condorcet. Ils vérifient le détour puis la restitution du trajet initial, les horaires, le retrait hors ligne, les réponses tardives, le cache serveur et l’absence de panneau sur la chaussée.

Avec un serveur de prévisualisation sur le port 4178, lancer `npm run test:city -- 4178`. Chrome reçoit une fermeture simulée rue Condorcet. Le test vérifie la zone rouge, le détour, le retour au trajet direct quand on coupe le trafic et la restitution du détour après réactivation. Il vérifie aussi la recherche d’une devanture et les quatre lignes de transport complétées avec OSM. Les captures restent dans `.tests/`.

Lors de la vérification du 14 décembre 2026 à 1 h 36, heure de Lyon, 234 emprises PVO et 721 dossiers LYVIA intersectaient la zone de requête. Le serveur a retenu 29 emprises dont deux explicitement validées. Le réseau du jeu en a reconnu 27 par nom et position. Aucune coupure n’était suffisamment confirmée à cette heure. Les résultats évoluent avec les flux. Ces chiffres ne sont pas des objectifs de couverture.
