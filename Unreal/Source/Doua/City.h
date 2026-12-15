#pragma once

#include "CoreMinimal.h"
#include "Engine/EngineTypes.h"

class UWorld;

void LoadDistrict(AActor* Owner, const FString& Name, ECollisionChannel Channel, bool bEnvironment = true);

AActor* BuildCampus(UWorld* World);
