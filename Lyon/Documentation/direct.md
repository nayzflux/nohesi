# Lyon · Conditions observées et comptages

Le jeu peut lire [l’instantané local](../Cache/direct/instantane.json) sans accès au réseau. La collecte est manuelle. Chaque observation garde sa date et son lieu réels. Le fichier séparé [comptage du pont de la Guillotière](../Cache/direct/comptages-odbl.json) sert à étudier les rythmes de circulation par quart d’heure.

## Depuis la racine du projet

```powershell
.\Outils\direct\Relever.ps1 -Fetch -Comptages -Tests
```

Le premier lancement interroge les services publics. Pour rejouer les contrôles sans réseau, omettre `-Fetch`. Le paramètre `-Comptages` inclut le relevé historique indépendant. Par défaut, la sortie vise la Guillotière. L’option `-Ville` remplace cette sortie par l’emprise élargie. Les clients doivent relire `bbox`.

Le lanceur cherche un environnement Python local, puis celui du dossier voisin NoHesi. `-Python` accepte un chemin explicite. Pour un autre poste, Python 3.13 et les quatre dépendances du [fichier de versions](../Outils/direct/requirements.txt) suffisent. Les scripts lisent leurs chemins depuis leur propre emplacement.

```powershell
py -3.13 -m venv .\Outils\direct\.venv
.\Outils\direct\.venv\Scripts\python.exe -m pip install -r .\Outils\direct\requirements.txt
.\Outils\direct\Relever.ps1 -Fetch -Comptages -Tests
```

Les commandes Python équivalentes fonctionnent aussi sous Linux et macOS avec l’environnement activé.

```sh
python Outils/direct/actualiser.py --fetch
python Outils/direct/actualiser.py --offline --bbox 842350 6518650 843650 6519550
python Outils/direct/comptages.py --fetch
python Outils/direct/test_direct.py
```

## Contrôle effectué le 19 décembre 2026

Les 15 sources publiques ont fourni des données depuis le poste de développement. La collecte initiale représentait environ 6,7 Mo pour le direct et 3,9 Mo pour le comptage différé. Les contrôles utilisent les caches réels, sans générateur de mesures de substitution.

| Mesure de contrôle | Résultat |
|---|---|
| Pilote, rectangle de 1 300 × 900 m | 21 stations Vélo’v, 4 parcs, 5 chantiers dont 3 dans leur période déclarée, 50 points de comptage CRITER |
| Disponibilité des parkings | 3 correspondances exactes avec Lyon Parc Auto, Antonin-Poncet, République et Fosse aux Ours |
| État des vélos à 08 h 28 UTC | Les 21 stations du pilote avaient des observations trop anciennes pour le seuil de 15 minutes |
| Routes de l’agglomération | 89 débuts de tronçon avec vitesse ou débit, dont 82 également reliés à un état de trafic. Aucun de ces points ne se trouve dans le rectangle du pont |
| Météo à 08 h 00 UTC | Station de Bron, 10 °C, vent du sud de 12,86 m/s, rafales de 19,03 m/s, ciel couvert |
| Rhône à 08 h 00 UTC | Pont Morand, hauteur brute +0,668 m. Le zéro à 161,92 m donne 162,588 m IGN69 en ce seul point |
| Comptage du 5 au 18 décembre inclus | 25 498 intervalles reçus sur 25 536 attendus, 19 canaux, sans remplissage des 38 manques |
| Emprise élargie | 469 stations Vélo’v, 1 047 parcs inventoriés, 30 sites liés à LPA, 208 chantiers, 2 799 points CRITER |

Les valeurs ci-dessus datent de la vérification. Pour la scène, utiliser les dates de l’instantané chargé. Les dix contrôles couvrent notamment les limites d’emprise, la position du pont Morand, la validité temporelle à la seconde, les changements d’heure, la panne réseau, un cache altéré et une première exécution sans données.

## Lecture dans Unreal

Le contrat est `lyon.direct.v1`. La racine contient `generated_utc`, `generated_unix`, `crs`, `vertical_crs`, `bbox`, `sources` et les objets ci-dessous. Les coordonnées `e` et `n` sont en mètres Lambert-93, EPSG:2154. Le client conserve la précision double jusqu’à la soustraction de son origine locale. Les hauteurs absolues renseignées sont en mètres IGN69. Aucune altitude au sol n’est inventée.

