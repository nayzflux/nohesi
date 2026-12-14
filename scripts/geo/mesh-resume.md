# Reprendre le relevé des façades 2023

Pause le 14 décembre 2026 à 02 h 02 à Paris. Les images et les profondeurs
restent sur `F:/lyon-work`. Le jeu ne doit embarquer que les paramètres dérivés.
Source [Photomaillage 3D de la Métropole de Lyon](https://www.data.gouv.fr/datasets/photomaillage-3d-de-la-metropole-de-lyon),
millésime 2023, Licence Ouverte 2.0.

Les contrôles ont validé 31 012 vues de base et 3 626 vues municipales.
Après exclusion des anciennes emprises remplacées, il reste **32 749 vues**
sur 10 716 structures, dont 18 820 avec au moins 55 % du mur visible.
La passe à l’ouest du 5e a fourni 1 291 vues. La passe centrale suivante
a projeté 5 469 murs depuis 310 feuilles, avec 458 vues supplémentaires
validées (112 dans le 1er, 226 dans le 2e, 120 dans le 5e). Les retraits
des deux lots sont actualisés. Aucune acquisition n’est active.
La simulation de reprise hors ligne sélectionne **64 243 murs candidats**
et **46 079 feuilles** pour les quatre arrondissements et les abords du
patrimoine. Une façade occultée peut ne produire aucune vue exploitable.

## Reprise

Lancer une seule instance depuis la racine du dépôt. Garder les mêmes repères, les relevés
`facades`, `municipal`, `mesh-2023` et les journaux `mesh-2023/stream-*.jsonl`.
Ces derniers contiennent les empreintes SHA-256 et les rejets déjà examinés.
La commande partage chaque nouvelle feuille en RAM jusqu’à son dernier usage.
Elle ignore les vues publiées et les rejets complets à repère identique.
Certaines feuilles communes à deux passes peuvent être relues.

```powershell
$pause = "F:/lyon-work/mesh-2023/pause-$([DateTime]::UtcNow.Ticks).flag"
Write-Output $pause
python -B -u scripts/geo/mesh_stream.py --districts 69381 69385 69382 69386 --heritage --min-extent .65 --municipal --include-local --fetch --requests 55000 --megabytes 32200 --output-mb 6500 --memory-mb 1200 --interval .25 --reserve-gb 13 --pause-file $pause | Tee-Object -FilePath F:/lyon-work/mesh-2023/stream-common.log -Append
```

Sans `--fetch`, cette commande chiffre le reste hors ligne. Avec le réseau,
prévoir plusieurs heures à 4 requêtes/s maximum. Le décodage et la projection
fonctionnent sur CPU. Pour suspendre proprement,
créer depuis un second terminal un fichier vide au chemin affiché.
La passe finit le mur en cours et enregistre la profondeur avant la couleur.

## Contrôle et intégration

Après l’arrêt des écritures, contrôler les masques et recalculer les retraits
avant la prochaine compilation des façades. Vérifier `$LASTEXITCODE` après
chaque commande Python, y compris si sa sortie passe par `Tee-Object`.

```powershell
python -B scripts/geo/mesh_review.py
python -B scripts/geo/mesh_municipal.py --verify
python -B scripts/geo/mesh_coverage.py --current --heritage
python -B scripts/geo/mesh_recess.py --depth-tiles
python -B scripts/geo/mesh_recess.py --municipal
```
