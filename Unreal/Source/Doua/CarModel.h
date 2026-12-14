#pragma once

#include "CoreMinimal.h"

class AActor;
class USceneComponent;
class UProceduralMeshComponent;
class UMaterialInstanceDynamic;

// The pawn owns the components. Dimensions are in centimetres from the
// ground below the centre of the car, with the nose along positive X.
class FCarModel
{
public:
    void Build(AActor* Owner, USceneComponent* Parent);
    void Update(float SteeringRadians, float WheelRadians, bool Braking);
    void SetCockpit(bool bInside);

private:
    UProceduralMeshComponent* Wheels[4] = {};
    UProceduralMeshComponent* Windows = nullptr;
    UProceduralMeshComponent* SteeringWheel = nullptr;
    UMaterialInstanceDynamic* Tail = nullptr;
    bool bBrakeLights = false;
};