- Chaque entrée géographique porte `id`, `source`, `e`, `n`, `observed_utc`, `observed_unix`, `expires_utc`, `expires_unix` et `fresh`. La clé de dédoublonnage est le couple `source` et `id`.
- Les secondes Unix désignent l’UTC. Le décalage d’été ou d’hiver concerne les dates civiles de Paris. Les objets absents valent `null`. Une liste vide signifie uniquement qu’aucun enregistrement exploitable n’est disponible dans ce périmètre.
- Le lecteur vérifie à chaque utilisation `fresh && expires_unix > maintenant_utc`. Les horodatages absents, futurs ou expirés invalident une mesure. Une valeur numérique inconnue reste `null`. Un zéro publié reste un zéro.
- `sources[clé]` fournit l’URL, le producteur, le régime de réutilisation, l’empreinte SHA-256 du flux reçu, les dates de collecte et de publication lorsqu’elles existent, les délais de validité et l’état du dernier accès. `count` correspond aux lignes normalisées avant découpe et jointure.
- `weather`, `river`, `rhone_discharge`, `saone` et `regional_traffic` gardent leurs propres lieux, même hors de la zone de jeu. `traffic` et les autres listes locales suivent `bbox`. Le rectangle `--ville` vaut `[810000,6480000,875000,6550000]`. Ses limites englobent aussi des territoires voisins.

| Objet | Usage prévu |
|---|---|
| `weather` | Température `temperature_c`, point de rosée `dewpoint_c`, vent et rafales `wind_ms` et `gust_ms`, direction de provenance `wind_from_deg` en degrés vrais, pression `pressure_hpa`, visibilité `visibility_m` et indication de borne basse, précipitation et couverture |
| `river` | Station du pont Morand. `stage_m` mesure la hauteur au-dessus du zéro de l’échelle. `elevation_m` vaut `gauge_zero_m + stage_m`. Le champ `validation` distingue les mesures brutes |
| `rhone_discharge` | Débit `discharge_m3s` à Perrache-CNR. Transformer un débit en vitesse locale exigerait la géométrie hydraulique de la section |
| `saone` | Hauteur relative `stage_m` au pont de la Feuillée. L’altitude est laissée vide en raison d’une divergence des références |
| `traffic`, `regional_traffic` | Une ligne de type `road_measurement` contient `road`, `direction`, `speed_kmh` et `flow_rate_reported`. Les lignes `traffic_status` portent `state` avec leur propre horodatage. `e_end` et `n_end` sont les coordonnées de fin des tronçons DIR |
| `regional_status` | Nombre de sites reçus et localisés, décompte des états récents sur l’ensemble de la publication TraficLyon. Les états inconnus ou périmés en sont exclus |
| `traffic_reference` | Inventaire historique CRITER. Utiliser `year`, `vehicle_type`, `weekday_total` et `peak_hour_total` par point et voie. Éviter les sommes automatiques entre canaux d’un même poste |
| `events` | Bulletin routier avec `name`, `impact`, `start`, `end` et `in_window`. `published_unix` sert à expirer le bulletin. La date d’observation propre à l’événement reste distincte |
| `works` | Chantiers prévus, géométries découpées en Lambert-93, `impact`, `verification`, dates civiles inclusives, `in_window` et `schedule_current`. Indiquer un chantier nécessite ces deux indicateurs. Une déviation exige une confirmation supplémentaire |
| `bikes` | `capacity`, `available`, `free_stands` et `status`. Vérifier la fraîcheur et l’ouverture de la station avant de placer des vélos disponibles |
| `parking` | Parc d’origine, capacité déclarée, entrée, gabarit et, pour les correspondances LPA, `available` et `closed`. Un dépassement de la capacité déclarée active `capacity_conflict` et invalide le nombre disponible |
| `parking_live` | Vue des relevés associés. Elle reprend aussi les parcs LPA déjà inclus dans `parking`. Ne pas additionner ces deux listes |
| `transit` | Véhicules TCL avec `line`, `bearing_deg`, `direction` et une référence opaque, seulement sur autorisation |

## Validité et consommation réseau

`Donnees/direct` contient une seule version normalisée par source avec son empreinte et son délai minimal de nouvelle tentative. Les flux sont bornés en octets, en durée et en nombre de requêtes. Les téléchargements utilisent HTTPS. Les écritures passent par un fichier temporaire sur le même volume avant remplacement. Aucun identifiant n’est nécessaire pour le parcours par défaut.

