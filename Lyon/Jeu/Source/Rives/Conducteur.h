#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "Dynamique.h"
#include "Conducteur.generated.h"

namespace Lyon { class FMonde; struct FLot; struct FPaquet; }
class USceneCaptureComponent2D;
class USpotLightComponent;
class UMaterialInstanceDynamic;
class UStaticMeshComponent;
class UCameraComponent;
class UPaysageSonore;
UCLASS()
class AConducteur : public APawn
{
    GENERATED_BODY()
public:
    AConducteur();
    UPROPERTY() TObjectPtr<UCameraComponent> Camera;
    UPROPERTY() TObjectPtr<UPaysageSonore> Ambiance;
    FRotator RotationCaisse()const;
    void Monter(Lyon::FMonde& Ville);
    void Allumer(bool Nuit);
    void Refleter(double Dt,int32 Qualite,bool Actif,bool Force=false);
    void Actualiser(const Lyon::FConduite& S,double Hauteur,double Pente,double Devers,int32 Vue);
private:
    UPROPERTY() TObjectPtr<USceneComponent> Caisse;
    UPROPERTY() TArray<TObjectPtr<USpotLightComponent>> Phares;
    UPROPERTY() TArray<TObjectPtr<USceneCaptureComponent2D>> PrisesRetro;
    UPROPERTY() TArray<TObjectPtr<UMaterialInstanceDynamic>> ImagesRetro;
    UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Miroirs;
    bool ConstruireMiroirs(Lyon::FPaquet& P,const Lyon::FLot& L,USceneComponent* Parent);
    int32 DernierRetro=-1;
    double TempsRetro=0.;
    double Derniers[3]={-100.,-100.,-100.};
    bool DansChamp[3]={false,false,false};
    UPROPERTY() TMap<FString,TObjectPtr<USceneComponent>> Organes;
    FVector AxeDirection=FVector(.944,0,-.33);
    FVector AxeAiguille=FVector(.95,0,-.31225);
};
