# Ponts Wilson et de l’Université · reprise de l’étude

**Version jouable du 19 décembre 2026** — Les deux tabliers issus du fond de plan existant restent actifs. Les relevés ci-dessous sont réservés aux futures versions. Aucun maillage ni masque de suppression de ces deux tabliers n’a été livré par ce module. Le [pont de la Guillotière](pont.md) dispose déjà de son modèle détaillé.

| Ouvrage | Objet FPC | Longueur de l’emprise | Largeur moyenne extérieure | Retours LiDAR avec contexte |
|---|---|---:|---:|---:|
| [Wilson](../Cache/ouvrages/wilson/vue.jpg) | 1246 | 203,153 m | 21,926 m | 872 717 |
| [Université](../Cache/ouvrages/universite/vue.jpg) | 6 | 237,751 m | 20,627 m | 940 642 |

## État des relevés

Les dalles existantes ont suffi. Aucun téléchargement supplémentaire. L’[emprise d’étude](../Cache/ouvrages/emprises-etude.geojson) contient les contours FPC en Lambert-93. Les points se mesurent en mètres depuis le milieu du bord ouest, dans la direction du bord est et avec l’amont positif. La transformation tient compte du léger défaut de parallélisme des extrémités. L’écart maximal entre le contour et le quadrilatère d’appui est inférieur à 1 cm pour les deux ponts.

Le dossier de chaque ouvrage sous `Cache/ouvrages` contient l’orthophoto rectifiée à 5 cm, son aperçu et le tableau `lidar.npy`. Les cinq colonnes donnent les deux coordonnées locales, l’altitude NGF-IGN69, l’intensité et la classe. [Le script de mesure](../Outils/ouvrages/survey.py) relit les dalles CC46 et les limites [FPC](../Outils/ouvrages/emprises.json) à partir des caches partagés. Les fichiers sources sont `Donnees/rhone/fpcpont.geojson` et les paires LAZ et TIFF 5 cm de `Donnees/releves`. L’Université utilise 18425_51740. Wilson utilise 18425_51745, 18425_51750, 18430_51745 et 18430_51750.

## Suite proposée

1. Reprendre les fils d’eau du PCRS dans `Donnees/voirie/limitevoiriepcrs.geojson`. Pour Wilson, utiliser les lignes 12024091, 12471428, 12471625, 15143748 en aval et 12024093, 12471429, 12471624, 15143780 en amont. Pour l’Université, utiliser 12063808, 15189090 en aval et 12063807, 15189098 en amont. Les altitudes de ces polylignes sont nulles sur ce secteur. Ajuster les hauteurs sur le LiDAR, avec des points de contrôle réservés.
2. Préparer trois profils par coupe en coordonnées E, N, H, pour les trottoirs aval, la chaussée et les trottoirs amont. Convenir des raccords de rive avec les modules axes et Rhône. La piste cyclable de Wilson est bidirectionnelle en amont. Celle de l’Université est répartie sur les deux trottoirs. Confirmer les usages et les sens de circulation sur des vues de terrain récentes.
3. Relever les arches, les piles, les détails d’éclairage et la signalisation sur les vues Panoramax ouvertes et les notices patrimoniales. Distinguer les parties mesurées des formes interprétées.
4. Livrer les maillages détaillés, les voies de simulation et les contrôles de collision. Ne remplacer les deux tabliers actuels qu’après vérification des raccords et des trajets.

Les sources de la Métropole de Lyon sont le [fond de plan des ponts](https://www.data.gouv.fr/datasets/ponts-de-la-metropole-de-lyon), les [limites de voirie du PCRS](https://www.data.gouv.fr/datasets/pcrs-de-la-metropole-de-lyon-limite-de-voirie), le [LiDAR 2023](https://www.data.gouv.fr/datasets/nuage-de-points-lidar-2023-de-la-metropole-de-lyon) et l’[orthophotographie 2023](https://www.data.gouv.fr/datasets/dalles-dorthophotographie-2023-de-la-metropole-de-lyon), sous [Licence Ouverte 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/).
