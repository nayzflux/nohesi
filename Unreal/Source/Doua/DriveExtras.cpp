#include "Drive.h"
#include "Camera/CameraComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/SpotLightComponent.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ProceduralMeshComponent.h"

void ASportsCar::StartRace(int32 Index)
{
    if (!Navigation.RaceNames.IsValidIndex(Index))
    {
        return;
    }
    Navigation.StartRace(Index);
    ResetCar();
}

void ASportsCar::Teleport(FVector Position)
{
    if (Navigation.RaceIndex == INDEX_NONE)
    {
        Navigation.Stop();
        Relocate(Navigation.NearestRoad(Position));
    }
}

float ASportsCar::SteeringRadians() const
{
    return Steering;
}

bool ASportsCar::BrakeLights() const
{
    return Braking;
}

bool ASportsCar::IsRewinding() const
{
    return Rewinding;
}

// Ten seconds sampled at 30 Hz, independent of the renderer's frame rate.
void ASportsCar::Record(float Dt)
{
    HistoryTime += Dt;
    if (HistoryTime < 1.f / 30)
    {
        return;
    }
    HistoryTime = FMath::Fmod(HistoryTime, 1.f / 30);
    if (History.Num() == 300)
    {
        History.RemoveAt(0, 1, EAllowShrinking::No);
    }
    History.Add(FFrame{GetActorTransform(), Speed, Steering, Spin, Rpm, Damage, Gear});
}

void ASportsCar::Rewind(float Dt)
{
    HistoryTime += Dt;
    while (HistoryTime >= 1.f / 60 && !History.IsEmpty())
    {
        const FFrame Frame = History.Pop(EAllowShrinking::No);
        SetActorTransform(Frame.Pose);
        Speed = Frame.Speed;
        Steering = Frame.Steering;
        Spin = Frame.Spin;
        Rpm = Frame.Rpm;
        Gear = Frame.Gear;
        Damage = Frame.Damage;
        HistoryTime -= 1.f / 60;
    }
    if (History.IsEmpty())
    {
        HistoryTime = 0;
    }
    YawRate = 0;
    Sideslip = 0;
    Braking = false;
    Acceleration = 0;
    Car.Update(Steering, Spin, false);
    UpdateCamera(Dt);
}

