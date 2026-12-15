#pragma once

#include "CoreMinimal.h"

class AHUD;
class ASportsCar;
class UPointLightComponent;
class UAudioComponent;

class FDrivePatrol
{
public:
    void Build(ASportsCar* Car);
    int32 Tick(float Dt, bool Enabled);
    void Draw(AHUD* Hud) const;
    void Reset();

    TArray<FVector> Cameras;

private:
    struct FSample
    {
        FVector Position;
        double Distance;
    };
    struct FUnit
    {
        TWeakObjectPtr<AActor> Actor;
        TWeakObjectPtr<UPointLightComponent> Beacon;
        double Distance = 0;
        double Speed = 0;
        bool CatchingUp = true;
    };

    ASportsCar* Player = nullptr;
    TWeakObjectPtr<UAudioComponent> Siren;
    TArray<FUnit> Cars;
    TArray<FSample> Trail;
    FVector Previous = FVector::ZeroVector;
    float ChaseTime = 0;
    float Held = 0;
    float Far = 0;
    float Calm = 0;
    float Notice = 0;
    float Flash = 0;
    int32 DesiredCars = 0;
    FString Message;

    void Dispatch();
    void ClearCars();
    FVector Sample(double Distance) const;
};

