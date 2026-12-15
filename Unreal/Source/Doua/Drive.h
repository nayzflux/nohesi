#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/HUD.h"
#include "GameFramework/Pawn.h"
#include "CarModel.h"
#include "Traffic.h"
#include "DriveRoom.h"
#include "DriveSound.h"
#include "DriveUI.h"
#include "NavigationDrive.h"
#include "DriveMirror.h"
#include "DrivePatrol.h"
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
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void Tick(float DeltaSeconds) override;
    bool IsDrivePaused() const;
    float SpeedKmh() const;
    int32 CurrentGear() const;
    float EngineSpeed() const;

    void ResetCar();
    void StartRace(int32 Index);
    void Teleport(FVector Position);
    bool Relocate(FTransform Transform);
    bool IsRewinding() const;
    float SteeringRadians() const;
    bool BrakeLights() const;

    FDriveNavigation Navigation;
    FDriveMirror Mirror;
    FDrivePatrol Patrol;
    bool PoliceEnabled = true;
    bool DayCycle = false;
    bool ABS = true;
    bool TractionControl = true;
    bool Countersteer = true;
    float TrafficDensity = 1;
    FDriveRoom Room;
    FDriveUI UI;
    float TimeOfDay = 16;
    float Rain = 0;
    float Volume = 1;
    float Damage = 0;
    bool Effects = true;
    bool TrafficEnabled = true;
    bool ShowTelemetry = false;
    bool FreeCamera = false;
    bool Aerial = false;

private:
    friend class FDriveUI;
    struct FFrame
    {
        FTransform Pose;
        float Speed;
        float Steering;
        float Spin;
        float Rpm;
        float Damage;
        int32 Gear;
    };

    TArray<FFrame> History;
    float HistoryTime = 0;
    bool Rewinding = false;
    bool Braking = false;
    float Impact = 0;
    float FlySpeed = 1400;
    float Altitude = 6200;
    float PreviousHour = -1;
    float PreviousRain = -1;
    FDriveSound Sound;
    TWeakObjectPtr<AActor> Campus;
    void UpdateWeather();
    void LookAround(APlayerController* PC, float Dt);
    void Record(float Dt);
    void Rewind(float Dt);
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