void ASportsCar::LookAround(APlayerController* PC, float Dt)
{
    if (PC->WasInputKeyJustPressed(EKeys::G))
    {
        const FVector Point = Lens->GetComponentLocation();
        const FRotator Rotation = Lens->GetComponentRotation();
        const double Lat = 45.7578 - (Point.Y / 100 - 2700) / 111140;
        const double Lon = 4.83365 + (Point.X / 100 + 3000) / 77800;
        const FString Url = FString::Printf(
            TEXT("https://www.google.com/maps/@%.6f,%.6f,3a,80y,%.1fh,%.1ft/data=!3m1!1e1"),
            Lat, Lon, FRotator::ClampAxis(Rotation.Yaw + 90), 90 + Rotation.Pitch);
        FPlatformProcess::LaunchURL(*Url, nullptr, nullptr);
    }
    if (PC->WasInputKeyJustPressed(EKeys::L))
    {
        FreeCamera = !FreeCamera;
        Aerial = false;
    }
    if (!FreeCamera && !Aerial)
    {
        return;
    }
    Car.SetCockpit(false);
    float Dx = 0;
    float Dy = 0;
    PC->GetInputMouseDelta(Dx, Dy);
    const float Wheel = PC->GetInputAnalogKeyState(EKeys::MouseWheelAxis);
    Lens->SetFieldOfView(75);
    if (Aerial)
    {
        Altitude = FMath::Clamp(Altitude * FMath::Pow(.8f, Wheel), 1200.f, 85000.f);
        if (PC->IsInputKeyDown(EKeys::LeftMouseButton))
        {
            OrbitYaw += Dx * .4f;
        }
        const FRotator Angle(-65, OrbitYaw, 0);
        Lens->SetWorldLocationAndRotation(GetActorLocation() - Angle.Vector() * Altitude, Angle);
        return;
    }
    auto Key = [PC](FKey Button) { return PC->IsInputKeyDown(Button) ? 1.f : 0.f; };
    FlySpeed = FMath::Clamp(FlySpeed * FMath::Pow(1.3f, Wheel), 100.f, 15000.f);
    FRotator Aim = Lens->GetComponentRotation();
    Aim.Yaw += Dx * .17;
    Aim.Pitch = FMath::Clamp(Aim.Pitch + Dy * .17, -88., 88.);
    const float Forward = FMath::Max(Key(EKeys::W), Key(EKeys::Z)) - Key(EKeys::S);
    const float Side = Key(EKeys::D) - FMath::Max(Key(EKeys::Q), Key(EKeys::A));
    FVector Direction = Aim.RotateVector(FVector(Forward, Side, 0));
    Direction.Z += Key(EKeys::E) - Key(EKeys::X);
    const float Distance = FlySpeed * Dt * (Key(EKeys::LeftShift) ? 4 : 1);
    FVector Next = Lens->GetComponentLocation() + Direction.GetClampedToMaxSize(1) * Distance;
    Next.X = FMath::Clamp(Next.X, -94700., 94700.);
    Next.Y = FMath::Clamp(Next.Y, -49700., 49700.);
    Next.Z = FMath::Clamp(Next.Z, -600., 80000.);
    Lens->SetWorldLocationAndRotation(Next, Aim);
}

void ASportsCar::UpdateWeather()
{
    auto* PC = Cast<APlayerController>(GetController());
    const bool Flash = PC && !Paused && !FreeCamera &&
        (PC->IsInputKeyDown(EKeys::E) || PC->IsInputKeyDown(EKeys::Gamepad_RightShoulder));
    const float Elevation = 49 * FMath::Sin((TimeOfDay - 6) * PI / 12);
    TInlineComponentArray<USpotLightComponent*> Lights(this);
    for (auto* Light : Lights)
    {
        Light->SetVisibility(Flash || Elevation < 10 || Rain > .4f);
        Light->SetIntensity(Flash ? 250000.f : 62000.f);
    }
    if (!Campus.IsValid() || (PreviousRain == Rain && FMath::Abs(PreviousHour - TimeOfDay) < .02f))
    {
        return;
    }
    const bool SurfaceChanged = PreviousRain != Rain;
    PreviousRain = Rain;
    PreviousHour = TimeOfDay;
    if (auto* Sun = Campus->FindComponentByClass<UDirectionalLightComponent>())
    {
        const double Pitch = -FMath::Max(7.f, FMath::Abs(Elevation));
        Sun->SetWorldRotation(FRotator(Pitch, 140 + (TimeOfDay - 16) * 13, 0));
        const float Sunlight = FMath::Clamp(Elevation / 20, 0.f, 1.f);
        Sun->SetLightColor(FMath::Lerp(FLinearColor(.32f,.48f,1), FLinearColor(1,.86f,.69f), Sunlight));
        Sun->SetIntensity(2.f + 46000 * Sunlight * (1 - Rain * .8f));
    }
    if (auto* Fog = Campus->FindComponentByClass<UExponentialHeightFogComponent>())
    {
        Fog->SetFogDensity(.006f + Rain * .055f);
    }
    if (!SurfaceChanged)
    {
        return;
    }
    TInlineComponentArray<UProceduralMeshComponent*> Meshes(Campus.Get());
    for (auto* Mesh : Meshes)
    {
        if (auto* Material = Cast<UMaterialInstanceDynamic>(Mesh->GetMaterial(0)))
        {
            Material->SetScalarParameterValue(TEXT("Wetness"), Rain);
        }
    }
}
