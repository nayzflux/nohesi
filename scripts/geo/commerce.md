# Entrées et commerces de rue

## Données

Le traitement est hors ligne. Les téléchargements du 14 décembre 2026 occupent moins de 20 Mo sur le disque de travail, hors extrait OSM existant et caches de contrôle. Aucun appel à un géocodeur n'est effectué en conduisant.

- [Base Adresse Nationale, département 69](https://adresse.data.gouv.fr/data/ban/adresses/latest/csv) · IGN et producteurs locaux, Licence Ouverte 2.0. Export du 11 décembre 2026, 85 981 points dans les limites du jeu dont 85 850 entrées, 4 512 couples voie et zone postale. Seules les entrées numérotées sont recherchables. Les positions sur un segment de rue, sur une parcelle ou au centre du bâtiment sont exclues. Aucune identité d'occupant.
- [Sirene de la Métropole de Lyon](https://www.data.gouv.fr/datasets/base-sirene-de-la-metropole-de-lyon) · Insee et Métropole de Lyon, Licence Ouverte 2.0. Cette couche contient les établissements actifs géolocalisés, avec les limites d'actualisation du registre. La dernière valeur de `datemaj` dans la sélection est le 30 octobre 2026. Vérifier l'actualité avant chaque nouvelle diffusion.
- [Linéaires du PLU-H](https://www.data.gouv.fr/datasets/lineaires-commerciaux-et-artisanaux-ou-toutes-activites-du-plu-h-de-la-metropole-de-lyon) · Métropole de Lyon, Licence Ouverte 2.0. Les 667 surfaces STRICT et 3 721 TOUTACTI sont des prescriptions d'usage du rez-de-chaussée. Elles ne prouvent ni l'existence ni la largeur d'un magasin.
- [OpenStreetMap](https://www.openstreetmap.org/copyright) · © les contributeurs d'OpenStreetMap, ODbL 1.0. Les jointures aux boutiques OSM gardent cette attribution. Les fichiers de correspondance et les scripts de traitement sont accessibles avec le jeu.
- La [BPE 2025 de l'Insee](https://www.insee.fr/fr/statistiques/8217525?sommaire=8217537) s'appuie notamment sur le [répertoire statistique Sirus](https://www.insee.fr/fr/metadonnees/source/fichier/BPE25_description_sources.html). Elle n'est pas utilisée comme confirmation physique d'une devanture.

## Contrôles d'implantation

1. Au serveur WFS, demander uniquement enseigne, adresse, commune, code d'activité, mise à jour et géométrie des employeurs à enseigne renseignée dans 30 activités de rue. Ne demander ni identifiant d'entreprise, ni dénomination, ni coordonnées de contact. Exclure les adresses sans numéro, les compléments d'étage, les adresses multiples et les locaux sans correspondance exacte avec une entrée BAN de la même commune à 15 m maximum. Il reste 2 451 entrées uniques dans la sélection.
2. Repérer les doublons sur les points et surfaces OSM. Comparer les noms à 45 m, les adresses, la famille d'activité à 9 m et toute porte à 3,2 m. Écarter les sites patrimoniaux associés à un volume dans l'atlas (marge de 8 m) et les mentions ambiguës. Ne jamais substituer une enseigne administrative au texte d'une boutique OSM. Pour 771 établissements OSM, une identité stricte d'enseigne et une activité compatible permettent de proposer un numéro BAN manquant. Afficher ce numéro uniquement sur la même voie, hors monument dédié et à moins de 7 m de l'entrée, sans modifier l'emplacement d'origine.
3. Pour chaque nouveau candidat, reconstruire les pans au niveau de détail proche avec le moteur du jeu. Rapprocher uniquement une façade sur la bonne rue et à moins de 4 m de profondeur. Si le rez-de-chaussée est mesuré, exiger une baie de vitrine (`kind=2`) sans chevauchement avec les autres ouvertures. La distance maximale entre l'entrée et le centre de la baie est de 6 m. Sans cette mesure, exiger à la fois une façade reconnue commerciale, un linéaire PLU-H et une distance de 3,5 m au plus. Contrôler le support, le trottoir, l'absence de bâtiment ou de voie traversés et les conflits avec les boutiques OSM.
4. La passe locale de revue a étudié 414 candidats sur 658 tuiles. Parmi les 59 implantations possibles, la liste de validation manuelle des enseignes publiques conserve 44 magasins sur 38 tuiles, dont 39 sur baie mesurée et 5 sur façade commerciale. N'ajouter à cette liste aucun nom de particulier, adresse résidentielle ou enseigne ambiguë. La présence d'un établissement actif ne garantit pas la persistance du nom sur la devanture. Les décors de boutique restent stylisés.
5. Le jeu recontrôle la géométrie au chargement et rejette l'enseigne si le centre se déplace de plus de 5 cm. La boutique supplémentaire ne prend jamais la place d'un commerce OSM.

La revue complémentaire recoupe quatre enseignes avec [Le Court Circuit](https://www.le-court-circuit.fr/), [Maison Tedd](https://www.maisontedd.com/contact), [Camille Albane à Écully](https://salon.camillealbane.com/fr/salon-coiffure/ecully) et [l’office de tourisme pour le Café Nousch](https://www.visiterlyon.com/sortir/l-agenda/expositions/entre-lumiere-et-memoire-marjan-yazdani). Ces sources confirment les noms et adresses. La position et la largeur de la vitrine viennent du traitement géométrique.

## Recherche par nom

L’index des boutiques rassemble les enseignes OSM et les ajouts validés. Sur 9 963 devantures placées, 9 839 sont nommées. Pour 9 619, le GPS a retrouvé une rue nommée accessible. Un numéro est associé à 1 630 d’entre elles. Les 1 095 tuiles de l’index occupent 207 280 octets avant compression. Refaire le calcul après tout changement de géométrie des façades, de boutiques ou de rues.

## Reproduction

Depuis la racine, avec les dépendances Python de `.geo/lib`, le PBF `.geo/lyon.osm.pbf`, les volumes `.geo/atlas/buildings` et le rapprochement patrimonial `.geo/atlas/heritage-match.json` préparés. Le répertoire par défaut est `F:/lyon-work/commerce`, modifiable par la variable `LYON_WORK` qui désigne son dossier parent. Les téléchargements ne remplacent pas un cache existant. Pour une nouvelle édition, utiliser un nouveau dossier de travail. Ne pas publier les fichiers intermédiaires.

```powershell
python -X utf8 scripts/geo/commerce_sources.py --fetch --index --candidates
node scripts/commerce.mjs --review
# Vérifier localement review.json et mettre à jour les enseignes validées du script.
node scripts/commerce.mjs
node scripts/shop-search.mjs
node scripts/shop-search.mjs --check
node --test --test-concurrency=1 test/commerce-addresses.test.js test/commerce.test.js test/storefronts.test.js
$env:COMMERCE_AUDIT='1'
node --test test/commerce.test.js
```

La commande sans `--fetch` réutilise le cache. L'audit complet reconstruit les tuiles voisines de toutes les nouvelles vitrines, vérifie le maintien des positions OSM, les couleurs de panneaux et les numéros. Le jeu embarque un index compressé de 626 ko pour permettre une ouverture hors ligne. Le GPS le décode à la première recherche numérotée. `searchAddresses(query, limit)` renvoie les coordonnées des entrées en mètres locaux, le numéro, la voie, la ville, le code postal et le libellé à afficher. Le raccord au réseau de conduite est effectué ensuite dans l'atlas.
