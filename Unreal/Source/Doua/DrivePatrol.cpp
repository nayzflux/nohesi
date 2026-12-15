#include "DrivePatrol.h"
#include "City.h"
#include "Drive.h"
#include "Surface.h"
#include "Components/AudioComponent.h"
#include "Components/BoxComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/HUD.h"
#include "GameFramework/PlayerController.h"
#include "Sound/SoundWave.h"

namespace
{
// Fictional challenge gates on the game's road mesh, in campus coordinates.
// The original highway course lies outside the playable district.
struct FChallengeGate
{
    FVector Center;
    double Heading;
    double HalfWidth;
};

const FChallengeGate Challenges[] = {
    {{-4636, 4312, -60}, 72.1, 321},
    {{1893, -13237, -76}, 76.98, 242},
    {{-32335, 13952, -290}, 162.25, 322},
    {{-42935, -25236, -87}, -10.1, 277},
    {{47840, -1217, -139}, 78.22, 242}
};
}

void FDrivePatrol::Build(ASportsCar* Car)
{
    Player = Car;
    for (const auto& Gate : Challenges) Cameras.Add(Gate.Center);
    auto* Horn = LoadObject<USoundWave>(nullptr, TEXT("/Game/DriveAudio/Horn.Horn"));
    if (Horn)
    {
        auto* Audio = NewObject<UAudioComponent>(Car);
        Audio->SetupAttachment(Car->GetRootComponent());
        Audio->bAutoActivate = false;
        Audio->bAutoDestroy = false;
        Audio->bAllowSpatialization = false;
        Audio->SetSound(Horn);
        Audio->RegisterComponent();
        Siren = Audio;
    }
    Reset();
}

void FDrivePatrol::ClearCars()
{
    for (auto& Unit : Cars)
    {
        if (Unit.Actor.IsValid()) Unit.Actor->Destroy();
    }
    if (Siren.IsValid()) Siren->Stop();
    Cars.Reset();
    DesiredCars = 0;
    ChaseTime = 0;
    Held = 0;
    Far = 0;
}

void FDrivePatrol::Reset()
{
    ClearCars();
    Trail.Reset();
    if (Player) Previous = Player->GetActorLocation();
    Calm = 0;
    Notice = 0;
    Flash = 0;
}

FVector FDrivePatrol::Sample(double Distance) const
{
    for (int32 I = 1; I < Trail.Num(); ++I)
    {
        const auto& A = Trail[I - 1];
        const auto& B = Trail[I];
        if (Distance > B.Distance) continue;
        const double Alpha = FMath::Max(0., Distance - A.Distance) / (B.Distance - A.Distance);
        return FMath::Lerp(A.Position, B.Position, Alpha);
    }
    return Trail.Last().Position;
}

void FDrivePatrol::Dispatch()
{
    auto* Car = Player->GetWorld()->SpawnActor<AActor>();
    if (!Car) return;
    auto& Unit = Cars.AddDefaulted_GetRef();
    Unit.Actor = Car;
    Unit.Distance = FMath::Max(Trail[0].Distance, Trail.Last().Distance - 13000 - 4500 * (Cars.Num() - 1));
    Unit.Speed = FMath::Max(2500., Player->SpeedKmh() / .036);
    auto* Body = NewObject<UBoxComponent>(Car);
    Car->SetRootComponent(Body);
    Body->InitBoxExtent(FVector(213, 89, 68));
    Body->SetCollisionObjectType(ECC_WorldDynamic);
    Body->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    Body->SetCollisionResponseToAllChannels(ECR_Block);
    Body->SetGenerateOverlapEvents(false);
    Body->RegisterComponent();
    LoadDistrict(Car, TEXT("Traffic1"), ECC_WorldDynamic, false);

    auto* Bar = NewObject<UStaticMeshComponent>(Car);
    Bar->SetupAttachment(Body);
    Bar->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Bar->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
    Bar->SetRelativeLocation(FVector(0, 0, 84));
    Bar->SetRelativeScale3D(FVector(.25, 1.17, .11));
    Bar->SetMaterial(0, DouaSurface(Bar, FLinearColor(.01f, .09f, .88f), .18f, .35f));
    Bar->RegisterComponent();

    auto* Light = NewObject<UPointLightComponent>(Car);
    Light->SetupAttachment(Body);
    Light->SetRelativeLocation(FVector(0, 0, 98));
    Light->SetLightColor(FLinearColor(.01f, .18f, 1));
    Light->SetAttenuationRadius(1150);
    Light->SetCastShadows(false);
    Light->RegisterComponent();
    Unit.Beacon = Light;
}

