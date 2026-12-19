# Façades de Bellecour à la Guillotière

[Voir la rue de la Barre](../Cache/facades/temoin_barre.jpg) · [Voir le pan coupé du quai Gailleton](../Cache/facades/temoin_angle.jpg) · [Voir les vitrines](../Cache/facades/temoin_boutiques.jpg) · [Voir le départ du cours Gambetta](../Cache/facades/temoin_jutard.jpg)

Ces vues de contrôle sont des rendus Blender des maillages installés. Elles comprennent une sélection des couches voisines. Elles utilisent une lumière et un vitrage simplifiés. Le rendu du jeu dépend en particulier du matériau de parallaxe Unreal.

## Portion reproduite

Le lot remplace 28 immeubles sur les deux rives. Il couvre **48 pans d’élévation** et 217 pans de toiture. Les immeubles conservent leurs cours et leurs murs latéraux. Les façades principales et une partie des retours de rue reçoivent les détails en relief. Les façades de cour et murs mitoyens restent simplifiés. L’Hôtel-Dieu, les trottoirs, la signalisation et le manège proviennent d’autres lots.

| Secteur | Adresses | Identifiants CityGML |
|---|---|---|
| Presqu’île nord | 1, 3 et 5 rue de la Barre | 69382AL23, 22, 21 |
| Presqu’île sud | 2 à 18 pairs rue de la Barre, 15 place Bellecour, 1 et 2 quai Docteur-Gailleton | 69382AM1, 2, 25 à 29, 33 à 35 |
| Guillotière nord | 1 à 13 impairs cours Gambetta et 2 place Antonin-Jutard | 69383AL72 à 78 |
| Guillotière sud | 2 à 16 pairs cours Gambetta | 69387AB1 à 4 et 6 à 9 |

Le fichier [masque.geojson](../Cache/facades/masque.geojson) décrit l’union des emprises avant et après calage pour chaque bâtiment. Son aire cumulée de 9 979 m² inclut une bande destinée à éliminer les doublons. L’aire cumulée des bâtiments recalés est de 9 730 m². Les coordonnées sont des mètres Lambert-93, EPSG 2154, avec des cotes IGN69.

## Mesures et hypothèses

1. La maquette BATI 2018 donne les anneaux tridimensionnels de la coque et les pentes de toiture. Le script transforme les coordonnées CC46 en Lambert-93. Les toits suivent les facettes de cette maquette. La texture de toiture est découpée dans l’ortho 2023 à 5 cm, sans image des rues ni des cours dans les marges.
2. Sur 44 fronts, le programme ajuste le pied de façade à la ligne du [PCRS Façade](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-facade). La régression écarte les seuils et retours transversaux. Les angles partagés restent communs à leurs deux pans. Les quatre pans en saillie ou en retrait g01a, g01b, g04r et g06r conservent leur décalage. Les cotes du trottoir sont échantillonnées sur le raster LiDAR du module relevés.
3. Les axes et étages des fenêtres sont saisis sur les vues Panoramax redressées en perspective et confrontés aux obliques CityGML, notamment derrière les arbres du cours Gambetta. Les relevés décrivent aussi des variantes locales, comme la travée d’escalier décalée du 5 rue de la Barre et le fronton à trois baies du 18. Des dimensions ont été interpolées là où le feuillage ou les véhicules masquaient le bâti.
4. Les profondeurs d’embrasure, sections de menuiserie, ferronneries, décors, vitrines, teintes et positions des stores sont des restitutions. Les boutiques comportent des mentions d’activité génériques. Les enseignes réelles, les portraits des médaillons et les intérieurs ne sont pas reproduits. Pour chaque baie, un seul îlot UV couvre le vitrage de 0 à 1 avec origine en haut à gauche. Le moteur peut simuler une pièce derrière le verre.
5. Les 14 élévations texturées utilisent uniquement la maçonnerie des étages. Le traitement élimine les devantures, masque les fenêtres, les enseignes et les objets intrusifs repérés, puis extrait la patine et le relief de la pierre. Les autres façades utilisent des matériaux et géométries procéduraux.

