#include "Drive.h"
#include "City.h"
#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundWave.h"
#include "UnrealClient.h"

namespace
{
constexpr float GearLimits[] = {75, 120, 166, 207, 246, 282, 300};
constexpr float EngineForce[] = {15100, 12600, 8450, 6760, 5840, 5280, 4720};

float Smooth(float Value, float Target, float Rate, float Dt)
{
    return FMath::Lerp(Target, Value, FMath::Exp(-Rate * Dt));
}
}

ADouaMode::ADouaMode()
{
    DefaultPawnClass = ASportsCar::StaticClass();
    HUDClass = ADriveHUD::StaticClass();
}

ASportsCar::ASportsCar()
{
    PrimaryActorTick.bCanEverTick = true;
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Chassis")));
    Lens = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
    Lens->SetupAttachment(GetRootComponent());
    Lens->PostProcessSettings.bOverride_MotionBlurAmount = true;
    Lens->PostProcessSettings.MotionBlurAmount = .15f;
    Lens->PostProcessSettings.bOverride_AutoExposureBias = true;
    Lens->PostProcessSettings.AutoExposureBias = -.35f;
    Lens->PostProcessSettings.bOverride_BloomIntensity = true;
    Lens->PostProcessSettings.BloomIntensity = .35f;
}

void ASportsCar::BeginPlay()
{
    Super::BeginPlay();
    BuildCampus(GetWorld());
    Car.Build(this, GetRootComponent());
    Traffic.Build(GetWorld());
    Testing = FParse::Param(FCommandLine::Get(), TEXT("DouaTest"));
    for (const FString Name : {TEXT("idle"), TEXT("load"), TEXT("redline")})
    {
        const FString Path = FString::Printf(TEXT("/Game/Drive/%s.%s"), *Name, *Name);
        auto* Sample = LoadObject<USoundWave>(nullptr, *Path);
        auto* Audio = UGameplayStatics::SpawnSound2D(this, Sample, .001f);
        Samples.Add(Audio);
    }
    ResetCar();
    UE_LOG(LogTemp, Display, TEXT("La Doua ready. Ground=%d Z=%.2f"), Grounded, GetActorLocation().Z);
}

void ASportsCar::ResetCar()
{
    OrbitYaw = 0;
    Speed = 0;
    YawRate = 0;
    Steering = 0;
    Sideslip = 0;
    Push = 0;
    Pace = 0;
    Acceleration = 0;
    Gear = 1;
    ShiftTime = 0;
    Rpm = 950;
    SetActorLocationAndRotation(FVector(-6880, -2140, -48), FRotator(0, 72.55, 0));
    FollowGround(1);
    UpdateCamera(1);
}

bool ASportsCar::IsDrivePaused() const
{
    return Paused;
}

float ASportsCar::SpeedKmh() const
{
    return FMath::Abs(Speed) * 3.6f;
}

int32 ASportsCar::CurrentGear() const
{
    return Speed < -.1f ? -1 : Gear;
}

float ASportsCar::EngineSpeed() const
{
    return Rpm;
}

