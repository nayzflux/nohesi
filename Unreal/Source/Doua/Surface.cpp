#include "Surface.h"

UMaterialInstanceDynamic* DouaSurface(UObject* Outer, FLinearColor Color,
    float Roughness, float Metallic, const TCHAR* Finish)
{
    const FString Path = FString::Printf(TEXT("/Game/Drive/%s.%s"), Finish, Finish);
    auto* Parent = LoadObject<UMaterialInterface>(nullptr, *Path);
    if (!Parent)
    {
        UE_LOG(LogTemp, Fatal, TEXT("Missing material %s. Run Tools/assets.py."), *Path);
    }
    auto* Surface = UMaterialInstanceDynamic::Create(Parent, Outer);
    Surface->SetVectorParameterValue(TEXT("Tint"), Color);
    Surface->SetScalarParameterValue(TEXT("Roughness"), Roughness);
    Surface->SetScalarParameterValue(TEXT("Metallic"), Metallic);
    return Surface;
}
