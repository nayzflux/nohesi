#include "City.h"
#include "Surface.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/VolumetricCloudComponent.h"
#include "Engine/World.h"
#include "ProceduralMeshComponent.h"
#include "Serialization/MemoryReader.h"

namespace
{
template<typename T>
T* AddComponent(AActor* Owner)
{
    auto* Component = NewObject<T>(Owner);
    Component->SetupAttachment(Owner->GetRootComponent());
    Component->SetMobility(EComponentMobility::Movable);
    return Component;
}

void Afternoon(AActor* Owner)
{
    auto* Sun = AddComponent<UDirectionalLightComponent>(Owner);
    Sun->SetRelativeRotation(FRotator(-23, 140, 0));
    Sun->SetIntensity(46000.f);
    Sun->SetLightSourceAngle(1.25f);
    Sun->SetLightColor(FLinearColor(1.f, .86f, .69f));
    Sun->SetAtmosphereSunLight(true);
    Sun->SetDynamicShadowDistanceMovableLight(22000);
    Sun->SetDynamicShadowCascades(4);
    Sun->RegisterComponent();

    auto* Atmosphere = AddComponent<USkyAtmosphereComponent>(Owner);
    Atmosphere->RegisterComponent();

    auto* Clouds = AddComponent<UVolumetricCloudComponent>(Owner);
    Clouds->RegisterComponent();

    auto* Sky = AddComponent<USkyLightComponent>(Owner);
    Sky->SetIntensity(1.35f);
    Sky->SetRealTimeCapture(true);
    Sky->RegisterComponent();

    auto* Haze = AddComponent<UExponentialHeightFogComponent>(Owner);
    Haze->SetFogDensity(.006f);
    Haze->SetStartDistance(4500.f);
    Haze->RegisterComponent();
}

}

// Source Y and Z are swapped. Keep clockwise winding for Unreal,
// but reverse the cross product to recover the outward normal.
void LoadDistrict(AActor* Owner, const FString& Name, ECollisionChannel Channel, bool bEnvironment)
{
    const bool bLeaves = Name == TEXT("Foliage");
    const FVector2D LeafUV[] = {{0, 1}, {0, 0}, {1, 0}, {0, 1}, {1, 0}, {1, 1}};
    TArray<uint8> Data;
    const FString Path = FPaths::ProjectContentDir() / TEXT("City") / (Name + TEXT(".bin"));
    if (!FFileHelper::LoadFileToArray(Data, *Path))
    {
        UE_LOG(LogTemp, Fatal, TEXT("Missing city data: %s"), *Path);
    }
    FMemoryReader Reader(Data);
    uint32 Magic = 0;
    uint32 Groups = 0;
    Reader << Magic << Groups;
    if (Magic != 0x31554F44 || Groups > 10000)
    {
        UE_LOG(LogTemp, Fatal, TEXT("Invalid city header: %s"), *Name);
    }

    int32 Total = 0;
    for (uint32 Group = 0; Group < Groups; ++Group)
    {
        uint32 Count = 0;
        uint32 Flags = 0;
        FLinearColor Color = FLinearColor::White;
        float Roughness = 0;
        float Metallic = 0;
        Reader << Count << Flags << Color.R << Color.G << Color.B << Roughness << Metallic;
        if (Reader.IsError() || Count % 3 || Count > (Reader.TotalSize() - Reader.Tell()) / 12)
        {
            UE_LOG(LogTemp, Fatal, TEXT("Corrupt geometry: %s"), *Name);
        }

        const bool Solid = (Flags & 1) != 0;
        const uint32 GroundFinish = Flags >> 1;
        const TCHAR* Finish = bEnvironment ? TEXT("Masonry") : TEXT("Paint");
        double TileSize = 425.;
        if (bLeaves)
        {
            Finish = TEXT("Canopy");
        }
        else if (GroundFinish == 1)
        {
            Finish = TEXT("Asphalt");
            TileSize = 825.;
        }
        else if (GroundFinish == 2)
        {
            Finish = TEXT("Paving");
            TileSize = 320.;
        }

        TArray<FVector> Points;
        TArray<int32> Indices;
        TArray<FVector> Normals;
        TArray<FVector2D> UVs;
        Points.Reserve(Count);
        Indices.Reserve(Count);
        Normals.Reserve(Count);
        UVs.Reserve(Count);
        for (uint32 Index = 0; Index < Count; Index += 3)
        {
            FVector3f Triangle[3];
            Reader.Serialize(Triangle, sizeof(Triangle));
            const FVector Normal = FVector(FVector3f::CrossProduct(
                Triangle[2] - Triangle[0], Triangle[1] - Triangle[0])).GetSafeNormal();
            const bool bFlat = FMath::Abs(Normal.Z) > .65;
            const bool bAlongX = FMath::Abs(Normal.Y) > FMath::Abs(Normal.X);
            for (const FVector3f& Point : Triangle)
            {
                Indices.Add(Points.Add(FVector(Point)));
                Normals.Add(Normal);
                const double U = bFlat || bAlongX ? Point.X : Point.Y;
                if (bLeaves)
                {
                    UVs.Add(LeafUV[UVs.Num() % 6]);
                }
                else
                {
                    UVs.Add(FVector2D(U, bFlat ? Point.Y : Point.Z) / TileSize);
                }
            }
        }

        auto* Mesh = AddComponent<UProceduralMeshComponent>(Owner);
        // Flat terrain receives shadows. Only raised geometry casts them.
        Mesh->SetCastShadow(Name != TEXT("Streets"));
        Mesh->SetCollisionObjectType(Channel);
        Mesh->SetCollisionEnabled(Solid ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
        Mesh->SetCollisionResponseToAllChannels(ECR_Block);
        Mesh->SetGenerateOverlapEvents(false);
        Mesh->SetCanEverAffectNavigation(false);
        Mesh->CreateMeshSection(0, Points, Indices, Normals, UVs, {}, {}, Solid != 0);
        Mesh->SetMaterial(0, DouaSurface(Mesh, Color, Roughness, Metallic, Finish));
        Mesh->RegisterComponent();
        Total += Count / 3;
    }
    UE_LOG(LogTemp, Display, TEXT("La Doua %s: %d triangles"), *Name, Total);
}

void BuildCampus(UWorld* World)
{
    auto* Campus = World->SpawnActor<AActor>();
    auto* Root = NewObject<USceneComponent>(Campus);
    Campus->SetRootComponent(Root);
    Root->RegisterComponent();
    Afternoon(Campus);
    LoadDistrict(Campus, TEXT("Streets"), ECC_WorldStatic);
    LoadDistrict(Campus, TEXT("Buildings"), ECC_WorldDynamic);
    LoadDistrict(Campus, TEXT("Furniture"), ECC_WorldDynamic);
    LoadDistrict(Campus, TEXT("Foliage"), ECC_WorldStatic);
}