void ASportsCar::Simulate(float Dt, float Pedal, float Turn, bool Handbrake)
{
    // Same 7-speed ratios, torque curve, shift cut and mass as src/physics.js.
    const float Kmh = SpeedKmh();
    const int32 Previous = Gear;
    if (Gear < 7 && Kmh > GearLimits[Gear - 1] * .98f)
    {
        ++Gear;
    }
    if (Gear > 1 && Kmh < GearLimits[Gear - 2] * .84f)
    {
        --Gear;
    }
    ShiftTime = Previous == Gear ? FMath::Max(0.f, ShiftTime - Dt) : .085f;
    const float Fraction = Kmh / GearLimits[Gear - 1];
    const bool Braking = Speed * Pedal < 0 || Handbrake;
    const float Throttle = Braking ? 0.f : FMath::Abs(Pedal);
    const float Target = FMath::Max(950 + Throttle * 2650, Fraction * 9000);
    Rpm = Smooth(Rpm, FMath::Min(9050.f, Target), 22, Dt);

    const float OldSpeed = Speed;
    if (Braking)
    {
        Speed = FMath::FInterpConstantTo(Speed, 0, Dt, Handbrake ? 8.f : 12.5f);
    }
    else
    {
        const float Torque = .9f + .1f * FMath::Sin(Fraction * PI);
        if (ShiftTime <= 0 && Fraction < 1.01f)
        {
            Speed += Pedal * EngineForce[Gear - 1] * Torque / 1450 * Dt;
        }
        const float Drag = .18f + .00045f * Speed * Speed;
        Speed = FMath::FInterpConstantTo(Speed, 0, Dt, Drag);
        Speed = FMath::Clamp(Speed, -12.f, 83.3f);
    }
    Acceleration = (Speed - OldSpeed) / Dt;

    const float City = 1 - FMath::SmoothStep(4.f, 16.5f, FMath::Abs(Speed));
    const float Lock = .52f / (1 + Speed * Speed * .014f) + .006f + .175f * City;
    Steering = Smooth(Steering, Turn * Lock, 9, Dt);
    const float Desired = Speed * FMath::Tan(Steering) / 2.46f;
    const float Grip = 12.f / FMath::Max(5.f, FMath::Abs(Speed));
    const float Rate = FMath::Clamp(Desired, -Grip, Grip);
    YawRate = Smooth(YawRate, Handbrake ? Rate * 1.7f : Rate, 11, Dt);
    Sideslip = Smooth(Sideslip, Handbrake ? -.42f * Turn : 0.f, Handbrake ? 4 : 7, Dt);

    FRotator Rotation = GetActorRotation();
    Rotation.Yaw += FMath::RadiansToDegrees(YawRate * Dt);
    const FRotator Travel(0, Rotation.Yaw + FMath::RadiansToDegrees(Sideslip), 0);
    const FVector Position = GetActorLocation();
    const FVector Next = Position + Travel.Vector() * Speed * Dt * 100;
    const FVector Lift(0, 0, 71);
    FHitResult Hit;
    const bool Wall = GetWorld()->SweepSingleByObjectType(Hit, Position + Lift, Next + Lift,
        Rotation.Quaternion(), FCollisionObjectQueryParams(ECC_WorldDynamic),
        FCollisionShape::MakeBox(FVector(222, 97, 49)), FCollisionQueryParams(NAME_None, true, this));
    if (Wall || FMath::Abs(Next.X) > 94300 || FMath::Abs(Next.Y) > 49300)
    {
        Speed *= -.18f;
        YawRate = 0;
        Sideslip = 0;
        return;
    }
    SetActorLocationAndRotation(Next, Rotation);
    Spin = FMath::Fmod(Spin + Speed * Dt / .35f, 2 * PI);
}

void ASportsCar::FollowGround(float Dt)
{
    const FVector Center = GetActorLocation();
    const FRotator Heading(0, GetActorRotation().Yaw, 0);
    const FVector Front = Heading.Vector() * 123;
    const FVector Right = Heading.RotateVector(FVector(0, 82, 0));
    auto Height = [&](FVector Offset, double& Value)
    {
        FHitResult Hit;
        const FVector Point = Center + Offset;
        const FVector Vertical(0, 0, 2000);
        const bool Found = GetWorld()->LineTraceSingleByObjectType(Hit, Point + Vertical,
            Point - Vertical, FCollisionObjectQueryParams(ECC_WorldStatic),
            FCollisionQueryParams(NAME_None, true, this));
        Value = Hit.Location.Z;
        return Found;
    };

    double FL = 0;
    double FR = 0;
    double RL = 0;
    double RR = 0;
    Grounded = Height(Front - Right, FL) && Height(Front + Right, FR)
        && Height(-Front - Right, RL) && Height(-Front + Right, RR);
    if (!Grounded)
    {
        return;
    }
    const double Z = (FL + FR + RL + RR) * .25 + 1.5;
    const double Pitch = FMath::RadiansToDegrees(FMath::Atan2(FL + FR - RL - RR, 492.));
    const double Roll = FMath::RadiansToDegrees(FMath::Atan2(FL + RL - FR - RR, 328.));
    const FRotator Target(Pitch + .09 * Acceleration, Heading.Yaw, Roll - .17 * YawRate * Speed);
    const FRotator Rotation = FMath::RInterpTo(GetActorRotation(), Target, Dt, 12);
    SetActorLocationAndRotation(FVector(Center.X, Center.Y, Z), Rotation);
}

