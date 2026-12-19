#pragma once
#include "CoreMinimal.h"
#include "UObject/StrongObjectPtr.h"
#include "Engine/StaticMesh.h"
class UFoliageInstancedStaticMeshComponent;
namespace Lyon
{
    /** Instances groupées par maille et espèce. Les LOD sont définis sur les StaticMesh. */
    class FForets
    {
        struct FMaille
        {
            FBox Box;
            FString Fichier;
            int32 Nombre=0;
            TArray<TWeakObjectPtr<UFoliageInstancedStaticMeshComponent>> Composants;
        };
        TArray<FMaille> Mailles;
        TArray<TStrongObjectPtr<UStaticMesh>> Modeles;
        TArray<int32> File;
        AActor* Support=nullptr;
        int32 Debut=0;
        double Distance=930;
        bool Ajouter(FMaille& M);
    public:
        int32 Nombre=0;
        int32 Erreurs=0;
        bool Ouvrir(AActor* Owner,double Rayon);
        void Selection(FVector Position,bool Visible);
        void Avancer();
        int32 Restant()const{return File.Num()-Debut;}
    };
}
