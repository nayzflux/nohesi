#pragma once

#include "CoreMinimal.h"

class FStreetTraffic
{
public:
    friend class FDriveUI;
    void Build(UWorld* World);
    void SetDensity(float Density);
    void Tick(float Dt, FVector PlayerPosition);

private:
    struct FCar
    {
        TWeakObjectPtr<AActor> Actor;
        int32 Route;
        int32 Point;
        double Distance;
        double Speed;
        float Threshold;
    };

    TArray<TArray<FVector>> Routes;
    TArray<FCar> Cars;
    float CurrentDensity = -1;
};