void ASportsCar::UpdateCamera(float Dt)
{
    const float X = FMath::Abs(Speed) / 85;
    Pace = Smooth(Pace, X * (1.15f + .7f * X - .85f * X * X), 10, Dt);
    const float Load = FMath::Clamp(Acceleration / (Acceleration > 0 ? 8 : 12), -1.f, 1.f);
    Push = Smooth(Push, Load * FMath::Min(1.f, FMath::Abs(Speed) / 8), 7, Dt);
    const bool Inside = View == 3;
    Car.SetCockpit(Inside);
    float VerticalFov = 51 + 32 * Pace + 6 * Push;
    if (Inside)
    {
        Lens->SetRelativeLocationAndRotation(FVector(-8 - 6 * Push, -37, 110 - 2 * Push),
            FRotator(-5 + 2 * Push, 0, 0));
        VerticalFov = 60 + 17 * Pace + 4 * Push;
    }
    else if (View == 2)
    {
        Lens->SetRelativeLocationAndRotation(FVector(105, 0, 117), FRotator(-4, 0, 0));
    }
    else
    {
        const bool Far = View == 1;
        const float Back = (Far ? 930 : 650) - 115 * Pace + 81 * Push + 13.5f * Push * Push;
        const float Height = (Far ? 370 : 225) - 14 * Push;
        const float Pitch = (Far ? -12.2f : -8.f) + 2.46f * Pace + 3 * Push;
        const FVector Start = GetActorLocation() + FVector(0, 0, 110);
        const FRotator Heading(0, GetActorRotation().Yaw - 5 * YawRate + OrbitYaw, 0);
        FVector End = GetActorLocation() + Heading.RotateVector(FVector(-Back, 0, Height));
        FHitResult Hit;
        if (GetWorld()->LineTraceSingleByObjectType(Hit, Start, End,
            FCollisionObjectQueryParams(ECC_WorldDynamic), FCollisionQueryParams(NAME_None, true, this)))
        {
            End = Hit.Location + (Start - End).GetSafeNormal() * 30;
        }
        Lens->SetWorldLocationAndRotation(End, FRotator(Pitch, Heading.Yaw, 0));
    }
    const float HalfAngle = FMath::DegreesToRadians(VerticalFov * .5f);
    Lens->SetFieldOfView(2 * FMath::RadiansToDegrees(FMath::Atan(FMath::Tan(HalfAngle) * 16 / 9)));
    Lens->PostProcessSettings.bOverride_VignetteIntensity = true;
    Lens->PostProcessSettings.VignetteIntensity = .22f + .4f * Pace;
}

void ASportsCar::UpdateSound(float Throttle)
{
    if (!IsValid(Samples[0]) || !IsValid(Samples[1]) || !IsValid(Samples[2]))
    {
        return;
    }
    const float Low = 1 - FMath::SmoothStep(1200.f, 3400.f, Rpm);
    const float High = FMath::SmoothStep(6400.f, 8200.f, Rpm);
    const float Gain = (.32f + .48f * Throttle) * (ShiftTime > 0 ? .42f : 1.f);
    Samples[0]->SetPitchMultiplier(FMath::Clamp(Rpm / 1100, .82f, 2.8f));
    Samples[0]->SetVolumeMultiplier(Low * (.42f + .3f * Throttle) + .001f);
    Samples[1]->SetPitchMultiplier(FMath::Max(.26f, Rpm / 6240));
    Samples[1]->SetVolumeMultiplier(Gain * FMath::Sqrt((1 - Low) * (1 - High)) + .001f);
    Samples[2]->SetPitchMultiplier(FMath::Max(.5f, Rpm / 8200));
    Samples[2]->SetVolumeMultiplier(Gain * FMath::Sqrt(High) + .001f);
}

