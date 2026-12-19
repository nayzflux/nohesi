#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "PCGSettings.h"
#include "PrairiesRives.generated.h"

class AActor;
class UWorld;
class UPCGGraph;
class UStaticMesh;

namespace Lyon
{
    /** Le scheduler PCG suit les sources de génération, dont le joueur local. */
    AActor* InstallerPrairies(UWorld* Monde);
    void RetirerPrairies(AActor* Support);
}

/** Source PCG sans dépendance de collision ou de raycast sur les surfaces d'Unreal. */
UCLASS(BlueprintType, ClassGroup=(Procedural))
class URivesPrairiesSettings : public UPCGSettings
{
    GENERATED_BODY()
public:
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="Lyon")
    bool bArbustes=false;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="Lyon",meta=(ClampMin="0.0",ClampMax="1.0"))
    float Densite=1.f;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="Lyon")
    int32 Variante=69001;

#if WITH_EDITOR
    virtual FName GetDefaultNodeName() const override { return FName(TEXT("SemisRives")); }
    virtual FText GetDefaultNodeTitle() const override { return FText::FromString(TEXT("Lyon · semis sur sol mesuré")); }
    virtual EPCGSettingsType GetType() const override {return EPCGSettingsType::Spatial;}
#endif
protected:
    virtual TArray<FPCGPinProperties> InputPinProperties() const override;
    virtual TArray<FPCGPinProperties> OutputPinProperties() const override;
    virtual FPCGElementPtr CreateElement() const override;
};

UCLASS()
class URivesPrairiesLibrary : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    /** Appelé par le script Python de fabrication du graphe dans l'éditeur. */
    UFUNCTION(BlueprintCallable,Category="Lyon")
    static bool ConstruirePrairie(UPCGGraph* Graphe,const TArray<UStaticMesh*>& Modeles);
};