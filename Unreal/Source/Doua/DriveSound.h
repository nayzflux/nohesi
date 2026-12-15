#pragma once

#include "CoreMinimal.h"

class AActor;
class UAudioComponent;

class FDriveSound
{
public:
    void Build(AActor* Owner);
    void Tick(float SpeedMs, float Slip, float Rain, float Volume, bool Horn, float ImpactMs);

private:
    struct FLayer
    {
        UAudioComponent* Audio = nullptr;
        float Level = 0;

        void Init(AActor* Owner, const TCHAR* Name);
        void Mix(float Gain, float Pitch, float DeltaSeconds, float Response = 12);
        void Strike(float Gain, float Pitch);
        void Silence();
    };

    AActor* Car = nullptr;
    float LastSpeed = 0;
    float CollisionCooldown = 0;
    FLayer Wind;
    FLayer Road;
    FLayer Weather;
    FLayer Tires;
    FLayer Pads;
    FLayer Klaxon;
    FLayer Punch;
    FLayer Metal;
    FLayer Plate;
    FLayer Glass;
};
