#include "Traffic.h"
#include "City.h"
#include "Components/BoxComponent.h"
#include "Engine/World.h"
#include "Serialization/MemoryReader.h"

void FStreetTraffic::Build(UWorld* World)
{
    TArray<uint8> Bytes;
    const FString Path = FPaths::ProjectContentDir() / TEXT("City/Traffic.bin");
    if (!FFileHelper::LoadFileToArray(Bytes, *Path)) return;

    FMemoryReader Reader(Bytes);
    float RouteCount = 0;
    Reader << RouteCount;
    if (RouteCount != 2) return;

    const FVector Start(-6880, -2140, 0);
    for (int32 Index = 0; Index < RouteCount; ++Index)
    {
        float Count = 0;
        Reader << Count;
        if (Reader.IsError() || Count < 3 || Count > 5000) return;
        auto& Points = Routes.AddDefaulted_GetRef();
        for (int32 I = 0; I < Count; ++I)
        {
            FVector3f Position;
            Reader << Position.X << Position.Y << Position.Z;
            if (Reader.IsError() || Position.ContainsNaN()) return;
            Points.Add(FVector(Position));
        }

        const int32 Spacing = Index == 0 ? 12 : 24;
        for (int32 I = 0; I < Spacing; ++I)
        {
            const int32 First = I * Points.Num() / Spacing;
            if (FVector::Dist2D(Start, Points[First]) < 5200) continue;
            const int32 Model = Cars.Num() % 4;
            AActor* Car = World->SpawnActor<AActor>();
            if (!Car) continue;
            auto* Box = NewObject<UBoxComponent>(Car);
            Car->SetRootComponent(Box);
            Box->SetMobility(EComponentMobility::Movable);
            Box->InitBoxExtent(FVector(211, 89, 69));
            Box->SetCollisionObjectType(ECC_WorldDynamic);
            Box->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
            Box->SetCollisionResponseToAllChannels(ECR_Block);
            Box->SetGenerateOverlapEvents(false);
            Box->SetCanEverAffectNavigation(false);
            Box->RegisterComponent();
            Car->SetActorLocation(Points[First]);
            LoadDistrict(Car, FString::Printf(TEXT("Traffic%d"), Model), ECC_WorldDynamic, false);
            // Alternating slots keep the default flow evenly spaced on both loops.
            const float Threshold = (I % 2) + float((I / 2 * 5) % (Spacing / 2) + 1) / (Spacing / 2);
            Cars.Add(FCar{Car, Index, First, 0., 0., Threshold});
        }
    }
    Tick(0, Start);
}

void FStreetTraffic::SetDensity(float Density)
{
    if (CurrentDensity == Density)
    {
        return;
    }
    CurrentDensity = Density;
    for (const auto& Car : Cars)
    {
        if (Car.Actor.IsValid())
        {
            const bool Enabled = Density >= Car.Threshold;
            Car.Actor->SetActorHiddenInGame(!Enabled);
            Car.Actor->SetActorEnableCollision(Enabled);
        }
    }
}

void FStreetTraffic::Tick(float Dt, FVector PlayerPosition)
{
    for (FCar& Car : Cars)
    {
        auto* Actor = Car.Actor.Get();
        if (!Actor || Actor->IsHidden()) continue;
        const auto& Points = Routes[Car.Route];
        const int32 Count = Points.Num();
        const auto Ahead = [&](int32 Step) -> const FVector&
        {
            return Points[(Car.Point + Step) % Count];
        };
        const FVector Direction = (Ahead(2) - Ahead(0)).GetSafeNormal();
        const FVector Position = Actor->GetActorLocation();
        const FVector Relative = PlayerPosition - Position;
        const double Gap = FVector::DotProduct(Relative, Direction);
        const double Lateral = FMath::Abs(Relative.X * Direction.Y - Relative.Y * Direction.X);
        const double Turn = FVector::DotProduct(Direction, (Ahead(6) - Ahead(2)).GetSafeNormal());
        double Target = Turn < .89 ? 400. : 850.;
        if (Gap > 0 && Gap < 1500 && Lateral < 206)
        {
            Target = FMath::Clamp((Gap - 535.) * .95, 0., Target);
        }
        for (const FCar& Other : Cars)
        {
            if (&Other == &Car || !Other.Actor.IsValid() || Other.Actor->IsHidden()) continue;
            const FVector Offset = Other.Actor->GetActorLocation() - Position;
            const double Lead = FVector::DotProduct(Offset, Direction);
            if (Lead < 0 || Lead > 950) continue;
            if (FMath::Abs(Offset.X * Direction.Y - Offset.Y * Direction.X) > 190) continue;
            Target = FMath::Min(Target, FMath::Max(0., (Lead - 495.) * 1.65));
        }
        Car.Speed = FMath::FInterpConstantTo(Car.Speed, Target, double(Dt), Target < Car.Speed ? 620. : 280.);
        Car.Distance += Car.Speed * Dt;
        for (int32 Step = 0; Step < Count; ++Step)
        {
            const double Length = FVector::Distance(Ahead(0), Ahead(1));
            if (Car.Distance < Length)
            {
                const double Alpha = Car.Distance / Length;
                const FVector NewPosition = FMath::Lerp(Ahead(0), Ahead(1), Alpha);
                const FVector Behind = Points[(Car.Point + Count - 1) % Count];
                const FVector Heading = FMath::Lerp(Ahead(1) - Behind, Ahead(2) - Ahead(0), Alpha);
                Actor->SetActorLocationAndRotation(NewPosition, Heading.Rotation());
                break;
            }
            Car.Distance -= Length;
            Car.Point = (Car.Point + 1) % Count;
        }
    }
}
