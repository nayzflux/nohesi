#pragma once

#include "CoreMinimal.h"

class FStreetTraffic
{
public:
    void Build(UWorld* World);
    void Tick(float Dt, FVector PlayerPosition);

private:
    struct FCar
    {
        TWeakObjectPtr<AActor> Actor;
        int32 Route;
        int32 Point;
        double Distance;
        double Speed;
    };

    TArray<TArray<FVector>> Routes;
    TArray<FCar> Cars;
};
