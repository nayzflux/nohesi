# Voirie de Bellecour au cours Gambetta

Le lot figé le 19 décembre 2026 à 09 h 07 UTC couvre les chaussées de la rue de la Barre, les deux têtes du pont de la Guillotière, les carrefours des quais, la place Gabriel-Péri et le cours Gambetta jusqu’à Victor-Basch. La [trajectoire de contrôle](../Cache/voirie/route.json) part de l’est et rejoint Bellecour en traversant le [pont](pont.md), construit dans un lot distinct.

## Remise au moteur

Les [26 fichiers NPZ](../Cache/voirie/meshes) totalisent 202 160 triangles et 3 419 560 octets. Les coordonnées E, N en Lambert-93 et les hauteurs NGF-IGN69 sont absolues et en mètres. Les tableaux `vertices` sont en float64, les indices de faces en int32 et les couleurs sRGB en uint8. Les faces sont orientées dans le sens antihoraire depuis l’extérieur.

| Rôle | Géométrie et intégration |
|---|---|
| `road` | `chaussees.npz` couvre 31 115 m², `tremies.npz` couvre 4 849 m². Conserver les deux niveaux pour les collisions, avec sélection du niveau au placement. |
| `ground` | Trottoirs et parvis de l’Hôtel-Dieu, 34 968 m² au total. Les contremarches sont verticales. La rampe sud de Courmont est évidée sur 82,79 m² pour le lot du parking. |
| `barrier` | Faces des bordures, séparateurs, soutènements et sous-faces des deux trémies. |
| `decal` | Peinture, 4 rails et gorges du T1, chaperons, emprises végétales, fonte et bandes d’éveil. Sans collision et sans ombre portée. Chaque couche épouse les triangles du support avec un décalage entre 3,5 et 15 mm. |

[masque.geojson](../Cache/voirie/masque.geojson) décrit la découpe des photos, accès de Courmont compris. [ouvrages.geojson](../Cache/voirie/ouvrages.geojson) couvre le couloir souterrain en totalité. [ouvertures.geojson](../Cache/voirie/ouvertures.geojson) décrit uniquement les portions découvertes. Les [41 coupes XYZ](../Cache/voirie/raccords.geojson) indiquent les raccords extérieurs, avec leur niveau. La coupe 7, rue des Marronniers, est piétonne. La présence d’un support plat sous les pavés ne vaut pas autorisation de circulation. Les quatre dernières coupes correspondent à Victor-Basch, Mortier, Basse-Combalot et Montebello.

## Vérifications faites avant le gel

- Trajet de 1 169,3 m, rayon horizontal minimal de 92,9 m. Distance minimale de l’axe à la limite du polygone routier de 2,76 m. La trajectoire reste une ligne de validation et ne décrit pas toutes les voies autorisées.
- Les cinq lignes échantillonnées tous les 25 cm au plus, au centre et avec déports de ±0,85 et ±1,05 m, rencontrent toutes la chaussée ou le tablier. Sur l’axe, pente maximale mesurée sur les triangles de 4,23 % et écart vertical maximal de 7,1 mm avec la trajectoire interpolée. Dévers maximal de 3,81 % sur une voie de roues de 1,70 m. Ces contrôles portent sur les archives, avant import dans Unreal.
- Sur 1 001 positions par extrémité de chaussée, les écarts verticaux entre les surfaces du pont et de la rue atteignent 4,1 mm à l’ouest et 5,6 mm à l’est. Ces chiffres mesurent le raccord numérique.
- Sur 150 points cotés FPC distincts, à plus de 45 cm de la limite de la chaussée et hors couloir souterrain, l’écart absolu médian vaut 2,9 cm, le 95e centile 13,3 cm et le maximum 20,9 cm. Ces cotes comparent des produits de levé de dates différentes.
- Sur le parvis de l’Hôtel-Dieu, 48 481 retours LiDAR ont servi à l’ajustement, avec résidu médian de 2,3 cm et 95e centile de 9,8 cm. Le niveau inférieur des ouvrages FPC 1317 et 1318 suit les cinq profils du lot [relevés](releves.md) à 7 mm près. Il s’agit d’une interpolation sous les dalles, sans mesure continue. Aucun passage bas n’a été ouvert pour 1319.
- Les 26 archives ont été relues avec contrôle des faces et des couleurs. Aucun pied d’arbre relevé ne coupe la chaussée. Le [détail des finitions](../Cache/voirie/details.json) compte notamment 178 fosses en sol minéral, 78 grilles et 65 plaques. Douze emprises d’affleurants en conflit avec le tram, les aménagements ou la peinture sont omises.

## Sources et hypothèses

