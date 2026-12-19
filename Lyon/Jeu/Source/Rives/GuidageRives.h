#pragma once
#include "CoreMinimal.h"

namespace Lyon
{
struct FGuidage
{
    struct FArc { int32 Debut,Nombre,Premier,Fin,Nom; };
    struct FLieu { FVector2D Position; FString Nom; };
    TArray<FArc> Arcs;
    TArray<FVector3f> Points;
    TArray<int32> Liens;
    TArray<double> Longueurs,Restant;
    TArray<FLieu> Communes;
    TArray<FVector> Trajet;
    int32 Rue=0,Index=0;
    double Distance=0,Prochain=0,CapArrivee=0;
    FString Erreur;
    bool Actif()const{return Trajet.Num()>=2;}
    void Effacer(){Trajet.Reset();Restant.Reset();Erreur.Reset();Rue=Index=0;Distance=0;}
    bool Charger();
    bool Calculer(FVector Depart,double Cap,FVector2D But);
    void Suivre(FVector Position,double Cap,double Heure);
    FString Mesure()const;
    FVector2D Centre={79.,-30.},Ancre={0.,0.},Origine={0.,0.};
    FBox2D Cadre=FBox2D(ForceInit);
    double Zoom=1,Pixels=1;
    bool Presse=false,Glisse=false;
    void Cadrer(FVector Position);
    FVector2D Monde(FVector2D Pixel)const{return Centre+(Pixel-Cadre.GetCenter())/Pixels;}
};
}