int32 FDrivePatrol::Tick(float Dt, bool Enabled)
{
    if (!Player) return 0;
    const FVector Position = Player->GetActorLocation();
    if (!Enabled || FVector::Dist2D(Position, Previous) > 4000)
    {
        if (!Trail.IsEmpty()) Reset();
        Previous = Position;
        return 0;
    }
    if (Trail.IsEmpty()) Trail.Add(FSample{Previous, 0});
    const double Step = FVector::Dist2D(Position, Trail.Last().Position);
    if (Step >= 300)
    {
        Trail.Add(FSample{Position, Trail.Last().Distance + Step});
        if (Trail.Num() > 270) Trail.RemoveAt(0, 20);
    }

    Calm -= Dt;
    Notice -= Dt;
    Flash -= Dt;
    const float Speed = Player->SpeedKmh();
    for (const auto& Gate : Challenges)
    {
        if (Calm > 0 || Speed <= 55) break;
        const FVector Axis = FRotator(0, Gate.Heading, 0).Vector();
        const double Before = FVector::DotProduct(Previous - Gate.Center, Axis);
        const double After = FVector::DotProduct(Position - Gate.Center, Axis);
        if (Before == After || Before * After > 0) continue;
        const FVector Hit = FMath::Lerp(Previous, Position, Before / (Before - After));
        if (FVector::Dist2D(Hit, Gate.Center) > Gate.HalfWidth + 60 || FMath::Abs(Hit.Z - Gate.Center.Z) > 300) continue;
        DesiredCars = FMath::Min(2, DesiredCars + 1);
        Message = FString::Printf(TEXT("FLASHÉ    %d km/h"), FMath::RoundToInt(Speed));
        Notice = 2.2f;
        Flash = .28f;
        Calm = 4;
    }
    Previous = Position;
    if (!DesiredCars) return 0;
    ChaseTime += Dt;
    if (ChaseTime > 30) DesiredCars = 2;
    const double Head = Trail.Last().Distance;
    if (Cars.Num() < DesiredCars && ChaseTime > 1.2f + Cars.Num() * 1.5f &&
        Head - Trail[0].Distance > 3000 + Cars.Num() * 4500)
    {
        Dispatch();
    }

    double Nearest = 100000;
    double AheadLimit = Head - 520;
    for (auto& Unit : Cars)
    {
        if (!Unit.Actor.IsValid()) continue;
        const double Gap = AheadLimit - Unit.Distance;
        if (Gap < 1200) Unit.CatchingUp = false;
        const FVector Here = Sample(Unit.Distance);
        const FVector Aim = Sample(Unit.Distance + 550);
        const FVector Look = Sample(Unit.Distance + 1500);
        const double Bend = FVector::DotProduct((Aim - Here).GetSafeNormal2D(), (Look - Aim).GetSafeNormal2D());
        double Target = Unit.CatchingUp ? Speed / .036 + 1800 : 7200;
        if (Bend < .91) Target = FMath::Min(Target, 1300.);
        Unit.Speed = FMath::FInterpConstantTo(Unit.Speed, Target, double(Dt), Target < Unit.Speed ? 1100. : 650.);
        Unit.Distance = FMath::Min(AheadLimit, Unit.Distance + Unit.Speed * Dt);
        AheadLimit = Unit.Distance - 550;
        const FVector Location = Sample(Unit.Distance);
        const FVector Direction = Sample(Unit.Distance + 250) - Sample(Unit.Distance - 250);
        Unit.Actor->SetActorLocationAndRotation(Location + FVector(0, 0, 76), Direction.Rotation());
        Nearest = FMath::Min(Nearest, FVector::Dist2D(Location, Position));
        if (Unit.Beacon.IsValid())
        {
            Unit.Beacon->SetIntensity(FMath::Fmod(ChaseTime, .43f) < .17f ? 3500000.f : 0.f);
        }
    }

    if (Siren.IsValid() && !Cars.IsEmpty())
    {
        Siren->SetVolumeMultiplier(Player->Volume * .25f * FMath::Clamp(1. - Nearest / 30000., 0., 1.));
        Siren->SetPitchMultiplier(FMath::Fmod(ChaseTime, .88f) < .44f ? 1.35f : 1.75f);
        if (!Siren->IsPlaying()) Siren->Play();
    }
    Held = Nearest < 1700 && Speed < 7.2f ? Held + Dt : 0;
    Far = Nearest > 30000 && Cars.Num() == DesiredCars ? Far + Dt : FMath::Max(0.f, Far - 2 * Dt);
    if (Held < 2.2f && Far < 6) return 0;
    const bool Caught = Held >= 2.2f;
    ClearCars();
    Message = Caught ? TEXT("INTERPELLÉ    −2 000") : TEXT("POLICE SEMÉE    +1 500");
    Notice = 2.4f;
    Calm = Caught ? 12 : 4;
    return Caught ? -2000 : 1500;
}

void FDrivePatrol::Draw(AHUD* Hud) const
{
    if (!Hud || !Player || Trail.IsEmpty() || !Hud->GetOwningPlayerController()) return;
    int32 W = 0;
    int32 H = 0;
    Hud->GetOwningPlayerController()->GetViewportSize(W, H);
    if (Player->Effects && (Flash > .21f || (Flash > 0 && Flash < .07f)))
    {
        Hud->DrawRect(FLinearColor(1, 1, 1, .32f), 0, 0, W, H);
    }

    FString Label;
    if (Notice > 0) Label = Message;
    else if (DesiredCars > 0)
    {
        Label = FString::Printf(TEXT("POURSUITE    %d s"), FMath::FloorToInt(ChaseTime));
        if (Far > 0) Label = FString::Printf(TEXT("ÉVASION    %.1f s"), 6 - Far);
        if (Held > 0) Label = FString::Printf(TEXT("INTERPELLATION    %.1f s"), 2.2f - Held);
    }
    else
    {
        const FVector Heading = Player->GetActorForwardVector();
        for (const auto& Gate : Challenges)
        {
            const FVector Offset = Gate.Center - Previous;
            if (Offset.Size2D() > 12000 || FVector::DotProduct(Heading, Offset.GetSafeNormal2D()) < .97) continue;
            Label = FString::Printf(TEXT("50 km/h    •    %d m"), FMath::RoundToInt(Offset.Size2D() / 100));
            break;
        }
    }
    if (Label.IsEmpty()) return;
    const float X = W / 2.f - 121;
    const float Y = H * .27f;
    Hud->DrawRect(FLinearColor(.01f, .025f, .08f, .88f), X, Y, 242, 36);
    Hud->DrawRect(FLinearColor(.06f, .43f, 1.f), X, Y, 4, 36);
    Hud->DrawText(Label, FLinearColor::White, X + 16, Y + 8, nullptr, 1.18f);
}

