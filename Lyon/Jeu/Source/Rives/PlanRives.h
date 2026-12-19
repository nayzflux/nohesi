#pragma once
#include "CoreMinimal.h"

namespace Lyon
{
    /** Plan de repérage vectoriel, indépendant du maillage affiché en 3D. */
    class FPlan
    {
        struct FCellule { TArray<int32> Rues,Fleuves; };
        TMap<FIntPoint,FCellule> Grille;
        static constexpr double Pas=256.;
        static FIntPoint Cellule(FVector2D P){return {FMath::FloorToInt32(P.X/Pas),FMath::FloorToInt32(P.Y/Pas)};}
    public:
        struct FSegment
        {
            FVector3f A,B;
            uint32 Nom;
            uint8 Style,Vitesse;
            uint16 Pont;
        };
        struct FEau { FVector2f A,B,C; };
        TArray<FSegment> Rues;
        TArray<FEau> Fleuves;
        int32 NombreEau=0;
        TArray<FString> Noms;
        struct FZone
        {
            FIntPoint Min=FIntPoint(MAX_int32,MAX_int32),Max=Min;
            TArray<int32> Lignes,Eau;
            void Vider(){Lignes.Reset();Eau.Reset();}
        };
        bool Charger();
        void Chercher(FVector2D P,double Rayon,FZone& Zone)const;
        FString Identifier(FVector P,double Cap,const FZone& Zone)const;
    };
}
