#include "DriveSound.h"

#include "Components/AudioComponent.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Sound/SoundWave.h"

void FDriveSound::FLayer::Init(AActor* Owner, const TCHAR* Name)
{
    const FString Path = FString::Printf(TEXT("/Game/DriveAudio/%s.%s"), Name, Name);
    auto* Sample = LoadObject<USoundWave>(nullptr, *Path);
    if (!Sample)
    {
        UE_LOG(LogTemp, Warning, TEXT("Missing driving sound %s"), *Path);
        return;
    }

    // Registered components belong to the pawn and stop when it is destroyed.
    Audio = NewObject<UAudioComponent>(Owner);
    Audio->SetupAttachment(Owner->GetRootComponent());
    Audio->bAutoActivate = false;
    Audio->bAutoDestroy = false;
    Audio->bAllowSpatialization = false;
    Audio->SetSound(Sample);
    Audio->RegisterComponent();
}

void FDriveSound::FLayer::Mix(float Gain, float Pitch, float DeltaSeconds, float Response)
{
    if (!Audio)
    {
        return;
    }

    Level = FMath::Lerp(Level, Gain, 1.f - FMath::Exp(-Response * DeltaSeconds));
    if (Level < 0.001f)
    {
        Silence();
        return;
    }
    Audio->SetPitchMultiplier(Pitch);
    Audio->SetVolumeMultiplier(Level);
    if (!Audio->IsPlaying())
    {
        Audio->Play();
    }
}

void FDriveSound::FLayer::Strike(float Gain, float Pitch)
{
    if (Audio)
    {
        Audio->SetPitchMultiplier(Pitch);
        Audio->SetVolumeMultiplier(Gain);
        Audio->Play();
    }
}

void FDriveSound::FLayer::Silence()
{
    Level = 0;
    if (Audio && Audio->IsPlaying())
    {
        Audio->Stop();
    }
}

void FDriveSound::Build(AActor* Owner)
{
    Car = Owner;
    Wind.Init(Owner, TEXT("Wind"));
    Road.Init(Owner, TEXT("Road"));
    Weather.Init(Owner, TEXT("Rain"));
    Tires.Init(Owner, TEXT("Slip"));
    Pads.Init(Owner, TEXT("Pads"));
    Klaxon.Init(Owner, TEXT("Horn"));
    Punch.Init(Owner, TEXT("impactPunch"));
    Metal.Init(Owner, TEXT("impactMetal"));
    Plate.Init(Owner, TEXT("impactPlate"));
    Glass.Init(Owner, TEXT("impactGlass"));
}

void FDriveSound::Tick(float SpeedMs, float Slip, float Rain, float Volume, bool Horn, float ImpactMs)
{
    if (!Car)
    {
        return;
    }

    const float Dt = FMath::Max(Car->GetWorld()->GetDeltaSeconds(), 0.001f);
    const float Speed = FMath::Abs(SpeedMs);
    const float Deceleration = (LastSpeed - Speed) / Dt;
    LastSpeed = Speed;
    CollisionCooldown = FMath::Max(0.f, CollisionCooldown - Dt);

    if (Volume <= 0)
    {
        for (FLayer* Layer : {&Wind, &Road, &Weather, &Tires, &Pads, &Klaxon, &Punch, &Metal, &Plate, &Glass})
        {
            Layer->Silence();
        }
        return;
    }

    const float Pace = FMath::Min(Speed / 78.f, 1.f);
    const float Rolling = FMath::Sqrt(Pace);
    const float Moving = FMath::SmoothStep(0.5f, 4.f, Speed);
    const float Wet = FMath::Clamp(Rain, 0.f, 1.f);
    const float Scrub = FMath::Clamp(Slip, 0.f, 1.f) * Moving;

    Wind.Mix(Volume * 0.30f * Pace * Pace, 0.72f + 0.62f * Pace, Dt);
    Road.Mix(Volume * 0.19f * Rolling, 0.68f + 0.84f * Pace, Dt);
    Weather.Mix(Volume * Wet * (0.13f + 0.20f * Rolling), 1.06f - Pace * 0.25f, Dt);
    Tires.Mix(Volume * Scrub * 0.37f, 0.87f + 0.22f * Scrub + 0.15f * Pace, Dt, 24);
    Klaxon.Mix(Horn ? Volume * 0.48f : 0.f, 1.f, Dt, 65);

    // Infer braking from sustained deceleration, ignoring hits and teleports.
    const bool bBraking = ImpactMs <= 0 && CollisionCooldown == 0 && Deceleration < 22.f;
    const float Brake = bBraking ? FMath::SmoothStep(2.5f, 10.f, Deceleration) : 0.f;
    Pads.Mix(Volume * 0.16f * Moving * Brake, 0.91f + 0.43f * Pace, Dt);

    if (ImpactMs > 0.15f && CollisionCooldown == 0)
    {
        CollisionCooldown = 0.09f;
        const float Force = FMath::Min(ImpactMs / 8.f, 1.f);
        Punch.Strike(Volume * Force * 0.78f, 0.79f);
        Plate.Strike(Volume * FMath::Sqrt(Force) * 0.58f, 0.94f - Force * 0.34f);
        if (Force > 0.45f)
        {
            Glass.Strike(Volume * Force * 0.42f, 0.93f);
            Metal.Strike(Volume * Force * 0.38f, 0.55f);
        }
    }
}
