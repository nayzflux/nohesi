# Horaires TCL embarqués

Ouvrir **Pause → Plan → Transports**. Saisir un nom d’arrêt ou un numéro de ligne, ou sélectionner une station sur le plan. La fiche donne jusqu’à 30 départs théoriques dans les 24 heures suivantes, selon la date et l’heure de Lyon. Un clic sur une ligne limite la liste et le tracé à cette ligne. Cliquer à nouveau pour revenir aux correspondances. La station propose un accès routier au GPS lorsque la rue trouvée est publique et hors tunnel.

La date de consultation est celle du système à Lyon, à la minute près. En dehors de la période couverte, la fiche affiche « Archives » et propose le premier jour du jeu de données à 8 h. La date reste modifiable dans la période publiée. La liste n’extrapole aucun horaire futur. Le panneau ne crée aucun véhicule 3D supplémentaire. La position des véhicules en temps réel reste gérée séparément.

## Référence du 14 décembre 2026

Le fichier [GTFS théorique de SYTRAL Mobilités](https://transport.data.gouv.fr/datasets/horaires-theoriques-du-reseau-transports-en-commun-lyonnais) couvre les journées de service du **13 décembre 2026 au 12 avril 2027 inclus**. L’extrait du jeu et ses horaires adaptés relèvent de la [Licence Mobilités](https://data.grandlyon.com/portail/fr/assets/licences/Licence_mobilit%C3%A9s_V_02_2021.pdf). Conserver la mention du producteur, le lien vers la source, la date et la licence avec l’extrait. Vérifier les conditions de republication, notamment la section 5.6, avant toute diffusion d’une base de même couverture que l’original.

Les tracés proviennent des collections OGC de [SYTRAL Mobilités](https://www.data.gouv.fr/organizations/sytral-mobilites/datasets) sous [Licence Ouverte 2.0](https://www.data.gouv.fr/pages/legal/licences/etalab-2-0). Les tables exportent les URL, dates, empreintes SHA-256 et compteurs dans `source`. La carte et les tests peuvent se lancer sans accès au portail du producteur.

| Extrait livré | Volume |
| --- | ---: |
| Lignes avec arrêts dans le jeu | 291 |
| Stations et pôles de correspondance | 1 147 |
| Points d’arrêt physiques | 2 923 |
| Courses du GTFS retenues | 136 902 |
| Courses datées, après retrait de 180 doublons | 1 512 617 |
| Passages datés, arrivées seules comprises | 24 093 868 |
| Lignes avec un tracé officiel exploitable | 287 |
| Lignes complémentaires avec des variantes OpenStreetMap | 4 |
| Lignes disposant d’un tracé sur le plan | 291 |
| `src/map/timetable.js` | 462 049 octets |
| `src/map/timetable-paths.js` | 271 454 octets |

Les métros A, B, C et D et les funiculaires F1 et F2 ont des horaires et un tracé. Navigône conserve le mode fluvial. Le GTFS reçu ne contient pas de `shapes.txt`. Les géométries OGC sont sélectionnées selon leur date de validité au téléchargement, puis associées par code de ligne. Pour **66, RX, T7 et TS**, aucun tracé OGC ne satisfait cette condition. Le jeu indique donc explicitement la provenance [OpenStreetMap](https://www.openstreetmap.org/copyright) sur le plan. Le compilateur suit les chemins connectés des relations, dans leur ordre, y compris les arcs de giratoires. Il vérifie les deux terminus et l’ordre des arrêts dans le GTFS complet avant découpage aux limites du jeu. Les deux branches TN190 et TN191 figurent sous TS. Le tracé n’est jamais prolongé entre deux points éloignés. Ces compléments ne pilotent aucun véhicule. Une ligne nominale reste une indication cartographique et ne décrit pas nécessairement chaque course ou déviation.

## Mise à jour depuis la racine du dépôt

Le cache se trouve dans `F:/lyon-work/timetables`. La variable d’environnement `LYON_TIMETABLES` change cette destination pour les quatre scripts. Choisir un répertoire distinct pour préserver les sources d’une version précédente. Le téléchargement du GTFS utilise la configuration locale du client TCL du projet si le portail demande une authentification. Aucun fichier d’identifiants n’est nécessaire à la compilation hors ligne, au client ou au serveur du jeu.

```powershell
node scripts/timetable-fetch.mjs
node scripts/timetable-lines.mjs
python -B -X utf8 scripts/geo/tcl_schedule.py
python -B -X utf8 scripts/geo/tcl_paths.py
node --test test/timetable.test.js
```

Utiliser Python 3.10+ avec Shapely 2 et pyosmium pour les lignes. Fournir l’extrait local `.geo/lyon.osm.pbf` ou indiquer son chemin avec `--osm`. Le compilateur donne priorité aux dépendances de `.geo/lib`. Les scripts Python contrôlent les empreintes des fichiers locaux avant de créer les tables. Les deux commandes suivantes reproduisent les tables en mémoire et échouent en cas d’écart, sans réécrire les fichiers.

```powershell
python -B -X utf8 scripts/geo/tcl_schedule.py --check
python -B -X utf8 scripts/geo/tcl_paths.py --check
```

Après renouvellement, vérifier les nouvelles dates, les formes manquantes et l’attribution. Les tests datés de décembre se basent sur l’empreinte du GTFS initial. Les adapter à la nouvelle édition pour conserver les contrôles sur des trajets connus.

## Compilation et consultation

- Les arrêts sont projetés dans le repère du jeu et filtrés sur les bornes en mètres `-5760 ≤ x < 7200` et `-5760 ≤ z < 7680`. L’identifiant `parent_station` permet de regrouper les quais sans fusionner les homonymes. Le point affiché est le centre des quais retenus.
- Le compilateur réordonne les passages par `stop_sequence` et vérifie le dernier passage avant découpage géographique. Il exclut des départs les arrivées au terminus réel et les arrêts sans montée. Il conserve les courses sortant de la carte qui desservent encore un arrêt extérieur.
- La semaine type de `calendar.txt` est développée, puis les ajouts et suppressions de `calendar_dates.txt` sont appliqués par jour. Pour chaque séquence d’arrêts, sens et destination, les mêmes intervalles et temps d’immobilisation partagent une courbe à la seconde. Les départs identiques partagent l’union des jours de circulation. Les 872 séquences, 17 006 courbes et 741 calendriers sont compressés avec zlib.
- `src/timetable.js` décode les horaires par ligne, conserve les 24 dernières en mémoire et interroge aussi le service de la veille après minuit. Il applique la convention [GTFS](https://gtfs.org/documentation/schedule/reference/) de midi local moins douze heures écoulées. Une heure disparue au printemps est refusée. Une heure répétée à l’automne utilise sa première occurrence.
- Les tracés restent séparés par variante et par fragment à la limite du jeu. Leur simplification utilise une tolérance de 90 cm, puis les coordonnées sont quantifiées au demi-mètre. Les sens OGC restent attachés à leur tracé. Aucun segment n’est inventé entre les arrêts.

Exemple de contrôle hors ligne dans un module JavaScript du dépôt

```js
import { departures, findStops, localTime, parisInstant, timetable } from './src/timetable.js'

const { station } = findStops('Vieux Lyon', { x: 0, z: 0 })[0]
const route = timetable().routes.find(line => line.id === 'F2')
const at = parisInstant('2026-12-14', '08:00')
const next = departures(station, at, { route, limit: 3 })
console.log(next.map(d => [d.headsign, localTime(d.time).time]))
// Fourvière à 08:00, 08:05 et 08:10
```
