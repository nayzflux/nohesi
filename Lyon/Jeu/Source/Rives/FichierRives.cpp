#include "FichierRives.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"
#include "IImageWrapper.h"
#include "IImageWrapperModule.h"
#include "Engine/Texture2D.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "StaticMeshResources.h"
#include "Rendering/ColorVertexBuffer.h"
#include "Rendering/StaticMeshVertexBuffer.h"
#include "Rendering/PositionVertexBuffer.h"
#include "RHI.h"

namespace Lyon
{
FString Chemin(const FString& Relatif)
{
    return FPaths::Combine(FPaths::ProjectContentDir(),TEXT("Territoire"),Relatif);
}
FDocument Document(const FString& Nom)
{
    FString Text; FDocument Obj;
    if (FFileHelper::LoadFileToString(Text,*Chemin(Nom+TEXT(".json"))))
    {
        if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Obj))
            UE_LOG(LogTemp,Error,TEXT("LYON | JSON illisible %s"),*Nom);
    }
    return Obj;
}
FValeurs Liste(const FString& Nom)
{
    FString Text; FValeurs Items;
    if (FFileHelper::LoadFileToString(Text,*Chemin(Nom+TEXT(".json"))))
        FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Items);
    return Items;
}
FVector Triplet(const FValeurs& V, int32 I)
{
    if(I<0 || I+3>V.Num()) return FVector::ZeroVector;
    return {V[I]->AsNumber(),V[I+1]->AsNumber(),V[I+2]->AsNumber()};
}
TArray<FVector> Trajet(const FString& Nom)
{
    TArray<FVector> Points;
    for(const auto& P:Liste(Nom))
    {
        FVector V=Triplet(P->AsArray());
        Points.Add(Position(V.X,V.Y,V.Z));
    }
    return Points;
}
void Catalogue(const FString& Nom,TArray<FLot>& Sortie)
{
    auto Doc=Document(Nom);
    if(!Doc || Doc->GetStringField(TEXT("format"))!=TEXT("RIV2")) return;
    for(auto& Valeur:Doc->GetArrayField(TEXT("lots")))
    {
        auto O=Valeur->AsObject();
        FLot L;
        L.Couche=Nom;
        L.Fichier=O->GetStringField(TEXT("f"));
        if(!FPaths::IsRelative(L.Fichier) || L.Fichier.Contains(TEXT("..")) || !L.Fichier.EndsWith(TEXT(".riv"))) continue;
        L.Matiere=O->GetStringField(TEXT("m"));
        L.Role=O->GetStringField(TEXT("r"));
        L.Triangles=O->GetIntegerField(TEXT("t"));
        O->TryGetStringField(TEXT("g"),L.Groupe);
        O->TryGetStringField(TEXT("id"),L.Modele);
        O->TryGetStringField(TEXT("atlas"),L.Atlas);
        O->TryGetNumberField(TEXT("range"),L.Portee);
        const FValeurs* Sources=nullptr;
        if(O->TryGetArrayField(TEXT("sources"),Sources))
            for(const auto& S:*Sources)L.SourcesLOD.Add(S->AsString());
        if(Nom==TEXT("photo"))
        {
            L.IdentitePhoto=O->GetStringField(TEXT("n"));
            L.ParentPhoto=O->GetStringField(TEXT("p"));
            L.NiveauPhoto=O->GetIntegerField(TEXT("d"));
            L.NbEnfants=O->GetIntegerField(TEXT("c"));
        }
        auto& B=O->GetArrayField(TEXT("b"));
        L.Limites=FBox(Triplet(B),Triplet(B,3));
        Sortie.Add(MoveTemp(L));
    }
}
static TArray64<uint8> Reduire(const uint8* Data,int32 W,int32 H)
{
    // Filtre quadratique sur les Jpeg sRGB, bord dupliqué pour une dimension unitaire.
    const int32 W2=FMath::Max(W>>1,1);
    const int32 H2=FMath::Max(H>>1,1);
    TArray64<uint8> Dst;
    Dst.SetNumUninitialized(W2*H2*4);
    for(int32 Y=0;Y<H2;++Y)
    {
        const uint8* A=Data+Y*2*W*4;
        const uint8* B=(H>1)? A+W*4:A;
        uint8* D=Dst.GetData()+Y*W2*4;
        int32 S=W>1?4:0;
        for(int32 X=0;X<W2;++X,A+=8,B+=8,D+=4)
        {
            for(int32 J=0;J<3;++J)
                D[J]=uint8(.5f+FMath::Sqrt(.25f*(A[J]*A[J]+A[J+S]*A[J+S]+B[J]*B[J]+B[J+S]*B[J+S])));
            D[3]=255;
        }
    }
    return Dst;
}
bool FPaquet::Lire(const FString& Fichier,IImageWrapperModule* Images,int32 TailleMax)
{
    if(!FFileHelper::LoadFileToArray(Bloc,*Chemin(Fichier)) || Bloc.Num()<16) return false;
    const uint32* H=reinterpret_cast<const uint32*>(Bloc.GetData());
    if(FMemory::Memcmp(Bloc.GetData(),"RIV2",4)!=0 || H[1]>16000000 || H[2]>64000000 || H[2]%3 || H[1]<3 || H[2]<3
       || 16LL+32LL*H[1]+4LL*H[2]+H[3]!=Bloc.Num()) return false;
    NV=int32(H[1]);NI=int32(H[2]);
    for(int32 I=0;I<NI;++I) if(Indices()[I]>=H[1]) return false;
    if(!Images || !H[3])return true;
    const uint8* Debut=Bloc.GetData()+Bloc.Num()-H[3];
    TSharedPtr<IImageWrapper> Decodeur=Images->CreateImageWrapper(EImageFormat::JPEG);
    if(!Decodeur || !Decodeur->SetCompressed(Debut,H[3])) return false;
    Largeur=Decodeur->GetWidth(); Hauteur=Decodeur->GetHeight();
    if(Largeur<1 || Hauteur<1 || Largeur>16384 || Hauteur>16384 || int64(Largeur)*Hauteur>68000000LL) return false;
    TArray64<uint8> Base;
    if(!Decodeur->GetRaw(ERGBFormat::BGRA,8,Base)) return false;
    while(FMath::Max(Largeur,Hauteur)>FMath::Max(TailleMax,16))
    {
        Base=Reduire(Base.GetData(),Largeur,Hauteur);
        Largeur=FMath::Max(1,Largeur>>1); Hauteur=FMath::Max(1,Hauteur>>1);
    }
    Mips.Add(MoveTemp(Base));
    for(int32 W=Largeur,Ht=Hauteur;W>1 || Ht>1;W=FMath::Max(W>>1,1),Ht=FMath::Max(Ht>>1,1))
        Mips.Add(Reduire(Mips.Last().GetData(),W,Ht));
    return true;
}
UTexture2D* FPaquet::Texture() const
{
    if(Mips.IsEmpty() || Largeur<1 || Hauteur<1 || Mips[0].Num()!=int64(Largeur)*Hauteur*4)return nullptr;
    // Un bloc de pixels passé au constructeur déclencherait déjà UpdateResource sur le fil de rendu.
    // Ne publier la texture qu'une fois tous les niveaux de détail écrits.
    UTexture2D* T=UTexture2D::CreateTransient(Largeur,Hauteur,PF_B8G8R8A8,NAME_None);
    if(!T)return nullptr;
    T->SRGB=true;T->NeverStream=true;
    T->AddressX=TA_Clamp;T->AddressY=TA_Clamp;T->Filter=TF_Default;
    auto* Data=T->GetPlatformData();
    auto& Base=Data->Mips[0];
    void* Pixels=Base.BulkData.Lock(LOCK_READ_WRITE);
    FMemory::Memcpy(Pixels,Mips[0].GetData(),Mips[0].Num());
    Base.BulkData.Unlock();
    for(int32 I=1;I<Mips.Num();++I)
    {
        auto* Mip=new FTexture2DMipMap;
        Mip->SizeX=FMath::Max(1,Largeur>>I); Mip->SizeY=FMath::Max(1,Hauteur>>I); Mip->SizeZ=1;
        Mip->BulkData.Lock(LOCK_READ_WRITE);
        FMemory::Memcpy(Mip->BulkData.Realloc(Mips[I].Num()),Mips[I].GetData(),Mips[I].Num());
        Mip->BulkData.Unlock();
        Data->Mips.Add(Mip);
    }
    T->UpdateResource();
    return T;
}
void FPaquet::Fractionner(double Pas,TArray<FPaquet>& Sections)const
{
    // Garder les faces et le repère inchangés. Seules les limites utilisées pour
    // le rejet et les ombres deviennent locales. La collision reste continue.
    if(Pas<=0. || !Mips.IsEmpty() || NI<6)return;
    TMap<FIntPoint,TArray<uint32>> Grille;
    auto* V=Sommets();
    for(int K=0;K<NI;K+=3)
    {
        const auto* I=Indices()+K;
        auto B=V[I[0]].Point()+V[I[1]].Point()+V[I[2]].Point();
        FIntPoint Id(FMath::FloorToInt(B.X/(3.*Pas)),FMath::FloorToInt(B.Y/(3.*Pas)));
        Grille.FindOrAdd(Id).Append(I,3);
    }
    if(Grille.Num()<2 || Grille.Num()>256)return;
    Sections.Reserve(Grille.Num());
    TArray<int32> Inv;
    Inv.Init(-1,NV);
    TArray<int32> Liste;
    int32 Total=0;
    for(auto& Cellule:Grille)
    {
        auto& Ind=Cellule.Value;
        Liste.Reset();
        for(uint32& J:Ind)
        {
            int32& N=Inv[J];
            if(N<0)N=Liste.Add(J);
            J=N;
        }
        auto& P=Sections.AddDefaulted_GetRef();
        P.NV=Liste.Num();P.NI=Ind.Num();Total+=P.NI;
        P.Bloc.SetNumUninitialized(16+P.NV*sizeof(FSommet)+P.NI*sizeof(uint32));
        FMemory::Memzero(P.Bloc.GetData(),16);
        auto* Dest=reinterpret_cast<FSommet*>(P.Bloc.GetData()+16);
        for(int32 J=0;J<P.NV;++J)
        {
            Dest[J]=V[Liste[J]];
            Inv[Liste[J]]=-1;
        }
        FMemory::Memcpy(Dest+P.NV,Ind.GetData(),P.NI*sizeof(uint32));
    }
    check(Total==NI);
}
UStaticMesh* FPaquet::Maillage(UMaterialInterface* Material,const FVector& Pivot) const
{
    if(NV<=0 || NI<=0 || !Material) return nullptr;
    UStaticMesh* SM=NewObject<UStaticMesh>(GetTransientPackage(),NAME_None,RF_Transient);
    SM->GetStaticMaterials().Emplace(Material,FName(TEXT("Surface")));
    SM->SetRenderData(MakeUnique<FStaticMeshRenderData>());
    FStaticMeshRenderData* R=SM->GetRenderData();
    R->AllocateLODResources(1);
    // Chaque dalle arrive entièrement en RAM. Il n'existe aucun mip de géométrie externe dans le DDC.
    SM->NeverStream=true;
    R->NumInlinedLODs=1;
    R->LODResources[0].bBuffersInlined=true;
    SM->GetStaticMaterials()[0].UVChannelData.bInitialized=true;
    SM->GetStaticMaterials()[0].UVChannelData.LocalUVDensities[0]=100.f;
    FStaticMeshLODResources& LOD=R->LODResources[0];
    auto& VB=LOD.VertexBuffers;
    VB.PositionVertexBuffer.Init(NV,true);
    VB.StaticMeshVertexBuffer.SetUseFullPrecisionUVs(true);
    VB.StaticMeshVertexBuffer.Init(NV,1,true);
    VB.ColorVertexBuffer.Init(NV,true);
    FBox B(ForceInit);
    for(int32 I=0;I<NV;++I)
    {
        const FSommet& S=Sommets()[I];
        FVector3f P=(S.Point()-FVector3f(Pivot))*100.f;
        FVector3f Normal=FVector3f(float(S.Nx),float(S.Ny),float(S.Nz)).GetSafeNormal(1.e-6f,FVector3f::UpVector);
        FVector3f Tg(float(S.Tx),float(S.Ty),float(S.Tz));
        Tg-=Normal*(Tg|Normal);
        if(!Tg.Normalize())
        {
            FVector3f Temp;
            Normal.FindBestAxisVectors(Tg,Temp);
        }
        FVector3f Other=Normal^Tg;
        if(S.Tw<0) Other=-Other;
        VB.PositionVertexBuffer.VertexPosition(I)=P;
        VB.StaticMeshVertexBuffer.SetVertexTangents(I,Tg,Other,Normal);
        VB.StaticMeshVertexBuffer.SetVertexUV(I,0,FVector2f(S.U,S.V));
        VB.ColorVertexBuffer.VertexColor(I)=FColor(S.R,S.G,S.B,S.A);
        B+=FVector(P);
    }
    LOD.bHasColorVertexData=true;
    TArray<uint32> Triangles(Indices(),NI); LOD.IndexBuffer.SetIndices(Triangles,EIndexBufferStride::AutoDetect);
    FStaticMeshSection& Slot=LOD.Sections.AddDefaulted_GetRef();
    Slot.FirstIndex=0;Slot.NumTriangles=NI/3;Slot.MinVertexIndex=0;Slot.MaxVertexIndex=NV-1;
    Slot.MaterialIndex=0;Slot.bEnableCollision=false; Slot.bCastShadow=true;
    R->Bounds=FBoxSphereBounds(B);
    SM->SetExtendedBounds(R->Bounds);
    R->ScreenSize[0].Default=1.f;
    SM->CreateBodySetup();
    if(IsRayTracingAllowed() && SM->bSupportRayTracing) R->InitializeRayTracingRepresentationFromRenderingLODs();
    SM->InitResources();
    return SM;
}
}
