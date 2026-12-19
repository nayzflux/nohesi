#pragma once
#include "CoreMinimal.h"

enum class EPanneau : uint8 { Jeu, Pause, Carte, Aide, Options, Quitter };
enum class EOption : int32 { Profil, Stick, Souris, Inverser, Regard, Champ, SiegeH, SiegeX, Taille, Rendu, Miroirs, Disposition, Ecran, Reinitialiser, Nombre };

struct FPreferencesRives
{
    int32 Direction=1, Zone=9, Sensibilite=100, Inversion=0, RegardDirect=1;
    int32 ChampSiege=97, Hauteur=0, Avance=-5, Taille=100, Rendu=1, Miroirs=2, Disposition=0;
    void Charger();
    void Sauver() const;
    void Ajuster(EOption Option,int32 Delta);
    FString Valeur(EOption Option) const;
};
struct FCibleRives
{
    FBox2D Rect;
    int32 Rang=0;
    int32 Delta=0;
};

namespace Lyon
{
    inline constexpr double Etapes[4]={18.,515.,739.,1015.};
    inline const TCHAR* Halte(int32 I)
    {
        static constexpr const TCHAR* Noms[]={TEXT("Cours Gambetta"),TEXT("Place Gabriel-Péri"),TEXT("Pont de la Guillotière"),TEXT("Rue de la Barre")};
        return Noms[FMath::Clamp(I,0,3)];
    }
    inline const TCHAR* Vue(int32 I)
    {
        static constexpr const TCHAR* Noms[]={TEXT("Poursuite"),TEXT("Cockpit"),TEXT("Capot"),TEXT("Vue haute")};
        return Noms[I&3];
    }
    inline const TCHAR* Jour(int32 I)
    {
        static constexpr const TCHAR* Noms[]={TEXT("Grand soleil"),TEXT("Fin de journée"),TEXT("Soir"),TEXT("Sol humide")};
        return Noms[I&3];
    }
}
