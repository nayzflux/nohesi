#pragma once
#include "CoreMinimal.h"
#include "FichierRives.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UObject/StrongObjectPtr.h"
class UStaticMeshComponent;
class AActor;
namespace Lyon
{
    class FPalette
    {
        TMap<FString,TStrongObjectPtr<UMaterialInstanceDynamic>> Permanents;
        TMap<FString,TWeakObjectPtr<UMaterialInstanceDynamic>> Atlas;
        struct FObjet { FString Chemin; FVector Origine; bool Nanite; };
        TMap<FString,FObjet> Bibliotheque;
        float Eau=0, Nuit=0;
        UMaterialInstanceDynamic* Creer(const FLot&, const FPaquet&);
    public:
        void LireCatalogue();
        int32 Natifs=0, Nanites=0;
        UMaterialInstanceDynamic* Surface(const FLot&,const FPaquet&);
        void Ambiance(float Humidite,float Obscurite);
        void Signal(float Temps,bool FeuxStop);
        UStaticMeshComponent* Installer(AActor* Owner,const FLot&,const FPaquet&,USceneComponent* Parent,
             bool Mobile=false,FVector Pivot=FVector::ZeroVector, const TArray<FTransform>* Instances=nullptr);
    };
}
