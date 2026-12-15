#include "Trees.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/MemoryReader.h"

namespace
{
struct FTreeGroup
{
    UStaticMesh* Mesh = nullptr;
    TArray<FTransform> Instances;

    void Place(FVector Base, float Diameter, float Height, float Yaw)
    {
        // Keep the pivot on the surveyed trunk even for off-centre crowns.
        const FBox Bounds = Mesh->GetBoundingBox();
        const FVector Size = Bounds.GetSize();
        const double WidthScale = Diameter / FMath::Max(Size.X, Size.Y);
        const FVector Scale(WidthScale, WidthScale, Height / Size.Z);
        Base.Z -= Bounds.Min.Z * Scale.Z + 8.0;
        Instances.Emplace(FRotator(0, Yaw, 0), Base, Scale);
    }

    void Spawn(AActor* Owner) const
    {
        auto* Trees = NewObject<UHierarchicalInstancedStaticMeshComponent>(Owner);
        Trees->SetupAttachment(Owner->GetRootComponent());
        Trees->SetMobility(EComponentMobility::Static);
        Trees->SetStaticMesh(Mesh);
        Trees->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Trees->SetGenerateOverlapEvents(false);
        Trees->SetCanEverAffectNavigation(false);
        Trees->SetCullDistances(35000, 42000);
        Trees->AddInstances(Instances, false, false, false);
        Trees->RegisterComponent();
        UE_LOG(LogTemp, Display, TEXT("La Doua %s: %d trees"), *Mesh->GetName(), Instances.Num());
    }
};
}

void BuildTrees(UWorld* World)
{
    TArray<uint8> Bytes;
    const FString File = FPaths::ProjectContentDir() / TEXT("City/Trees.bin");
    constexpr int32 RecordBytes = 7 * sizeof(float);
    if (!FFileHelper::LoadFileToArray(Bytes, *File) || Bytes.IsEmpty() || Bytes.Num() % RecordBytes != 0)
    {
        UE_LOG(LogTemp, Error, TEXT("Invalid tree survey. Run node Unreal/Tools/trees.mjs"));
        return;
    }

    FTreeGroup Groups[2];
    Groups[0].Mesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Trees/Sapling/StaticMeshes/Sapling.Sapling"));
    Groups[1].Mesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Trees/Broadleaf/StaticMeshes/Broadleaf.Broadleaf"));
    if (!Groups[0].Mesh || !Groups[1].Mesh)
    {
        UE_LOG(LogTemp, Error, TEXT("Missing La Doua tree meshes"));
        return;
    }

    FMemoryReader Survey(Bytes);
    while (!Survey.AtEnd())
    {
        float X, Y, Z, Diameter, Height, Yaw, Model;
        Survey << X << Y << Z << Diameter << Height << Yaw << Model;
        Groups[Model > 0 ? 1 : 0].Place(FVector(X, Y, Z), Diameter, Height, Yaw);
    }
    auto* Grove = World->SpawnActor<AActor>();
    auto* Root = NewObject<USceneComponent>(Grove);
    Root->SetMobility(EComponentMobility::Static);
    Grove->SetRootComponent(Root);
    Root->RegisterComponent();
    for (const FTreeGroup& Group : Groups)
    {
        Group.Spawn(Grove);
    }
}
