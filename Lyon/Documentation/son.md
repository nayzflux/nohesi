# Le son au volant

Le composant natif `UPaysageSonore` produit une piste stéréo à la place du conducteur. La même piste suit l’auto en vue extérieure. Il faut une seule instance active par joueur. Un véhicule de circulation ne doit pas recevoir sa propre copie du paysage complet.

Le V6 est une création destinée à la berline du jeu. Aucun échantillon de constructeur, d’un autre jeu ou d’un micro de rue n’est utilisé. Les ambiances urbaines et le Rhône sont des évocations, sans prétention de reproduire une prise de son géolocalisée.

## Branchement Unreal

Dans ce projet, `AConducteur` crée l’instance `Ambiance` et `ARivesMode` lui transmet les données de conduite. Le module `Rives` inclut les dépendances `AudioMixer` et `AudioExtensions`. Le mode `jeu` de `Outils/Moteur.ps1` autorise la lecture. Les modes de vérification lancés avec `-NoSound` la désactivent.

Le composant se crée sur le véhicule piloté. Le propriétaire conserve le pointeur dans une propriété Unreal. Le composant envoie le signal au mélangeur du jeu, stéréo déjà spatialisée au point d’écoute. Éviter une seconde spatialisation 3D de ce signal.

```cpp
// Déclaration dans la classe du véhicule
UPROPERTY()
TObjectPtr<class UPaysageSonore> Son;

// Dans le .cpp, inclure "PaysageSonore.h", puis dans le constructeur
Son = CreateDefaultSubobject<UPaysageSonore>(TEXT("Son"));

// Sur le fil de jeu, après la physique et la sélection de la caméra
Son->Conduire(DeltaSeconds, Auto.Rpm, Auto.Charge, Auto.Vitesse, Auto.Rapport,
              Auto.Glisse, Humide, Fleuve, Trafic, Cockpit, Klaxon, Tunnel, Impact);
```

| Paramètre | Valeur |
| --- | --- |
| DeltaSeconds | Durée de la mise à jour en secondes. Le mélangeur cadence la synthèse indépendamment du rendu. |
| Rpm, Charge | Régime en tr/min, charge moteur de 0 à 1 |
| Vitesse, Rapport | Vitesse signée en m/s, rapport de boîte positif en marche avant, négatif en marche arrière |
| Glisse | Dérive ou blocage de 0 à 1 |
| Humide | Chaussée sèche à 0, mouillée à 1. Pilote aussi le crépitement de pluie. |
| Fleuve | Présence du cours d’eau au point d’écoute de 0 à 1 |
| Trafic | Intensité sonore locale estimée du trafic de 0 à 1 |
| Cockpit, Klaxon, Tunnel | Vue intérieure, avertisseur maintenu et passage couvert |
| Impact | Intensité ponctuelle de 0 à 1. Remettre à 0 après l’événement. |

Le modèle fait varier les impulsions des six cylindres, l’admission, les deux lignes d’échappement et la transmission. Un quatre-temps à six cylindres produit trois combustions par tour. La cadence attendue est donc le régime divisé par 20, en hertz. La marche arrière, les transitions de rapport et la fermeture du papillon ont des signatures distinctes. Les aspérités, la friction, l’eau et le vent partagent des composantes graves et des détails stéréo. Les passages sous ouvrage changent les premiers rebonds et le temps de décroissance. La cabine atténue les aigus et laisse davantage passer les vibrations graves.

## Contraintes de fonctionnement

Le moteur audio tire des blocs stéréo à 48 kHz, deux valeurs flottantes par trame. Les paramètres passent par un triple tampon et les événements brefs par des indicateurs atomiques consommés au prochain bloc. Le calcul du son ne lit aucun acteur ni fichier et n’attend jamais le fil de jeu. Le rendu peut changer de fréquence d’images sans changer la hauteur du moteur. Après une seconde sans mise à jour de la conduite, la couche de synthèse revient au ralenti. Le composant s’abstient de créer un lecteur si le monde n’autorise pas l’audio ou si le son est désactivé.

L’environnement acoustique n’est pas calculé par tracé de rayons. Les échos reposent sur deux réflexions latérales et quatre lignes de retard amorties. Les passages de véhicules sont synthétisés avec une densité pilotée par le jeu, sans lien individuel avec un véhicule visible. L’indicateur de pluie combine chaussée mouillée et précipitations. Les gouttes s’effacent sous un ouvrage, les projections des pneus restent audibles.

