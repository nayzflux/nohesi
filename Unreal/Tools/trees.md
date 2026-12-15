# Arbres du campus

Les modèles de Rico Cilliers [Tree Small 02](https://polyhaven.com/a/tree_small_02)
et [Jacaranda Tree](https://polyhaven.com/a/jacaranda_tree), ce dernier avec les
conseils de Rob Tuytel, proviennent de Poly Haven sous [licence CC0](https://polyhaven.com/license).
Les matériaux utilisent leurs textures 1K de couleur, occlusion, rugosité,
normales et découpe du feuillage. Le tronc et les branches sont simplifiés avec
[meshoptimizer](https://github.com/zeux/meshoptimizer). Les rameaux texturés sont
répartis sur les positions du feuillage du modèle original.

Les deux silhouettes représentent les houppiers étroits et larges. Elles ne
reproduisent pas chaque espèce lyonnaise. Les positions, hauteurs et envergures
proviennent de la carte du jeu. La rotation dépend du même identifiant stable.
Les instances sont décoratives et sans collision.

## Régénération

Les ressources importées sont déjà dans le dépôt. Ces commandes PowerShell,
depuis la racine du dépôt avec les dépendances JavaScript du jeu installées,
permettent de reconstruire les ressources dans un projet sans les arbres.
Pour un changement du relevé seul, la première commande suffit.

```powershell
node Unreal/Tools/trees.mjs
python Unreal/Tools/trees.fetch.py
npm.cmd install meshoptimizer@0.25.0 --ignore-scripts --prefix Unreal/Saved/Trees --no-audit --no-fund
node Unreal/Tools/trees.reduce.mjs
$editor = 'C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
& $editor "$PWD\Unreal\Doua.uproject" -run=pythonscript "-script=$PWD\Unreal\Tools\trees.import.py" -nullrhi -unattended -nop4 -nosplash
```

Le téléchargement se limite au cache local `Unreal/Saved/Trees`.
L'import réutilise les maillages existants et met à jour leurs matériaux.
Le fichier `Unreal/Content/City/Trees.bin` contient sept nombres flottants
32 bits par ligne du relevé, soit les trois coordonnées du pied en centimètres,
le diamètre et la hauteur en centimètres, la rotation en degrés et le modèle.
