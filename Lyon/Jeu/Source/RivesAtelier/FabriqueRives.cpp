#include "FabriqueRives.h"
#include "../Rives/FichierRives.h"
#include "MeshDescription.h"
#include "StaticMeshAttributes.h"
#include "Engine/StaticMesh.h"
#include "StaticMeshResources.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "FoliageType_InstancedStaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "UObject/SavePackage.h"
#include "UObject/Package.h"
#include "UObject/UObjectGlobals.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "HAL/FileManager.h"
#include "AssetCompilingManager.h"
#include "StaticMeshCompiler.h"

namespace AtelierLyon
{
static FString NomObjet(const FString& Long)
{
    return Long+TEXT(".")+FPackageName::GetLongPackageAssetName(Long);
}
static FString FichierObjet(const FString& Long)
{
    return FPackageName::LongPackageNameToFilename(Long,FPackageName::GetAssetPackageExtension());
}
template<class T> T* Faire(const FString& Long)
{
    if(!Long.StartsWith(TEXT("/Game/Rives/")) || !FPackageName::IsValidLongPackageName(Long))return nullptr;
    if(FPackageName::DoesPackageExist(Long))
    {
        auto* Existing=LoadObject<T>(nullptr,*NomObjet(Long));
        if(!Existing)return nullptr;
        Existing->Modify();
        return Existing;
    }
    auto* Package=CreatePackage(*Long);
    auto* Object=NewObject<T>(Package,FName(*FPackageName::GetLongPackageAssetName(Long)),RF_Public|RF_Standalone|RF_Transactional);
    FAssetRegistryModule::AssetCreated(Object);
    return Object;
}
static bool Sauver(UObject* Object)
{
    UPackage* P=Object->GetOutermost();
    Object->MarkPackageDirty();
    FString File=FichierObjet(P->GetName());
    IFileManager::Get().MakeDirectory(*FPaths::GetPath(File),true);
    FSavePackageArgs Save;
    Save.TopLevelFlags=RF_Public|RF_Standalone;
    Save.SaveFlags=SAVE_NoError;
    return UPackage::SavePackage(P,Object,*File,Save);
}
static bool Geometrie(UStaticMesh* M,int32 Niveau,const Lyon::FValeurs& Pieces,FVector Pivot)
{
    FMeshDescription Desc;
    FStaticMeshAttributes A(Desc);
    A.Register();
    auto Points=A.GetVertexPositions();
    auto Normals=A.GetVertexInstanceNormals();
    auto Tangents=A.GetVertexInstanceTangents();
    auto Signs=A.GetVertexInstanceBinormalSigns();
    auto Couleurs=A.GetVertexInstanceColors();
    auto UV=A.GetVertexInstanceUVs();
    UV.SetNumChannels(1);
    auto Noms=A.GetPolygonGroupMaterialSlotNames();
    int32 Num=0;
    for(const auto& P:Pieces)
    {
        const auto Piece=P->AsObject();
        auto File=Piece->GetStringField(TEXT("f"));
        if(File.Contains(TEXT("..")) || !FPaths::IsRelative(File))return false;
        Lyon::FPaquet Paquet;
        if(!Paquet.Lire(File,nullptr))return false;
        const FString Key=Piece->GetStringField(TEXT("parent"));
        FName Slot(*FString::Printf(TEXT("Surface_%d"),Num++));
        if(!Niveau)
        {
            auto* Parent=LoadObject<UMaterialInterface>(nullptr,*NomObjet(TEXT("/Game/Rives/")+Key));
            if(!Parent)return false;
            M->GetStaticMaterials().Emplace(Parent,Slot,Slot);
        }
        auto Groupe=Desc.CreatePolygonGroup();
        Noms[Groupe]=Slot;
        Desc.ReserveNewVertices(Paquet.NV);
        Desc.ReserveNewVertexInstances(Paquet.NI);
        Desc.ReserveNewTriangles(Paquet.NI/3);
        TArray<FVertexID> Id;
        Id.Reserve(Paquet.NV);
        for(int32 I=0;I<Paquet.NV;++I)
        {
            auto V=Desc.CreateVertex();
            Points[V]=(Paquet.Sommets()[I].Point()-FVector3f(Pivot))*100.f;
            Id.Add(V);
        }
        TArray<FVertexInstanceID> Sommets;
        Sommets.SetNum(3);
        for(int32 I=0;I<Paquet.NI;I+=3)
        {
            for(int32 J=0;J<3;++J)
            {
                auto K=Paquet.Indices()[I+J];
                auto VI=Desc.CreateVertexInstance(Id[K]);
                const Lyon::FSommet& S=Paquet.Sommets()[K];
                auto N=FVector3f(float(S.Nx),float(S.Ny),float(S.Nz)).GetSafeNormal(1.e-6f,FVector3f::UpVector);
                auto T=FVector3f(float(S.Tx),float(S.Ty),float(S.Tz));
                T-=N*(N|T);
                if(!T.Normalize()){FVector3f Y;N.FindBestAxisVectors(T,Y);}
                Normals[VI]=N;Tangents[VI]=T;Signs[VI]=S.Tw<0?-1.f:1.f;
                // Attributes are stored as linear floats. UE's static mesh build converts these to FColor.
                auto C=FLinearColor::FromSRGBColor(FColor(S.R,S.G,S.B,S.A));
                Couleurs[VI]=FVector4f(C.R,C.G,C.B,C.A);
                UV.Set(VI,0,FVector2f(S.U,S.V));
                Sommets[J]=VI;
            }
            Desc.CreateTriangle(Groupe,Sommets);
        }
    }
    auto& Source=M->GetSourceModel(Niveau);
    auto& Settings=Source.BuildSettings;
    Settings.bRecomputeTangents=false;
    Settings.bRecomputeNormals=false;
    Settings.bRemoveDegenerates=true;
    Settings.bGenerateLightmapUVs=false;
    Settings.bUseFullPrecisionUVs=true;
    Settings.bUseHighPrecisionTangentBasis=true;
    Settings.bBuildReversedIndexBuffer=false;
    Settings.bUseMikkTSpace=false;
    Source.ReductionSettings.PercentTriangles=1.f;
    Source.ScreenSize.Default=Niveau==0?1.f:Niveau==1?.135f:.042f;
    if(!M->CreateMeshDescription(Niveau,MoveTemp(Desc)))return false;
    M->CommitMeshDescription(Niveau);
    return true;
}
static bool Importer(const Lyon::FDocument& O,bool Remplacer)
{
    const FString Nom=O->GetStringField(TEXT("asset"));
    const FString Id=O->GetStringField(TEXT("nom"));
    const bool Plante=O->GetBoolField(TEXT("foliage"));
    const bool Arbre=O->GetStringField(TEXT("layer"))==TEXT("arbres");
    const bool Nanite=O->GetBoolField(TEXT("nanite"));
    const auto& Niveaux=O->GetArrayField(TEXT("lods"));
    const FString FT=FString(TEXT("/Game/Rives/Botanique/FT_"))+Id;
    if(!Remplacer && FPackageName::DoesPackageExist(Nom) && (!Plante || FPackageName::DoesPackageExist(FT)))return true;
    auto* M=Faire<UStaticMesh>(Nom);
    if(!M || !Niveaux.Num())return false;
    FVector Origine=Lyon::Triplet(O->GetArrayField(TEXT("origin")));
    M->SetLightingGuid();
    M->SetLightMapCoordinateIndex(0);
    M->SetNumSourceModels(Niveaux.Num());
    M->SetAutoComputeLODScreenSize(false);
    M->GetStaticMaterials().Reset();
    for(int32 I=0;I<Niveaux.Num();++I)
        if(!Geometrie(M,I,Niveaux[I]->AsArray(),Origine))return false;
    auto Options=M->GetNaniteSettings();
    Options.bEnabled=Nanite;
    Options.bExplicitTangents=true;
    if(Plante)Options.ShapePreservation=ENaniteShapePreservation::PreserveArea;
    M->SetNaniteSettings(Options);
    M->CreateBodySetup();
    TArray<FText> Erreurs;
    M->Build(true,&Erreurs);
    TArray<UStaticMesh*> Ensemble{M};
    FStaticMeshCompilingManager::Get().FinishCompilation(Ensemble);
    if(!M->GetRenderData() || M->GetNumLODs()<Niveaux.Num())return false;
    auto& Resource=M->GetRenderData()->LODResources[0];
    if(!Resource.GetNumTriangles())return false;
    UE_LOG(LogTemp,Display,TEXT("LYON_ATELIER | %s %d LOD, %d triangles, Nanite=%d, messages=%d"),*Nom,M->GetNumLODs(),Resource.GetNumTriangles(),M->HasValidNaniteData()?1:0,Erreurs.Num());
    for(const FText& Msg:Erreurs)UE_LOG(LogTemp,Warning,TEXT("LYON_ATELIER | %s"),*Msg.ToString());
    if(!Sauver(M))return false;
    if(Plante)
    {
        auto* Type=Faire<UFoliageType_InstancedStaticMesh>(FT);
        if(!Type)return false;
        Type->SetStaticMesh(M);
        Type->bEnableDensityScaling=!Arbre;
        Type->bEnableCullDistanceScaling=true;
        Type->CullDistance=Arbre?FInt32Interval(82000,110000):FInt32Interval(4500,6800);
        Type->CastShadow=true;
        if(!Sauver(Type))return false;
    }
    return true;
}
}
int32 UFabriqueRives::ImporterGeometrie(const FString& Manifeste,int32 Debut,int32 Nombre,bool Remplacer)
{
    auto Doc=Lyon::Document(Manifeste);
    if(!Doc || Debut<0)return -1;
    auto& Objets=Doc->GetArrayField(TEXT("objets"));
    int32 Fin=Nombre>0?FMath::Min(Debut+Nombre,Objets.Num()):Objets.Num();
    for(int32 I=Debut;I<Fin;++I)
    {
        if(!AtelierLyon::Importer(Objets[I]->AsObject(),Remplacer))
        {
            UE_LOG(LogTemp,Error,TEXT("LYON_ATELIER | Échec au rang %d (%s)"),I,*Objets[I]->AsObject()->GetStringField(TEXT("asset")));
            return -1;
        }
        if((I-Debut)%12==11)CollectGarbage(RF_NoFlags);
    }
    FAssetCompilingManager::Get().FinishAllCompilation();
    return Fin-Debut;
}
