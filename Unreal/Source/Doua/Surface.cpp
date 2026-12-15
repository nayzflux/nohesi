#include "Surface.h"

UMaterialInstanceDynamic* DouaSurface(UObject* Outer, FLinearColor Color,
    float Roughness, float Metallic, const TCHAR* Finish)
{
    const bool Original = FCString::Strcmp(Finish, TEXT("Paint")) == 0
        || FCString::Strcmp(Finish, TEXT("Masonry")) == 0;
    const TCHAR* Folder = Original ? TEXT("Drive") : TEXT("Street");
    const FString Path = FString::Printf(TEXT("/Game/%s/%s.%s"), Folder, Finish, Finish);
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
