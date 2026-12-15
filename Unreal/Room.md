# Salons privés à La Doua

Un salon de balade réunit jusqu’à six pilotes sous Unreal ou dans le navigateur. Les deux versions utilisent le même serveur et le même code à dix caractères.

## Sur le même PC

Depuis la racine du dépôt, préparer et lancer le serveur du jeu web. La compilation web est nécessaire à la première installation ou après une mise à jour.

```powershell
npm ci
npm run build
npm start
```

Le serveur écoute par défaut sur [127.0.0.1:4180](http://127.0.0.1:4180). Le laisser actif dans cette fenêtre. Dans une autre fenêtre PowerShell ouverte à la racine du dépôt, lancer le jeu.

```powershell
.\Unreal\Jouer.cmd -Room=CREATE -PlayerName=Camille
```

Communiquer le code affiché aux autres pilotes. Pour rejoindre depuis Unreal, remplacer le code d’exemple par celui du salon.

```powershell
.\Unreal\Jouer.cmd -Room=AB23CD45EF -PlayerName=Alex
```

Dans la version web, ouvrir **Multijoueur**, saisir le code puis choisir **Rejoindre**. Utiliser le plan pour se téléporter avenue Gaston Berger à Villeurbanne. Les pilotes à l’extérieur du secteur restent comptés dans le salon. Ils deviennent visibles dans Unreal dès leur entrée à La Doua. Si deux voitures se superposent au départ, avancer de quelques mètres pour les distinguer.

## Serveur distant

Pour utiliser un serveur web existant, indiquer son origine HTTPS exacte avec `-RoomServer`. L’exploitant configure `RUSH_ORIGIN` selon les instructions du [jeu web](../README.md). Utiliser un serveur de confiance qui accepte directement les requêtes à `/api/race`. Le client envoie le pseudo, la position et les commandes de conduite au serveur sélectionné.

```powershell
.\Unreal\Jouer.cmd -Room=CREATE -PlayerName=Camille -RoomServer=https://jeu.example.org
```

Tous les pilotes utilisent le même serveur. Le client accepte HTTP sur `localhost` et `127.0.0.1` pour les essais locaux. Sans option de salon ni connexion depuis le menu, aucune position n’est transmise.

## Fonctionnalités partagées

Le salon synchronise les positions et orientations des pilotes, la vitesse, le braquage et les feux stop. Le client Unreal interpole les mouvements entre les mises à jour et affiche les pseudos à proximité. Les voitures des autres pilotes se traversent.

Choisir **Balade libre**, désactiver les collisions entre pilotes et régler le trafic web sur zéro. Un salon créé dans Unreal applique directement ces réglages. Le trafic civil, les dégâts et les courses restent locaux. Les courses web couvrent des parcours hors de La Doua. Si l’hôte active les contacts ou choisit une course, le client Unreal quitte le salon.

Une sortie normale libère la place dès réception de la requête de départ. Après une coupure, le serveur libère la place au bout de 90 secondes d’inactivité. Les salons disparaissent au redémarrage du serveur.

