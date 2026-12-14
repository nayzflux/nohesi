#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/HUD.h"
#include "GameFramework/Pawn.h"
#include "CarModel.h"
#include "Traffic.h"
#include "Drive.generated.h"

class UCameraComponent;
class UAudioComponent;

UCLASS()
class ADouaMode : public AGameModeBase
{
    GENERATED_BODY()

public:
    ADouaMode();
};

UCLASS()
class ADriveHUD : public AHUD
{
    GENERATED_BODY()

public:
    virtual void DrawHUD() override;
};

UCLASS()
class ASportsCar : public APawn
{
    GENERATED_BODY()

public:
    ASportsCar();
    virtual void BeginPlay() override;
    virtual void Tick(float DeltaSeconds) override;
    bool IsDrivePaused() const;
    float SpeedKmh() const;
    int32 CurrentGear() const;
    float EngineSpeed() const;

private:
    void ResetCar();
    void Simulate(float Dt, float Pedal, float Turn, bool Handbrake);
    void FollowGround(float Dt);
    void UpdateCamera(float Dt);
    void UpdateSound(float Throttle);
    void SmokeTest();

    UPROPERTY()
    TObjectPtr<UCameraComponent> Lens;

    UPROPERTY()
    TArray<TObjectPtr<UAudioComponent>> Samples;

    FCarModel Car;
    FStreetTraffic Traffic;
    float OrbitYaw = 0;
    bool Paused = false;
    bool Muted = false;
    float Speed = 0;
    float Acceleration = 0;
    float Steering = 0;
    float Spin = 0;
    float Rpm = 950;
    float ShiftTime = 0;
    int32 Gear = 1;
    int32 View = 0;
    float Push = 0;
    float Pace = 0;
    float YawRate = 0;
    float Sideslip = 0;
    bool Grounded = false;
    bool Testing = false;
    float PeakTestSpeed = 0;
    int32 TestFrame = 0;
};