Le mode `offline` recalcule les expirations depuis les heures publiées. Un accès trop rapproché produit `cooldown`. En cas d’échec, `fallback` conserve le dernier relevé vérifié sans lui redonner une date récente. `missing`, `retry_later`, `unavailable` ou `requires_authorization` indiquent les autres cas. Si toutes les sources sont absentes, la commande retourne le code 2 et laisse intact l’éventuel instantané précédent.

| Sources | Intervalle minimal | Durée de validité retenue |
|---|---|---|
| Bron et Saint-Exupéry | 10 min | 75 min après le METAR |
| Hauteurs du Rhône et de la Saône | 10 min | 90 min |
| Débit du Rhône | 20 min | 150 min |
| Statut DIR, Vélo’v, LPA | 2 min | Respectivement 15, 15 et 10 min |
| Vitesses et débits DIR | 6 min | 20 min |
| Bulletin routier national | 5 min | 30 min après publication et dans sa période |
| Chantiers | 1 h | Programmation reconsultée depuis moins de 36 h |
| Inventaires et référentiels | 24 h | Références historiques ou spatiales |
| Comptage différé | 6 h | Historique uniquement |

Ces délais sont des choix de rendu du projet. Les valeurs d’origine restent accessibles même si leur délai est dépassé.

## Origine et réserves d’usage

### Météo et cours d’eau

