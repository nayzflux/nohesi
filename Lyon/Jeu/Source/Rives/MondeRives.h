#pragma once
#include "CoreMinimal.h"
#include "Async/Future.h"
#include "PaletteRives.h"
#include "SolRives.h"
#include "ForetsRives.h"

class USpotLightComponent;
class UDirectionalLightComponent;
class USkyLightComponent;
class UExponentialHeightFogComponent;
class UCameraComponent;
namespace Lyon
{
    struct FLivraison
    {
        FPaquet Mesh;
        TArray<FPaquet> Sections;
        TUniquePtr<FSol> Collision;
        bool OK=false;
    };
    struct FQuartierLOD
    {
        FBox Emprise=FBox(ForceInit);
        TArray<int32> Lots[3];
        int32 Affiche=-1, Voulu=-1;
        bool Terrain=false;
    };
    struct FCase
    {
        FLot Info;
        double Distance=1.e10;
        bool Echec=false;
        bool Actif=false;
        int32 Quartier=-1,Niveau=0;
        TArray<TWeakObjectPtr<UStaticMeshComponent>> Composants;
        TUniquePtr<FSol> Sol;
        TFuture<TSharedPtr<FLivraison>> Chargement;
    };
    class FMonde
    {
        AActor* Monde=nullptr;
        USceneComponent* Repere=nullptr;
        UDirectionalLightComponent* Soleil=nullptr;
        USkyLightComponent* Lumiere=nullptr;
        TArray<USpotLightComponent*> Lanternes;
        UExponentialHeightFogComponent* Brume=nullptr;
        IImageWrapperModule* Images=nullptr;
        TMap<FString,TArray<FTransform>> Plantation;
        TArray<FCase> Cases;
        TArray<FQuartierLOD> Quartiers;
        void Basculer(FQuartierLOD& Q);
        TArray<int32> File;
        TMap<int32,TArray<int32>> Descendance;
        TArray<int32> Racines;
        TSet<int32> VuesPhotos;
        void Descendre(int32 I);
        TArray<int32> EnCours;
        TSet<int32> Active;
        TSet<int32> Sols;
        FVector Centre=FVector(1.e7);
        int32 Curseur=0;
        bool Revoir=true;
        bool Temoins=false;
        bool SansImage=false;
        double Rayon=1,PasSections=118.;
        double Horloge=0;
        void Selection(FVector Position);
        void Reception(int32 I,TSharedPtr<FLivraison> Lot);
        void Demander(int32 I);
        void Retirer(int32 I);
    public:
        FPalette Palette;
        FForets Forets;
        int32 Erreurs=0;
        int64 Triangles=0;
        float Eau=0;
        float Nuit=0;
        int32 Jour=0;
        void Ouvrir(UWorld* World);
        void Fermer();
        void Eclairer(int32 Option);
        void ReglerCamera(UCameraComponent* Camera) const;
        void Photo();
        bool EstPhoto()const{return Temoins;}
        void Charger(FVector P,double Secondes);
        bool Pret()const{return !Revoir && !Forets.Restant() && Curseur>=File.Num() && EnCours.IsEmpty();}
        int32 EnAttente()const{return File.Num()-Curseur+EnCours.Num()+Forets.Restant();}
        int32 Nombre()const{return Active.Num();}
        FAppui Sol(double X,double Y,double Estimation)const;
        FFrappe Contact(FVector2D Centre,double Sol,double RayonAuto)const;
    };
}