void ASportsCar::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    auto* PC = Cast<APlayerController>(GetController());
    if (!PC || DeltaSeconds <= 0)
    {
        return;
    }
    if (PC->WasInputKeyJustPressed(EKeys::P) || PC->WasInputKeyJustPressed(EKeys::Gamepad_Special_Right))
    {
        Paused = !Paused;
    }
    if (PC->WasInputKeyJustPressed(EKeys::M))
    {
        Muted = !Muted;
    }
    if (PC->WasInputKeyJustPressed(EKeys::R) || PC->WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Left))
    {
        ResetCar();
    }
    if (PC->WasInputKeyJustPressed(EKeys::V))
    {
        View = View == 3 ? 0 : 3;
    }
    if (PC->WasInputKeyJustPressed(EKeys::C) || PC->WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Top))
    {
        View = (View + 1) % 4;
    }
    auto Down = [PC](FKey Key) { return PC->IsInputKeyDown(Key); };
    if (!Testing)
    {
        if (Down(EKeys::X))
        {
            OrbitYaw = 180;
        }
        else if (Down(EKeys::LeftMouseButton))
        {
            float Dx = 0;
            float Dy = 0;
            PC->GetInputMouseDelta(Dx, Dy);
            OrbitYaw = FRotator::NormalizeAxis(OrbitYaw + Dx * .35f);
        }
        else
        {
            OrbitYaw = Smooth(OrbitYaw, PC->GetInputAnalogKeyState(EKeys::Gamepad_RightX) * 145, 8, DeltaSeconds);
        }
    }
    if (Paused || Muted)
    {
        for (const auto& Sample : Samples)
        {
            if (IsValid(Sample))
            {
                Sample->SetVolumeMultiplier(.001f);
            }
        }
    }
    if (Paused)
    {
        UpdateCamera(DeltaSeconds);
        return;
    }
    const bool Gas = Down(EKeys::Z) || Down(EKeys::W) || Down(EKeys::Up);
    const bool Brake = Down(EKeys::S) || Down(EKeys::Down);
    const bool Left = Down(EKeys::Q) || Down(EKeys::A) || Down(EKeys::Left);
    const bool Right = Down(EKeys::D) || Down(EKeys::Right);
    const bool Slide = Down(EKeys::SpaceBar);
    float Pedal = float(Gas) - float(Brake);
    float Turn = float(Right) - float(Left);
    Pedal += PC->GetInputAnalogKeyState(EKeys::Gamepad_RightTriggerAxis);
    Pedal -= PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftTriggerAxis);
    Turn += PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftX);
    const float Dt = Testing ? 1.f / 60 : FMath::Min(DeltaSeconds, .1f);
    if (Testing)
    {
        Pedal = TestFrame >= 120 ? 1.f : 0.f;
        if (TestFrame >= 240)
        {
            Pedal = -1;
        }
    }
    Traffic.Tick(Dt, GetActorLocation());
    const int32 Steps = FMath::CeilToInt(Dt * 120);
    for (int32 I = 0; I < Steps; ++I)
    {
        Simulate(Dt / Steps, FMath::Clamp(Pedal, -1.f, 1.f), FMath::Clamp(Turn, -1.f, 1.f), Slide);
    }
    FollowGround(Dt);
    Car.Update(Steering, Spin, Slide || Speed * Pedal < 0);
    UpdateCamera(Dt);
    if (!Muted)
    {
        UpdateSound(FMath::Abs(Pedal));
    }
    if (Testing)
    {
        SmokeTest();
    }
    else if (!Grounded)
    {
        ResetCar();
    }
}

