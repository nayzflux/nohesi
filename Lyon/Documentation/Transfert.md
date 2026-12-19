# Restaurer le projet sur un autre PC

Les modules Unreal et leurs outils de production se trouvent dans le dossier Lyon. Pour jouer avec la reconstruction actuelle, il faut aussi restaurer deux répertoires.

| Contenu à conserver | Fonction |
|---|---|
| `Jeu/Content/Rives` | Matériaux, textures, modèles de végétation et ouvrages Unreal |
| `Jeu/Content/Territoire` | Géométrie, sols, voiture, couches géographiques, carte, guidage et relevé de comparaison |

## Créer la copie locale

Sur la machine qui contient la ville, fermer le jeu et lancer la commande suivante dans Lyon avec Python 3.13.

```powershell
python Outils/contenu_lyon.py
```

Le script crée `Cache/Transfert/Lyon-Contenu.zip` et `Lyon-Contenu.sha256`. Il vérifie l’intégrité de chaque entrée avant de finaliser le ZIP. Pour choisir une autre destination, utiliser `--sortie` suivi du chemin de l’archive. Prévoir un support acceptant les fichiers de plus de 4 Go.

## Restaurer et contrôler

Copier ces deux fichiers sur la nouvelle machine. Dans un clone propre, ouvrir PowerShell dans le dossier Lyon. Cet exemple suppose que les deux fichiers se trouvent dans ce dossier. Le ZIP contient les chemins relatifs à partir de `Jeu/Content`.

```powershell
$attendu = ((Get-Content .\Lyon-Contenu.sha256 -Raw) -split '\s+')[0]
if ((Get-FileHash .\Lyon-Contenu.zip -Algorithm SHA256).Hash -ne $attendu) { throw 'Archive incomplète' }
if ((Test-Path .\Jeu\Content\Rives) -or (Test-Path .\Jeu\Content\Territoire)) { throw 'Utiliser un dossier de restauration vide' }
tar.exe -xf .\Lyon-Contenu.zip
if ($LASTEXITCODE) { throw 'Extraction incomplète' }
.\Outils\Moteur.ps1 compiler
$profil = @('-LyonDistance=.63','-NoLyonNatif','-NoLyonPCG')
.\Outils\Moteur.ps1 commandes -Options $profil
.\Outils\Moteur.ps1 test -Options $profil
.\Jouer-Lyon.cmd
```

Si le moteur est installé dans un autre répertoire, définir la variable `LYON_UNREAL` sur le dossier UE_5.9. Le test de commandes simule les entrées dans le moteur. Il vérifie notamment le transfert vers Villeurbanne et Bron, le retour sur le pont et la conservation de la position si le sol est absent.

## Reprendre la production

Le ZIP couvre le contenu nécessaire au jeu. Les données brutes et les fichiers intermédiaires utilisés pour reconstruire les secteurs restent dans `Donnees` et `Cache`. Pour poursuivre les travaux SIG sans télécharger à nouveau ces sources, les conserver séparément avec leurs licences et millésimes. Éviter les jonctions de laboratoires pendant la copie.

Les scripts de génération et leurs prérequis sont décrits par thème dans ce dossier. Avec les caches nécessaires, `Outils/ville/plan_conduite.py` puis `Outils/ville/guidage.py` régénèrent la carte et le graphe orienté. `Outils/ville/matieres_ue.py` reconstruit les matériaux dans l’éditeur. Les chemins des environnements Python donnés dans les fiches de production sont des exemples à adapter.
