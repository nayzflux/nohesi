#pragma once

#include "CoreMinimal.h"
#include "Materials/MaterialInstanceDynamic.h"

UMaterialInstanceDynamic* DouaSurface(UObject* Outer, FLinearColor Color,
    float Roughness, float Metallic, const TCHAR* Finish = TEXT("Paint"));