## Essai autonome

Depuis le dossier du projet, avec Python et NumPy, utiliser MSVC et les outils natifs C++ sous Windows, ou un compilateur C++20 sous Linux.
```powershell
python Outils/son/essai.py --conduite
```

Le banc compile directement le même code de synthèse que le jeu en excluant l’interface Unreal. Sans l’option `--conduite`, il fonctionne indépendamment du module de dynamique. Il ne lance pas l’éditeur et ne change ni le volume ni le périphérique de l’ordinateur.

* `Cache/son/trajet.wav` présente trente secondes d’essais scénarisés. Il contient le ralenti, trois montées en régime, une transition vers l’habitacle, un tunnel, le klaxon, la pluie, une glisse, un choc et la marche arrière.
* `Cache/son/conduite.wav` rejoue un scénario piloté à 60 images par seconde par la dynamique de la berline lorsque l’option de conduite est activée.
* Les fichiers `*.f32` de contrôle contiennent le PCM brut stéréo en virgule flottante. Les mesures peuvent être relues avec `--mesure-seule`.

Les tests contrôlent la cohérence de 500 000 publications concurrentes et la conservation des événements isolés. Ils vérifient la stabilité du signal selon la taille de bloc, la reprise après gel des commandes, l’absence de valeurs non finies, les niveaux, le rejet du continu, le suivi des ordres moteur et le filtrage de l’habitacle. La piste de saturation force toutes les couches, y compris les chocs répétés et l’avertisseur. Le test intégré ajoute la marche arrière, la glisse et les changements de rapport calculés par la dynamique du véhicule.

## Rejouer une capture hors écran

Enregistrer une ligne de télémétrie par image retenue, dans l’ordre exact des arguments de la fonction de conduite. Utiliser une virgule pour séparer les colonnes, un point décimal pour les nombres et 0 ou 1 pour les booléens. L’en-tête est facultatif. Exemple à 30 images par seconde.

```csv
dt,rpm,charge,vitesse,rapport,glisse,humide,fleuve,trafic,cockpit,klaxon,tunnel,impact
0.0333333333333333,2090,0.28,12.4,3,0,0,0.85,0.6,0,0,0,0
0.0333333333333333,2124,0.31,12.6,3,0,0,0.85,0.6,0,0,0,0
```

```powershell
python Outils/son/essai.py --trace Cache/son/conduite.csv --fps 60
```

Le résultat se trouve dans `Cache/son/rejeu.wav`. La commande remplace ce fichier à chaque exécution. Sans `--fps`, la colonne dt détermine les durées, en secondes. Avec `--fps`, les durées proviennent de la cadence des images livrées. Le rendu arrondit les dates cumulées à la trame stéréo la plus proche pour éviter une dérive, y compris à cadence fractionnaire. Le fichier contient deux canaux PCM 16 bits à 48 kHz. Une trace à 60 images par seconde issue du scénario de conduite donne exactement les mêmes 1 440 000 trames stéréo que la synthèse autonome d’origine.

## Contrôle du 19 décembre 2026

Mesures des sorties autonomes avant le mélangeur Unreal, avec le module de dynamique disponible le jour de l’essai. L’écoute dans le jeu dépend en plus du périphérique, de ses filtres et du niveau du mix.

| Piste de 30 secondes | Intensité intégrée | Crête vraie | Étendue dynamique |
| --- | ---: | ---: | ---: |
| Trajet scénarisé | −18,4 LUFS | −2,1 dBTP | 10,2 LU |
| Trajet avec dynamique | −19,9 LUFS | −6,7 dBTP | 13,9 LU |

Les mesures proviennent du filtre `ebur128=peak=true` de FFmpeg. Aux paliers de 800, 1 600, 2 800, 4 200 et 6 400 tr/min, le pic voisin de l’ordre d’allumage reste à 0,5 Hz au plus de sa valeur théorique. Le passage dans l’habitacle réduit de 2,9 à 4,0 dB le niveau efficace du moteur, véhicule immobile sur ces paliers et de 17,6 à 17,9 dB la bande au-dessus de 3,2 kHz. Les mesures de la pluie et des passages ne sont pas des relevés acoustiques de la Métropole.

