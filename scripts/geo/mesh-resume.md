# Reprendre le relevé des façades 2023

## Extension à Lyon et Villeurbanne

Le relevé nocturne du 14 décembre 2026 a terminé ses onze étapes. Les 46 079 feuilles du photomaillage ont permis d'examiner 64 243 murs et de retenir 25 153 vues supplémentaires dont 13 459 avec au moins 55 % du mur visible. La compilation qui suit le relevé peut choisir une vue plus ancienne si elle est mieux documentée. Le jeu ne distribue aucune photo.

La sélection élargie couvre les neuf arrondissements, Villeurbanne et les abords du patrimoine. Le plan du 14 décembre compte **117 229 murs candidats** dans 1 138 lots et **97 013 feuilles manquantes** après déduction des vues et rejets complets de la campagne précédente. Les quantités changent en cas de reprise. Les façades sans support, sans repère exploitable ou masquées ne sont pas garanties.

Pour reprendre sur la machine de préparation après une pause ou un redémarrage, lire le statut avant de relancer. Le processus reste autonome une fois lancé. Le PC doit rester éveillé et connecté. La commande de pause laisse finir le mur ou l'étape en cours.

```powershell
python -B scripts/geo/mesh_pipeline.py --status
python -B scripts/geo/mesh_pipeline.py --pause
```

Lancement ou reprise depuis le dépôt, une seule fois après l'arrêt de l'instance précédente.

```powershell
$python = (Get-Command python.exe).Source
Start-Process -FilePath $python -WorkingDirectory (Get-Location).Path -WindowStyle Hidden -ArgumentList @('-B','-u','-X','utf8','scripts/geo/mesh_pipeline.py','--fetch','--whole-city','--device','cuda') -PassThru
```

- Pour lire le plan sans réseau et sans changer le pointeur du dernier calcul, appeler `mesh_stream.py` sans `--fetch` et avec les mêmes filtres de secteur, de patrimoine, de modèles municipaux et d'emprise.
- Les limites de la campagne élargie sont de 110 000 requêtes, 70 Go transférés, 8 Go de nouvelles observations et 14 Go d'observations cumulées. Le débit est limité à quatre requêtes par seconde, avec temporisation sur erreur transitoire et respect du délai indiqué par le serveur. Les feuilles brutes restent en mémoire uniquement, avec une limite de 1,2 Go pour leurs tampons. Le lanceur conserve au moins 13 Go de marge avant de commencer une étape, avec contrôles tous les vingt murs lors de l'acquisition.
- Le statut inclut `acquisition.json` dans le dossier du calcul. Les compteurs `projected` et `saved` désignent respectivement les murs examinés et les vues retenues. `requests` inclut les réessais. Le fichier est actualisé par lot ou par groupe de 30 nouvelles vues, sans dépendance au serveur du jeu. Le verrou est libéré à l'arrêt du processus.
- Pour cette extension, les 382 fichiers GML du projet ont été compressés sur place par NTFS. Les SHA-256 avant et après compression sont identiques. Le gain mesuré sur F est de 9,77 Go. Le LiDAR source, les archives portables et les observations précédentes sont conservés.

## Historique du premier relevé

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
des deux lots sont actualisés. Cet état précède le lancement de la passe autonome.
La simulation de reprise hors ligne sélectionne **64 243 murs candidats**
et **46 079 feuilles** pour les quatre arrondissements et les abords du
patrimoine. Une façade occultée peut ne produire aucune vue exploitable.

## Exécution autonome de la sélection centrale

Le lanceur `mesh_pipeline.py` s’exécute sur la machine de préparation de la carte. Il ne fait appel à aucun agent. Il réutilise les cadres existants, les paires couleur/profondeur, les propositions 2018 dans `F:/lyon-work/vision/paired`, les bibliothèques de vision du disque de travail et les poids versionnés `scripts/geo/labels/lyon.safetensors`. Le jeu distribué n’a aucune de ces dépendances. Les caches pickle doivent provenir de nos propres scripts.

Depuis la racine du dépôt, ces commandes consultent le dernier traitement et demandent une pause.

```powershell
python -B scripts/geo/mesh_pipeline.py --status
python -B scripts/geo/mesh_pipeline.py --pause
```

