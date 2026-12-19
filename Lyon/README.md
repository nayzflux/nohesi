# Lyon · conduite dans la Métropole

Prototype natif C++ pour Unreal Engine 5.9 sous Windows. Le projet se trouve dans [Jeu/Lyon.uproject](Jeu/Lyon.uproject). Les sources du jeu web restent à la racine du dépôt. Le projet Unreal est indépendant de Node.js.

Le trajet Gambetta – Guillotière – Bellecour sert de référence sur 1,17 km. La carte et le routage couvrent les 58 communes. Les chaussées, les bâtiments et les collisions en dehors de l’axe de référence restent de précision variable.

## Démarrage

**Ce dépôt contient le code, la configuration, les outils de génération et les tests.** Le démarrage de la ville complète demande également le contenu local du projet. Les ressources Unreal, les données géographiques et le photomaillage de comparaison sont conservés séparément. Le clonage seul permet de compiler les modules C++.

1. Installer UE 5.9, Visual Studio avec les outils de développement C++ pour les jeux et le SDK Windows.
2. Depuis ce dossier, suivre le [guide de transfert](Documentation/Transfert.md) pour restaurer les répertoires `Jeu/Content/Rives` et `Jeu/Content/Territoire`.
3. Ouvrir PowerShell dans ce dossier.

```powershell
.\Outils\Moteur.ps1 compiler
.\Jouer-Lyon.cmd
```

Le moteur charge la ville à l’exécution depuis le niveau Entry. La fenêtre de l’éditeur peut être vide avant de lancer la partie.

## Explorer

- **M** ouvre la carte. La molette zoome et le bouton gauche maintenu déplace la vue.
- **Maj + clic** téléporte la voiture sur la chaussée accessible près de la cible. Un clic simple calcule l’itinéraire et propose les boutons pour conduire, survoler ou téléporter la voiture.
- **F** détache la caméra puis revient au volant. **C** change de vue. **T** en conduite change l’ambiance.
- **F1** ouvre l’aide. **O** règle la direction, le siège, les miroirs et l’affichage.

[Commandes et tests](Documentation/Commandes.md) · [Réseau](Documentation/reseau.md) · [Navigation](Documentation/navigation.md) · [Dynamique](Documentation/dynamique.md) · [Matières](Documentation/matieres.md) · [Terrain](Documentation/terrain.md)

## Organisation

| Dossier | Rôle |
|---|---|
| `Jeu/Source/Rives` | Simulation du véhicule, caméra, HUD, streaming, collisions et guidage |
| `Jeu/Source/RivesAtelier` | Outils de production pour l’éditeur |
| `Outils` | Générateurs Python, préparation SIG et vérifications |
| `Documentation` | Relevés, provenance des données, tests et limites |

Les fichiers produits dans `Cache`, `Donnees` et `Jeu/Content` sont exclus de cette branche. Certaines fiches de travail font référence à des images disponibles uniquement après génération locale. Consulter les fiches de chaque jeu de données avant toute redistribution.
