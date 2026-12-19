#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "FabriqueRives.generated.h"

UCLASS()
class RIVESATELIER_API UFabriqueRives : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    /** Construit les Static Meshes et types de végétation depuis un manifeste RIV2 reproductible. */
    UFUNCTION(BlueprintCallable,Category="Lyon|Atelier")
    static int32 ImporterGeometrie(const FString& Manifeste, int32 Debut, int32 Nombre, bool Remplacer);
};
