#pragma once
#include "CoreMinimal.h"
#include "FichierRives.h"

namespace Lyon
{
    struct FFrappe
    {
        double Profondeur=0;
        FVector2D Normale=FVector2D::ZeroVector;
    };
    struct FAppui
    {
        bool Trouve=false;
        bool Route=false;
        double H=0;
        double Cout=1.e12;
        int32 Priorite=100;
    };
    struct FSol
    {
        enum class EType : uint8 { Inerte,Route,Bordure,Mur,Terrain };
        EType Type=EType::Inerte;
        struct FTriangle
        {
            FVector3f A,B,C;
            float Inv;
        };
        FBox B;
        int32 NX=0,NY=0;
        TArray<FTriangle> Faces;
        TArray<TArray<int32>> Grille;
        void Construire(const FLot& Lot,const FPaquet& P);
        void Altitude(double X,double Y,double Estimation,FAppui& Choix)const;
        void Paroi(FVector2D Centre,double Sol,double Rayon,FFrappe& Contact)const;
        static bool Necessaire(const FLot& L);
    private:
        static constexpr double Pas=5.;
        int32 Ix(double X)const {return FMath::Clamp(FMath::FloorToInt((X-B.Min.X)/Pas),0,NX-1);}
        int32 Iy(double Y)const {return FMath::Clamp(FMath::FloorToInt((Y-B.Min.Y)/Pas),0,NY-1);}
    };
}