Le [service METAR de NOAA Aviation Weather Center](https://aviationweather.gov/data/api/) fournit des observations de station. Bron `LFLY` a priorité, avec Saint-Exupéry `LFLL` en secours. Le taux de couverture est le milieu de la classe en octas de `cloud_code`. Par exemple `BKN` représente 5 à 7 octas. Un code de ciel sans nuages significatifs ne permet pas de déduire une couverture nulle. `none_reported` signifie qu’aucune précipitation n’est signalée dans le groupe de temps présent. Ce champ ne mesure ni les millimètres tombés ni l’état de la chaussée. Les éventuels droits des producteurs tiers doivent être vérifiés avant redistribution, conformément aux [mentions de NOAA](https://www.weather.gov/disclaimer).

Les relevés d’eau proviennent de [Hub’Eau, hydrométrie](https://www.data.gouv.fr/dataservices/hubeau-hydrometrie) et de [Vigicrues](https://www.vigicrues.gouv.fr/categorie/2). Conserver le crédit © VIGICRUES et la date de mesure. Le niveau du [pont Morand](https://hydro.eaufrance.fr/stationhydro/V300002001/fiche) utilise le relevé le plus récent, avec priorité à la mesure millimétrique Hub’Eau en cas d’égalité. Le [débit de Perrache-CNR](https://hydro.eaufrance.fr/stationhydro/V300002002/fiche) est converti de litres par seconde en mètres cubes par seconde. Le [zéro du pont de la Feuillée](https://hydro.eaufrance.fr/stationhydro/U472002001/fiche) est indiqué à 160,05 m dans HydroPortail et à 161,05 m dans [le référentiel Hub’Eau](https://hubeau.eaufrance.fr/api/v2/hydrometrie/referentiel/stations?code_station=U472002001). Cette divergence interdit ici de calculer une altitude absolue fiable. Les mesures servent exclusivement à une ambiance de jeu.

### Circulation et mobilier

Les jeux publics de la Métropole de Lyon utilisés pour les [chantiers](https://www.data.gouv.fr/datasets/chantiers-perturbants-de-la-metropole-de-lyon), les [comptages CRITER](https://www.data.gouv.fr/datasets/comptage-criter-de-la-metropole-de-lyon), les [stations Vélo’v avec JCDecaux](https://www.data.gouv.fr/datasets/stations-velov-de-la-metropole-de-lyon-disponibilites-temps-reel), les [parkings](https://www.data.gouv.fr/datasets/parkings-de-la-metropole-de-lyon) et les [disponibilités de Lyon Parc Auto](https://www.data.gouv.fr/datasets/parkings-lyon-parc-auto-de-la-metropole-de-lyon-disponibilites-temps-reel) relèvent de la Licence Ouverte 2.0. Pour les vélos, seule la date `last_update` de la station détermine la fraîcheur. Une republication récente du flux ne suffit pas. LPA est associé par l’identifiant exact du fournisseur. Conserver les crédits et les dates mis à disposition dans le fichier.

[Bison Futé, circulation](https://transport.data.gouv.fr/datasets/etat-de-circulation-en-temps-reel-sur-le-reseau-national-routier-non-concede/?locale=fr) et [événements routiers](https://transport.data.gouv.fr/datasets/evenements-routiers-sur-le-reseau-routier-national-non-concede?locale=fr) sont fournis sous Licence Ouverte 2.0 par les DIR et le ministère chargé des Transports. Le référentiel examiné avait vingt en-têtes pour dix-neuf champs de données. Le lecteur vérifie donc les noms et la position des colonnes de coordonnées à partir de la fin de la ligne. Les exploitants inconnus, les coordonnées manquantes et les correspondances ambiguës sont exclus. Les bornes DIR ne suffisent pas à modéliser le tracé d’une route. `flow_rate_reported` garde le débit horaire publié, parfois élevé, à contrôler avant de le transformer en densité de véhicules. L’extraction des événements se fonde sur les points fournis. Un événement linéaire traversant une zone sans aucune borne dans celle-ci peut être omis.

### Comptage différé au pont

Le fichier `lyon.comptages.v1` associe les [sites](https://www.data.gouv.fr/datasets/sites-de-comptage-de-la-metropole-de-lyon), les [canaux](https://data.grandlyon.com/fr/datapusher/ws/rdata/pvo_patrimoine_voirie.pvocomptagechannel/all.json?site_id__eq=300022560&maxfeatures=60) et les [mesures](https://www.data.gouv.fr/datasets/mesures-de-comptage-de-la-metropole-de-lyon) de la Métropole de Lyon. Cette extraction indépendante reste sous [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Conserver l’attribution et la licence, et examiner les obligations de partage applicables à une éventuelle diffusion publique de la base dérivée.

Le site `300022560` est localisé à `842791.255, 6519161.589`. Le programme limite les requêtes à ce site, aux canaux récemment mis à jour avec un pas de 900 secondes et aux 14 journées civiles précédentes. Chaque ligne `series[]` contient son descripteur `channel` et ses tableaux `samples` et `median_by_local_quarter`. Les colonnes sont nommées à la racine. `n` dans un profil indique le nombre de mesures de la médiane. Deux semaines offrent au plus deux occurrences usuelles d’un créneau hebdomadaire. Ce faible effectif ne justifie aucune extrapolation saisonnière.

Les canaux « Voitures Itinéraire » et « Voitures Virage route » ont publié respectivement 3 018 et 4 482 passages le 18 décembre. Conserver chaque libellé et chaque sens du producteur séparément. Tout intervalle manquant reste absent et `total_if_complete` vaut `null` pour une journée incomplète. Les jours de changement d’heure utilisent 92 ou 100 créneaux. Ce relevé différé est exclu du calcul d’une observation en direct.

### Flux sous autorisation

Les accès anonymes à l’[état du trafic métropolitain](https://www.data.gouv.fr/datasets/etat-du-trafic-de-la-metropole-de-lyon-disponibilites-temps-reel), aux [événements métropolitains](https://data.grandlyon.com/portail/fr/jeux-de-donnees/evenements-routiers-metropole-lyon-disponibilites-temps-reel/api), au [flux agrégé des parcs](https://www.data.gouv.fr/datasets/parkings-de-la-metropole-de-lyon-disponibilites-temps-reel) et aux [positions TCL](https://data.grandlyon.com/portail/fr/jeux-de-donnees/positions-en-temps-reel-des-vehicules-du-reseau-des-transports-en-commun-lyonnais/info) ont répondu HTTP 401. Le flux public LPA reste opérationnel.

Les connecteurs optionnels exigent un [compte habilité](https://data.grandlyon.com/portail/fr/connexion) et l’examen de la [licence Mobilités](https://data.grandlyon.com/portail/fr/assets/licences/Licence_mobilit%C3%A9s_V_02_2021.pdf). Leur fonctionnement une fois connecté reste à qualifier. `-Fetch -Mobilites` demande le compte au terminal et masque le mot de passe. Aucun secret n’est écrit dans les fichiers. Les requêtes authentifiées restent limitées au serveur de la Métropole et refusent les redirections. Seuls les relevés normalisés sont gardés localement. Pour les relire sans réseau il faut également indiquer `-Mobilites`. Écarter ces caches du paquet de jeu tant que les droits de diffusion ne sont pas établis.