Pendant l’acquisition, la pause prend effet entre deux murs complets. Les autres étapes s’arrêtent entre deux programmes. Relancer la commande suivante pour reprendre après une pause ou un redémarrage du PC. Elle crée un nouveau journal et reprend les observations déjà traitées. Un verrou système empêche deux lanceurs de travailler sur la même série. Ne pas exécuter manuellement les scripts de traitement du même cache en parallèle.

```powershell
$python = (Get-Command python.exe).Source
Start-Process -FilePath $python -WorkingDirectory (Get-Location).Path -WindowStyle Hidden -ArgumentList @('-B','-u','scripts/geo/mesh_pipeline.py','--fetch','--device','cuda') -PassThru
```

- Sans option ou avec `--plan`, la sélection est calculée hors ligne. Seul `--fetch` autorise le téléchargement. Il couvre ici les 1er, 2e, 5e et 6e arrondissements et les abords du patrimoine recensé, y compris les extensions municipales. Le relevé du 14 décembre indique 46 079 feuilles manquantes. À quatre requêtes par seconde, compter au minimum 3 h 12, auxquelles s’ajoutent le calcul et les contrôles.
- Les limites de la sélection centrale par lancement sont de 55 000 requêtes, 32,2 Go de transfert, 1,2 Go de buffers de données brutes en mémoire et 6,5 Go de nouvelles observations. Le programme conserve 13 Go de réserve sur le disque. Sur une erreur serveur, une incohérence de contrôle ou un dépassement de budget, il s’arrête en inscrivant l’étape en défaut. Consulter le journal avant de relancer.
- Le téléchargement, le décodage, la projection et la mesure des retraits utilisent le CPU. PyTorch utilise CUDA pour localiser les ouvertures sur les murs redressés, avec deux orientations de lecture. `--detect --device cuda` effectue uniquement cette étape hors ligne. `--device auto` permet de choisir le CPU sur une autre machine.
- Après acquisition, les contrôles des masques, des communes et des empreintes précèdent le calcul des retraits, la seconde passe de vision et la compilation stricte. `--finish --device cuda` permet de reprendre cette chaîne sans nouvelle requête. Chaque programme doit terminer avec un code de sortie nul.
- Le suivi se trouve dans `F:/lyon-work/mesh-2023/worker/latest.json`. Le dossier indiqué contient `run.log` et `state.json`. Le statut `ready` indique qu’un candidat `apertures.js` est disponible. Les statuts `done` des modes plan et détection ne produisent pas de carte.
- Avant intégration, vérifier le candidat avec `node scripts/check-facade-geometry.mjs --map=CHEMIN_DU_CANDIDAT`, puis régénérer les retraits associés et l’atlas sur la même version. Le lanceur ne modifie ni les données publiées dans `src/map` ni Git. Il ne lance pas non plus de serveur.

Contrôles du lanceur hors réseau avec `python -B scripts/geo/mesh_pipeline_test.py`.

## Stockage et reprise avant livraison

Sur le poste de préparation, les 749 grilles `roof/heights/*.npy` et les sept grilles `campus/survey/*.f32` sous `lyon-work` sont compressées de façon transparente par NTFS. Le contenu logique des 756 fichiers a été vérifié par SHA-256. Ils occupent ensemble 2,00 Go au lieu de 6,37 Go. Les scripts lisent les mêmes chemins sans étape de décompression. Les caches des façades et les journaux de progression restent disponibles pour la reprise.

Avant de préparer le jeu pour un autre PC, lire `--status` et contrôler le candidat du dossier indiqué. Une campagne encore active peut avoir changé des observations sans avoir compilé le fichier final. Le dernier jeu validé reste indépendant du nouveau candidat.

Pour la prochaine livraison, vérifier les points suivants sur une copie isolée.

1. Après validation des façades et des retraits, lancer les tests puis `npm run build` sur la machine de préparation. Conserver les répertoires de tuiles générés avec le même index.
2. Préparer une archive de jeu avec le serveur local et son environnement d’exécution. `dist/` seul contient le client. Le serveur `scripts/server.mjs` charge aussi les modules de circulation et de dégâts par import dynamique dans `scripts/rooms.mjs`. Vérifier leur présence dans le paquet.
3. Démarrer depuis le dossier extrait, sans accès aux disques de préparation, aux caches Python, aux sources LiDAR et aux données brutes. Vérifier la conduite, les tuiles, le GPS et un salon local. Les services en direct restent facultatifs. Exclure les identifiants, les fichiers de configuration privés et les journaux.

## Reprise manuelle de l’acquisition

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