Métropole de Lyon, orthophotographie 5 cm et LiDAR du millésime 2023, [limites de voirie PCRS](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-limite-de-voirie), [chaussées et trottoirs PVO](https://www.data.gouv.fr/datasets/chaussees-et-trottoirs-de-la-metropole-de-lyon), [affleurants PCRS](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-affleurant-enveloppe), fond de plan communautaire et autres couches WFS. Les [15 notices et licences](../Donnees/voirie/notices.json) ainsi que les fichiers `*.meta.json` conservent les provenances, dates d’extraction du 19 décembre 2026, requêtes et empreintes SHA-256. Les notices indiquent Licence Ouverte ou lov2. Plusieurs références historiques FPC sont archivées depuis le 15 janvier 2026.

Le fond de plan fournit la trame des bords de chaussée. Les lignes PCRS et l’orthophoto complètent les îlots et les nouvelles avancées. Les hauteurs des bordures sont estimées à 12,2 cm et descendent à 1,8 cm aux traversées. Les teintes de trottoir sont guidées par le type de revêtement du PVO. La géométrie des 31 groupes de passages piétons reprend les bandes visibles et restitue les parties masquées. Les symboles, profils des grilles et 44 bandes d’éveil sont interprétés. Les quatre rails sont interpolés entre deux relevés PCRS autour du carrefour. Des vues Panoramax IGN de juin 2026 ont servi à vérifier la piste ocre et le sens des couloirs de bus. Aucune photographie de rue n’est plaquée sur la chaussée. Le secteur n’est pas à jour en temps réel.

## Reprise sur un autre ordinateur

Copier les fichiers figés dans `Cache/voirie` avec ceux du pont et des autres lots avant tout essai. Les scripts sont dans [Outils/voirie](../Outils/voirie). Depuis la racine du projet, `python Outils/voirie/acquisition.py` vérifie les 15 extractions locales sans réseau. Ajouter `--fetch` uniquement pour récupérer les sources manquantes. Un rafraîchissement du WFS peut changer des identifiants de lignes et requiert de revoir les raccords. Installer les [dépendances SIG](../Outils/geo-requirements.txt).

La fabrication requiert les sorties des relevés, les profils et la trajectoire inverse du pont, les crêtes du Rhône, l’inventaire des arbres, les ouvertures de Courmont, les retours LiDAR des marches de l’Hôtel-Dieu et le PCRS des marches dans `Donnees/rhone`. Dans `Outils/voirie`, l’ordre d’assemblage manuel de cette version est reproduit ci-dessous. Les scripts isolés ne reconstituent pas à eux seuls les 26 archives. Utiliser une copie de travail pour préparer un autre lot.

~~~python
from itineraire import *
from marches import Parvis
from projection import Support
from raccords import publier_coupes
from peinture import peinture
from tramway import tramway
from tremies import ouvrages
from details import appliquer
import carto, releve_marquages

CACHE.mkdir(exist_ok=True, parents=True)
publier(*emprises())
carto.load.cache_clear()
carto.src.cache_clear()
a,b = wc("chaussees"), wc("trottoirs")
if not (CACHE/"candidats.npy").exists():
    releve_marquages.analyser()
t = Altitudes(a,b)
t.parvis = Parvis()
patch = t.parvis.emprise(b)
b0 = clean(b.difference(patch),.002,.01)
surface("chaussees",a,t.road,ASPHALT,"asphalt","road",1.5)
surface("trottoirs",b0,t.ground,CONCRETE,"concrete","ground",2.)
bordures(t)
t.parvis.construire(patch)
export("parvis.geojson",[(patch,{"role":"marches"})])
trajet(t,True)
publier_coupes(t)
route = Support.lire(dossier=STAGE)
sol = Support.lire("trottoirs",dossier=STAGE)
peinture(route,a)
tramway(route,a)
ouvrages(STAGE)
appliquer(route,sol,a,b0,wc("marquages"),wc("tram"))
# Vérifier les surfaces dans Cache/voirie/staging avant publier_maillages().
~~~

## Prochaine passe

1. Rouvrir l’accès souterrain de Bellecour vers E 842 526, N 6 519 249. L’orthophoto et les retours du sol confirment une trémie aujourd’hui couverte par le trottoir lissé. La cote FPC y diffère de 3,28 m. Vérifier également l’écart de 90 cm au bord de la paroi Gailleton vers E 842 726, N 6 519 099, où les retours LiDAR confirment la cote basse de la chaussée.
2. Examiner en conduite les pentes locales au raccord de la bretelle Gailleton, les faces étroites du bord du tram et les trois sondes régionales sur les terre-pleins ou une bordure. Le test de l’axe principal ne valide pas toutes les rues adjacentes.
3. Relever les transformations de Gabriel-Péri intervenues après le vol de 2023. Vérifier la signalisation et l’accessibilité des bandes d’éveil. Consolider l’assemblage manuel en une commande et enregistrer les contrôles en tests de régression avant d’étendre le domaine.