Le [contrôle](../Cache/facades/validation.json) mesure la distance horizontale au trait PCRS le plus proche par échantillonnage à environ 50 cm. Pour les 44 fronts recalés, l’écart médian passe de 47,5 à 1,0 cm. Le 95e centile atteint 43,7 cm après calage. Pour les 48 pans, incluant les ressauts, il reste à 115,7 cm. Ces écarts mesurent la concordance avec le jeu de données employé au calage. Une précision absolue sur le terrain ne peut pas être déduite de ce contrôle. Les seuils interrompent les traits du PCRS. Les altitudes absentes, souvent codées zéro, sont écartées des comparaisons.

### Contrôles de livraison

- 13 fichiers NPZ, deux atlas JPEG de 4 096 pixels de côté et 459 558 triangles.
- 1 285 fenêtres d’étages, 260 baies en pied et 6 jours d’entresol. Les 1 551 îlots de verre couvrent chacun l’intervalle UV complet.
- 1 071 garde-corps individuels, 39 balcons, 16 portes palières, 12 auvents, 26 corniches principales et 34 descentes.
- [Rapport par pan](../Cache/facades/rapport.json), [déplacements PCRS](../Cache/facades/recalage.json), [contrôle de la pierre](../Cache/facades/Pierre_Barre_Jutard_controle.jpg) et [contrôle des tuiles](../Cache/facades/Tuiles_Barre_Gambetta_controle.jpg).

## Reconstruire ou étendre

Depuis la racine du dépôt Lyon, avec l’environnement Python géospatial activé et les couches `Cache/releves/sol.tif`, `Cache/releves/ortho.tif` et `Donnees/voirie/facadepcrs.geojson` disponibles, exécuter les commandes suivantes.

```powershell
python Outils/facades/construire.py
python Outils/facades/valider.py
```

Le premier lancement sur une nouvelle machine peut utiliser `--fetch` pour les sources CityGML, le catalogue et les 14 vues HD. Les fichiers déjà acquis sont réutilisés. `--index` actualise l’index du bâti. `--atlas-local` réemploie les atlas existants lorsque seuls des détails géométriques changent. La validation relit les fichiers avec `allow_pickle=False`, recalcule les îlots par connexité, vérifie les bornes, l’orientation des vitrages, la couverture du sol par les toits et les empreintes des fichiers. Les métadonnées des jeux publics sont conservées dans les dossiers des modules concernés.

Pour une nouvelle rue, définir l’axe de sélection dans `batie.py`, relever les identifiants CityGML et les numéros de surfaces dans `façades_data.py`, puis contrôler les vues avec `reperes.py`, `calage.py`, `releve.py` ou `obliques.py`. Les profils de `plans.py` utilisent une élévation normalisée de 400 × 500. Les profondeurs de `menuiseries.py`, `devantures.py` et `modenature.py` restent métriques. Examiner les jonctions mitoyennes et ressauts dans `recaler.py` et adapter les masques de confidentialité dans `atlas.py` avant tout export. Les planches de repérage brutes sont réservées au travail local.

Le script `temoin_blender.py` lit les NPZ sans modifier la scène de l’utilisateur. Exemple sous Blender 5.3 installé dans le chemin standard de Windows.

```powershell
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b --factory-startup --threads 2 --python-exit-code 1 --python Outils/facades/temoin_blender.py -- barre angle boutiques jutard
```

## Diffusion, attributions et dates