void ASportsCar::SmokeTest()
{
    ++TestFrame;
    if (TestFrame == 45)
    {
        OrbitYaw = 33;
    }
    if (TestFrame == 80)
    {
        OrbitYaw = 0;
    }
    if (TestFrame == 75 || TestFrame == 112 || TestFrame == 214)
    {
        FScreenshotRequest::RequestScreenshot(TEXT("Doua.png"), false, true);
    }
    if (TestFrame == 175)
    {
        View = 3;
    }
    if (TestFrame == 240)
    {
        PeakTestSpeed = SpeedKmh();
        View = 0;
    }
    if (TestFrame == 360)
    {
        const bool Passed = Grounded && PeakTestSpeed > 50 && Speed < -1;
        UE_LOG(LogTemp, Display, TEXT("DouaTest %s: %.1f km/h, reverse %.1f m/s, %s"),
            Passed ? TEXT("PASS") : TEXT("FAIL"), PeakTestSpeed, Speed, *GetActorLocation().ToString());
        FPlatformMisc::RequestExitWithStatus(false, Passed ? 0 : 1);
    }
}

void ADriveHUD::DrawHUD()
{
    Super::DrawHUD();
    const auto* Driver = Cast<ASportsCar>(GetOwningPawn());
    if (!Driver || !Canvas)
    {
        return;
    }
    if (Driver->IsDrivePaused())
    {
        DrawRect(FLinearColor(0, .01f, .015f, .74f), 28, 28, 250, 54);
        DrawText(TEXT("PAUSE     /     P pour reprendre"), FLinearColor::White, 44, 44, nullptr, 1.25f);
    }
    const float X = Canvas->SizeX - 225.f;
    const float Y = Canvas->SizeY - 112.f;
    const FLinearColor Gold(1, .68f, .08f);
    DrawRect(FLinearColor(0, .01f, .015f, .74f), X, Y, 195, 83);
    DrawRect(Gold, X, Y, 195 * Driver->EngineSpeed() / 9050, 3);
    const FString GearText = Driver->CurrentGear() < 0 ? TEXT("R") : FString::FromInt(Driver->CurrentGear());
    DrawText(GearText, Gold, X + 16, Y + 14, GEngine->GetLargeFont(), 1.8f);
    const int32 Speed = FMath::RoundToInt(Driver->SpeedKmh());
    const int32 Segments[] = {63, 6, 91, 79, 102, 109, 125, 7, 127, 111};
    struct FBar
    {
        float X;
        float Y;
        float Width;
        float Height;
    };
    const FBar Bars[] = {
        {2, 0, 15, 3}, {18, 2, 3, 14}, {18, 19, 3, 14}, {2, 32, 15, 3},
        {0, 19, 3, 14}, {0, 2, 3, 14}, {2, 16, 15, 3}
    };
    int32 Place = 100;
    for (int32 Column = 0; Column < 3; ++Column)
    {
        const int32 Digit = Speed / Place % 10;
        const FLinearColor Ink = Speed < Place && Place > 1 ? FLinearColor(.16f, .18f, .18f) : FLinearColor::White;
        for (int32 I = 0; I < 7; ++I)
        {
            if (Segments[Digit] & (1 << I))
            {
                const auto& Bar = Bars[I];
                DrawRect(Ink, X + 50 + Column * 28 + Bar.X, Y + 13 + Bar.Y, Bar.Width, Bar.Height);
            }
        }
        Place /= 10;
    }
    DrawText(TEXT("km/h"), FLinearColor::White, X + 143, Y + 24);
    DrawText(TEXT("VILLEURBANNE   /   LA DOUA"), FLinearColor::White, X + 15, Y + 56);
}
