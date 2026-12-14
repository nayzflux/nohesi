# Rhône Rush · La Doua

Double-cliquer sur **Jouer.cmd** pour démarrer avenue Gaston Berger. Le lanceur compile le module C++ si nécessaire, puis ouvre directement le jeu. La première compilation des shaders peut prendre quelques minutes.

Le projet utilise Unreal Engine 5.8 sous Windows avec DirectX 12, Visual Studio 2022 et les outils C++ pour jeux. Si le moteur est installé ailleurs, définir la variable `UE_ROOT` vers son dossier `UE_5.8`. Pour travailler dans l’éditeur, ouvrir **Doua.uproject** et cliquer sur **Jouer**. Le niveau de démarrage est vide avant le lancement. Le code instancie le quartier et la voiture à l’exécution.

## Conduite

| Action | Clavier et souris | Manette |
| --- | --- | --- |
| Accélérer | Z, W ou ↑ | RT |
| Freiner puis reculer | S ou ↓ | LT |
| Tourner | Q, A, D ou ← → | Stick gauche |
| Frein à main | Espace | |
| Changer de caméra | C | Y |
| Basculer entre cockpit et poursuite | V | |
| Orienter la caméra extérieure | Glisser avec le bouton gauche, X pour regarder derrière | Stick droit |
| Retour au départ | R | X |
| Pause | P | Start |
| Couper le son | M | |

## Périmètre du port

Cette version solo reprend la balade libre sur 1,9 × 1 km autour de La Doua. Les bâtiments, ouvertures, chaussées, trottoirs, pistes cyclables, rails, arbres et équipements proviennent des données du dépôt. La carte est limitée à ce secteur. Les voitures civiles suivent deux itinéraires locaux.

La 911 GT3 RS est reconstruite par surfaces en C++, avec roues, volant et feux stop animés. La conduite reprend les rapports de boîte, les forces moteur, la masse et la variation du champ de vision du jeu web. La tenue de route et les chocs sont simplifiés. Le relief est échantillonné sous les quatre roues. Les rétroviseurs et les aiguilles du cockpit sont décoratifs. Les textures sont procédurales. Les façades et la végétation restent des approximations des lieux réels.

Les courses, le multijoueur, les services TCL, les poursuites, la météo variable, les dégâts et le rembobinage du jeu web restent hors de cette version.

## Vérification et reconstruction

Depuis le dossier Unreal, lancer `Jouer.cmd -DouaTest -RenderOffscreen -windowed -ResX=1280 -ResY=720 -nosound`. Le test accélère, change de caméra, freine puis recule. Il écrit trois captures dans `Saved/Screenshots/WindowsEditor`, consigne le résultat dans `Saved/Logs/Doua.log` et ferme le jeu.

Les fichiers `Content/City` et `Content/Drive` sont livrés prêts à jouer. Pour régénérer les données après une modification des sources, lancer depuis la racine du dépôt avec Node.js 22 ou supérieur et les dépendances du jeu installées.

```powershell
node Unreal/Tools/buildings.mjs
node --max-old-space-size=8192 Unreal/Tools/streets.mjs
node Unreal/Tools/traffic.mjs
```

Le repère est centré sur les coordonnées du jeu (3000, 170, −2700). Les scripts traduisent les mètres en centimètres avec Z vertical dans Unreal. Chaque lot de triangles est associé à une couleur linéaire, une rugosité, une valeur métallique et un indicateur de collision.

Pour modifier les textures, régénérer les PNG avec Python, NumPy et Pillow, puis lancer le script d’import avec le moteur après compilation du module.

```powershell
python Unreal/Tools/grain.py
python Unreal/Tools/foliage.py
python Unreal/Tools/paving.py
& "C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$PWD\Unreal\Doua.uproject" -unattended -nullrhi -run=pythonscript "-script=$PWD\Unreal\Tools\assets.py"
```

Les [crédits des données et des sons](../public/licences/) et la [licence de la police des enseignes](Tools/SignFont-LICENSE.txt) accompagnent le port.