Les jeux ci-dessous relèvent de la [Licence Ouverte Etalab 2.0](https://github.com/etalab/licence-ouverte/blob/master/LO.md). Elle permet l’adaptation et l’exploitation commerciale des informations couvertes. Le jeu diffusé doit conserver l’indication des producteurs et des dates de dernière mise à jour des données réutilisées. Il convient aussi de distinguer les adaptations et de ne suggérer aucun soutien officiel. Les droits éventuels de tiers, les données personnelles et les marques restent à traiter séparément. La [FAQ juridique de Panoramax](https://panoramax.fr/foire-aux-questions/juridique) décrit les attributions et la licence de l’instance IGN.

Conserver [credits.json](../Cache/facades/credits.json) avec les crédits du jeu. Il réunit les liens individuels, les dates de prise de vue et de mise à jour. Les estampilles des fiches de données ont été consultées le 19 décembre 2026. La date de mise à jour du catalogue ne correspond pas nécessairement à un nouveau vol ou à une nouvelle observation de rue.

| Producteur | Information réutilisée | Dernière mise à jour de la fiche de données |
|---|---|---|
| Métropole de Lyon | [Maquettes 3D texturées, campagne 2018](https://www.data.gouv.fr/datasets/maquettes-3d-texturees-2018-des-communes-de-la-metropole-de-lyon) | 2026-12-15 |
| Métropole de Lyon | [PCRS Façade](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-facade) | 2026-12-15 |
| Métropole de Lyon | [Dalles d’orthophotographie 2023](https://www.data.gouv.fr/datasets/dalles-dorthophotographie-2023-de-la-metropole-de-lyon) | 2026-12-15 |
| Métropole de Lyon | [Nuage de points LiDAR 2023](https://www.data.gouv.fr/datasets/nuage-de-points-lidar-2023-de-la-metropole-de-lyon) | 2026-12-15 |

**Crédit de l’atlas de maçonnerie** — © Panoramax, grand lyon et grand-lyon, instance IGN, Licence Ouverte 2.0. Les auteurs ci-dessous correspondent aux identifiants fournis par la source. Les liens ouvrent les prises utilisées pour les textures.

| Élévation | Auteur et lien | Prise de vue | Mise à jour |
|---|---|---|---|
| 2 rue de la Barre | [grand lyon](https://explore.panoramax.fr/?pic=5b86735e-5f50-4734-93b8-fa859c5fbfe1) | 2022-11-29 | 2025-06-02 |
| 4 rue de la Barre | [grand lyon](https://explore.panoramax.fr/?pic=800bab84-d825-4961-9a2a-6ef7688168f8) | 2022-11-29 | 2025-06-02 |
| 6 rue de la Barre | [grand lyon](https://explore.panoramax.fr/?pic=3a59fb2c-336a-436a-84c2-fd3fcea89742) | 2022-11-29 | 2025-06-02 |
| 8 rue de la Barre | [grand lyon](https://explore.panoramax.fr/?pic=3f6f6211-b84f-46ae-a777-7bc996f5e8dc) | 2022-11-29 | 2025-06-02 |
| 10 rue de la Barre | [grand lyon](https://explore.panoramax.fr/?pic=56472bc5-a7bf-486f-80b8-72a696c189c3) | 2022-11-29 | 2025-06-02 |
| 12 rue de la Barre | [grand lyon](https://explore.panoramax.fr/?pic=c1ed5472-15c2-4d94-aa8d-91a8152cb088) | 2022-11-29 | 2025-06-02 |
| 14 rue de la Barre | [grand lyon](https://explore.panoramax.fr/?pic=b3eff8d0-02f3-43f7-959a-5a368e1e7f9c) | 2022-11-29 | 2025-06-02 |
| 16 rue de la Barre | [grand lyon](https://explore.panoramax.fr/?pic=ccd02b7b-523a-4cdb-b0ae-6c1e350cf930) | 2022-11-29 | 2025-06-02 |
| 18 rue de la Barre | [grand lyon](https://explore.panoramax.fr/?pic=0b0a3f1f-2f46-496a-9f46-9fa9ceaac3ff) | 2022-11-29 | 2025-06-02 |
| 18, pan coupé rue de la Barre | [grand lyon](https://explore.panoramax.fr/?pic=16810a1c-64b2-48bd-96ec-858fc4cc75c5) | 2022-11-29 | 2025-06-02 |
| 1 rue de la Barre | [grand-lyon](https://explore.panoramax.fr/?pic=2abf14ec-865b-4941-9a1e-264866cedc42) | 2023-04-13 | 2025-06-02 |
| 3 rue de la Barre | [grand-lyon](https://explore.panoramax.fr/?pic=b3a3ec15-737e-4be3-90a9-b1db418411da) | 2023-04-13 | 2025-06-02 |
| 5 rue de la Barre | [grand lyon](https://explore.panoramax.fr/?pic=98d4bb01-fbfc-4cf7-8e7d-5ef468f8de43) | 2022-11-29 | 2025-06-02 |
| 2 place Antonin-Jutard | [grand-lyon](https://explore.panoramax.fr/?pic=4d950a23-e8e8-47d8-a628-9e3e41d14ddc) | 2023-04-13 | 2025-06-02 |

**Crédit de l’atlas de toitures** — Métropole de Lyon, orthophotographie 2023, dalles mises à jour le 15 décembre 2026, Licence Ouverte 2.0. Découpe, exclusion des bords et reprojection sur la maquette 2018 recalée par le projet.

Les fichiers photo HD et SD, les réponses de l’API et les planches de contrôle des prises originales sont des références locales. L’export du jeu consomme uniquement les deux atlas traités et les données de maillage.
