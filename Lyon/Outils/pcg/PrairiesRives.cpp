#include "PrairiesRives.h"
#include "PCGCommon.h"
#include "PCGComponent.h"
#include "PCGContext.h"
#include "PCGData.h"
#include "PCGElement.h"
#include "PCGGraph.h"
#include "PCGGraphExecutionStateInterface.h"
#include "PCGNode.h"
#include "PCGPin.h"
#include "PCGWorldActor.h"
#include "Data/PCGBasePointData.h"
#include "Subsystems/PCGSubsystem.h"
#include "Engine/World.h"
#include "UObject/Package.h"
#include "Engine/StaticMesh.h"
#include "Components/BoxComponent.h"
#include "Misc/FileHelper.h"
#include "Misc/Compression.h"
#include "Misc/Crc.h"
#include "Misc/Paths.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/ScopeLock.h"
#include "HAL/FileManager.h"
#if WITH_EDITOR
#include "Elements/PCGStaticMeshSpawner.h"
#include "Elements/PCGHiGenGridSize.h"
#include "MeshSelectors/PCGMeshSelectorWeighted.h"
#include "UObject/UnrealType.h"
#endif

namespace LyonPrairie
{
static const FName Types[]={TEXT("Herbe1"),TEXT("Herbe2"),TEXT("Fleurs"),TEXT("Arbuste")};
static const FName Cellule(TEXT("Cellule"));
constexpr int32 Cote=250;

static FString Dossier()
{
    return FPaths::Combine(FPaths::ProjectContentDir(),TEXT("Territoire"),TEXT("pcg"));
}

struct FLigne
{
    uint16 Indice;
    uint8 Drapeaux;
    uint8 Teinte;
    uint16 Z[4];
};
static_assert(sizeof(FLigne)==12);

struct FDalle
{
    TArray<FLigne> Sol;
    TArray<int32> Lignes;
    bool Lire(FIntPoint Coin)
    {
        const FString File=FPaths::Combine(Dossier(),FString::Printf(TEXT("V_%d_%d.bgv"),Coin.X,Coin.Y));
        int64 Size=IFileManager::Get().FileSize(*File);
        if(Size<0)return true;
        if(Size<24 || Size>1024*1024)return false;
        TArray<uint8> Bloc;
        if(!FFileHelper::LoadFileToArray(Bloc,*File) || Bloc.Num()!=Size)return false;
        const uint8* Raw=Bloc.GetData();
        if(FMemory::Memcmp(Raw,"BGV1",4)!=0)return false;
        auto U32=[Raw](int32 Offset){uint32 V; FMemory::Memcpy(&V,Raw+Offset,4); return V;};
        if(int32(U32(4))!=Coin.X || int32(U32(8))!=Coin.Y || U32(20)!=uint32(Size-24))return false;
        const uint32 N=U32(12);
        if(N>Cote*Cote)return false;
        if(!N)return true;
        Sol.SetNumUninitialized(int32(N));
        int32 Octets=int32(N)*sizeof(FLigne);
        if(!FCompression::UncompressMemory(NAME_Zlib,Sol.GetData(),Octets,Raw+24,Size-24)
            || FCrc::MemCrc32(Sol.GetData(),Octets)!=U32(16))return false;
        int32 Precedent=-1;
        Lignes.Init(0,Cote+1);
        for(const auto& C:Sol)
        {
            if(C.Indice<=Precedent || C.Indice>=Cote*Cote || !(C.Drapeaux&15))return false;
            Precedent=C.Indice;
            ++Lignes[1+C.Indice/Cote];
        }
        for(int32 I=0;I<Cote;++I)Lignes[I+1]+=Lignes[I];
        return true;
    }
};

// Partage en lecture des dalles entre les tâches PCG. Les E/S se font en dehors du verrou.
// Au plus 12 dalles de 250 m, soit environ 9 Mo si elles sont intégralement enherbées.
using FDallePtr=TSharedPtr<const FDalle,ESPMode::ThreadSafe>;
static FDallePtr Dalle(FIntPoint Coin)
{
    struct FEntree { FDallePtr Valeur; uint64 Acces=0; };
    static TMap<FIntPoint,FEntree> Table;
    static FCriticalSection Verrou;
    static uint64 Tour=0;
    {
        FScopeLock Garde(&Verrou);
        if(auto* A=Table.Find(Coin))
        {
            A->Acces=++Tour;return A->Valeur;
        }
    }
    auto Nouvelle=MakeShared<FDalle,ESPMode::ThreadSafe>();
    if(!Nouvelle->Lire(Coin))
    {
        UE_LOG(LogTemp,Warning,TEXT("LYON_PCG | Dalle invalide %d %d"),Coin.X,Coin.Y);
        Nouvelle->Sol.Reset();
    }
    FScopeLock Garde(&Verrou);
    if(auto* A=Table.Find(Coin))return A->Valeur;
    if(Table.Num()>=12)
    {
        uint64 Age=MAX_uint64;FIntPoint Vieille=Coin;
        for(auto& K:Table)if(K.Value.Acces<Age){Age=K.Value.Acces;Vieille=K.Key;}
        Table.Remove(Vieille);
    }
    FEntree& E=Table.Add(Coin);E.Valeur=Nouvelle;E.Acces=++Tour;
    return E.Valeur;
}

// Générateur spatial stable. L'identité de la cellule PCG n'intervient jamais dans le tirage.
static uint32 Brouiller(uint32 A)
{
    A^=A>>16;A*=0x7feb352du;A^=A>>15;A*=0x846ca68bu;return A^(A>>16);
}
static double Hasard(uint32 A){return double(Brouiller(A)>>8)*(1./16777216.);}
struct FPlante {FTransform Repere;int32 Cle;};
using FSemis=TArray<FPlante>;
static void Placer(FSemis& Out,const FLigne& Sol,int32 X,int32 Y,uint32 Seed,
                   double U,double V,int32 Genre,const FBox& Limites)
{
    if(!(Sol.Drapeaux & (1u<<((V>=.5?2:0)+(U>=.5?1:0)))))return;
    const double CX=100.*(X+U),CY=100.*(Y+V);
    if(CX<Limites.Min.X || CX>=Limites.Max.X || CY<Limites.Min.Y || CY>=Limites.Max.Y)return;
    const double A=Sol.Z[0],B=Sol.Z[1],C=Sol.Z[2],D=Sol.Z[3];
    double DU,DV,Z;
    if(Sol.Drapeaux&16)
    {
        if(U>V){DU=B-A;DV=D-B;}else{DU=D-C;DV=C-A;}
        Z=A+U*DU+V*DV;
    }
    else if(U+V<=1.)
    {
        DU=B-A;DV=C-A;Z=A+U*DU+V*DV;
    }
    else
    {
        DU=D-C;DV=D-B;Z=D+(U-1.)*DU+(V-1.)*DV;
    }
    const double Inclinaison=Genre==3?.25:1.;
    const FVector Normale=FVector(-DU*Inclinaison,-DV*Inclinaison,100.).GetSafeNormal();
    const FQuat Tour=FQuat(FVector::UpVector,Hasard(Seed+124u)*UE_TWO_PI);
    const FQuat Oriente=FQuat::FindBetweenNormals(FVector::UpVector,Normale)*Tour;
    const double Echelle=.78+.37*Hasard(Seed+28u);
    Out.Add({FTransform(Oriente,FVector(CX,CY,Z-16000.-.5),FVector(Genre==0?Echelle*1.2:Echelle,Genre==0?Echelle*1.2:Echelle,Echelle)),int32(Seed&0x7fffffffu)|1});
}
static void Semer(FSemis* Sortie,const FLigne& Sol,int32 X,int32 Y,const FBox& B,const URivesPrairiesSettings& S)
{
    if(bool(Sol.Drapeaux&32)!=S.bArbustes)return;
    const uint32 H=Brouiller(uint32(X)*0xa3d99741u ^ uint32(Y)*0xdf17c3efu ^ uint32(S.Variante));
    const double Q=FMath::Clamp(double(S.Densite),0.,1.);
    const double Vitalite=double(Sol.Teinte)/255.;
    if(S.bArbustes)
    {
        if(Hasard(H)<(.08+.08*Vitalite)*Q)
            Placer(Sortie[3],Sol,X,Y,H,.15+.70*Hasard(H+1),.15+.70*Hasard(H+2),3,B);
        return;
    }
    // Une trame avec décalages et deux champs continus pour casser l'uniformité de la pelouse.
    const double Tache=.5+.24*FMath::Sin(.39*X+.27*Y)+.26*FMath::Sin(.81*Y-.18*X);
    for(uint32 I=0;I<9;++I)
    {
        uint32 G=Brouiller(H+0x46fe75ebu*I);
        if(Hasard(G+3)>(.56+.21*Vitalite+.07*Tache)*Q)continue;
        Placer(Sortie[0],Sol,X,Y,G,((I%3)+.08+.84*Hasard(G+1))/3.,((I/3)+.08+.84*Hasard(G+2))/3.,0,B);
    }
    if(Tache+.36*Vitalite>.90)
    {
        for(uint32 I=0;I<3;++I)
        {
            uint32 G=Brouiller(H+0x89df12au+I);
            if(Hasard(G+3)<Q*(.35+.37*Vitalite))
                Placer(Sortie[1],Sol,X,Y,G,Hasard(G+1),Hasard(G+2),1,B);
        }
    }
    if(Tache<.48 && Hasard(H+51)<.27*Q)
        Placer(Sortie[2],Sol,X,Y,H+113,.05+.90*Hasard(H+70),.05+.90*Hasard(H+71),2,B);
}

class FFloraison final : public IPCGElement
{
public:
    virtual bool IsCacheable(const UPCGSettings*)const override{return false;}
    virtual bool ShouldComputeFullOutputDataCrc(FPCGContext*)const override{return true;}
protected:
    virtual bool ExecuteInternal(FPCGContext* Context)const override
    {
        if(!Context || !Context->ExecutionSource.IsValid())return true;
        const auto* S=Context->GetInputSettings<URivesPrairiesSettings>();
        if(!S)return true;
        const FBox B=Context->ExecutionSource->GetExecutionState().GetBounds();
        if(!B.IsValid)return true;
        // La génération sur la totalité des 58 communes en une seule passe serait prohibitive.
        if(B.GetSize().X>12820. || B.GetSize().Y>12820.)
        {
            UE_LOG(LogTemp,Warning,TEXT("LYON_PCG | Source à partitionner, boîte ignorée %s"),*B.ToString());
            return true;
        }
        const int32 X0=FMath::FloorToInt(B.Min.X/100.);
        const int32 Y0=FMath::FloorToInt(B.Min.Y/100.);
        const int32 X1=FMath::CeilToInt(B.Max.X/100.);
        const int32 Y1=FMath::CeilToInt(B.Max.Y/100.);
        FSemis Points[4];
        for(int32 TY=FMath::FloorToInt(double(Y0)/Cote)*Cote;TY<Y1;TY+=Cote)
        for(int32 TX=FMath::FloorToInt(double(X0)/Cote)*Cote;TX<X1;TX+=Cote)
        {
            FDallePtr D=Dalle(FIntPoint(TX,TY));
            if(!D || D->Sol.IsEmpty())continue;
            int32 I0=D->Lignes[FMath::Max(0,Y0-TY)],I1=D->Lignes[FMath::Min(Cote,Y1-TY)];
            for(int32 I=I0;I<I1;++I)
            {
                const auto& R=D->Sol[I];int32 X=TX+R.Indice%Cote;
                if(X>=X0 && X<X1)Semer(Points,R,X,TY+R.Indice/Cote,B,*S);
            }
        }
        int32 Total=0;
        for(int32 K=S->bArbustes?3:0;K<(S->bArbustes?4:3);++K)
        {
            if(Points[K].IsEmpty())continue;
            UPCGBasePointData* P=FPCGContext::NewPointData_AnyThread(Context);
            P->SetNumPoints(Points[K].Num());
            P->AllocateProperties(EPCGPointNativeProperties::Transform|EPCGPointNativeProperties::Seed);
            auto Reperes=P->GetTransformValueRange();
            auto Graines=P->GetSeedValueRange();
            for(int32 I=0;I<Points[K].Num();++I)
            {
                Reperes[I]=Points[K][I].Repere;
                Graines[I]=Points[K][I].Cle;
            }
            FPCGTaggedData& T=Context->OutputData.TaggedData.Emplace_GetRef();
            T.Pin=Types[K];T.Data=P;
            Total+=Points[K].Num();
        }
        static const bool Trace=FParse::Param(FCommandLine::Get(),TEXT("LyonPCGTrace"));
        if(Trace)UE_LOG(LogTemp,Display,TEXT("LYON_PCG | %s %d,%d a %d,%d = %d points"),S->bArbustes?TEXT("massifs"):TEXT("herbes"),X0,Y0,X1,Y1,Total);
        return true;
    }
};
}

TArray<FPCGPinProperties> URivesPrairiesSettings::InputPinProperties()const
{
    TArray<FPCGPinProperties> Pins;
    if(!bArbustes)Pins.Emplace(LyonPrairie::Cellule,EPCGDataType::Spatial,false);
    return Pins;
}
TArray<FPCGPinProperties> URivesPrairiesSettings::OutputPinProperties()const
{
    TArray<FPCGPinProperties> Pins;
    for(int32 K=bArbustes?3:0;K<(bArbustes?4:3);++K)Pins.Emplace(LyonPrairie::Types[K],EPCGDataType::Point);
    return Pins;
}
FPCGElementPtr URivesPrairiesSettings::CreateElement()const
{
    return MakeShared<LyonPrairie::FFloraison>();
}

#if WITH_EDITOR
namespace LyonPrairie
{
static bool Grille(UObject* Objet,EPCGHiGenGrid Taille)
{
    // Propriétés EditAnywhere du module PCG 5.9. Elles sont protégées en C++.
    auto* Prop=FindFProperty<FEnumProperty>(Objet->GetClass(),TEXT("HiGenGridSize"));
    if(!Prop)return false;
    Prop->GetUnderlyingProperty()->SetIntPropertyValue(Prop->ContainerPtrToValuePtr<void>(Objet),uint64(Taille));
    return true;
}
static bool Reglage(UObject* Objet,FName Nom,bool Valeur)
{
    auto* Prop=FindFProperty<FBoolProperty>(Objet->GetClass(),Nom);
    if(!Prop)return false;
    Prop->SetPropertyValue_InContainer(Objet,Valeur);
    return true;
}
}
#endif

bool URivesPrairiesLibrary::ConstruirePrairie(UPCGGraph* Graphe,const TArray<UStaticMesh*>& Modeles)
{
#if WITH_EDITOR
    if(!Graphe || Modeles.Num()!=4 || Graphe->GetName()!=TEXT("PCG_Bas")
        || Graphe->GetOutermost()->GetName()!=TEXT("/Game/Rives/Botanique/PCG_Bas"))return false;
    for(auto* M:Modeles)if(!M)return false;
    Graphe->Modify();
    if(!LyonPrairie::Reglage(Graphe,TEXT("bUseHierarchicalGeneration"),true)
        || !LyonPrairie::Reglage(Graphe,TEXT("bUse2DGrid"),true)
        || !LyonPrairie::Grille(Graphe,EPCGHiGenGrid::Grid64))return false;
    Graphe->bUseActorComponentlessGeneration=false;
    // Récupérer uniquement ce graphe dédié. Le script demande explicitement la reconstruction.
    TArray<UPCGNode*> Precedents=Graphe->GetNodes();
    if(!Precedents.IsEmpty())Graphe->RemoveNodes(Precedents);
    UPCGSettings* Copie=nullptr;
    auto* Filtre=NewObject<UPCGHiGenGridSizeSettings>();
    if(!LyonPrairie::Reglage(Filtre,TEXT("bShowInputPin"),false)
       || !LyonPrairie::Grille(Filtre,EPCGHiGenGrid::Grid32))return false;
    auto* Grille=Graphe->AddNodeCopy(Filtre,Copie);
    if(!Grille)return false;
    Grille->SetNodePosition(-640,0);
    Grille->NodeTitle=TEXT("Pelouses et fleurs | 32 m");
    auto* A=NewObject<URivesPrairiesSettings>();
    auto* Herbes=Graphe->AddNodeCopy(A,Copie);
    auto* B=NewObject<URivesPrairiesSettings>();
    B->bArbustes=true;
    auto* Massifs=Graphe->AddNodeCopy(B,Copie);
    if(!Herbes || !Massifs)return false;
    Herbes->SetNodePosition(-200,0);Herbes->NodeTitle=TEXT("Gazon | CoSIA et ortho");
    Massifs->SetNodePosition(-200,415);Massifs->NodeTitle=TEXT("Broussaille | 64 m");
    if(!Graphe->AddEdge(Grille,TEXT("Grid Cell Volume"),Herbes,LyonPrairie::Cellule))return false;
    static constexpr int32 Distance[]={2800,5300,4200,12200};
    for(int32 I=0;I<4;++I)
    {
        UPCGStaticMeshSpawnerSettings* Repartiteur=nullptr;
        UPCGNode* N=Graphe->AddNodeOfType(Repartiteur);
        if(!N || !Repartiteur)return false;
        auto* Choix=Cast<UPCGMeshSelectorWeighted>(Repartiteur->MeshSelectorParameters.Get());
        if(!Choix)return false;
        Choix->MeshEntries.Reset();
        auto& Entree=Choix->MeshEntries.AddDefaulted_GetRef();
        Entree.Weight=1;
        auto& D=Entree.Descriptor;
        D.StaticMesh=Modeles[I];
        D.InstanceStartCullDistance=Distance[I]*4/5;
        D.InstanceEndCullDistance=Distance[I];
        D.bCastShadow=(I!=0);
        D.bCastDynamicShadow=(I!=0);
        D.bAffectDistanceFieldLighting=(I==3);
        D.bUseAsOccluder=false;
        D.bGenerateOverlapEvents=false;
        D.bEnableDensityScaling=false;
        D.ComponentTags.Add(TEXT("LyonPrairie"));
        D.ComponentTags.Add(LyonPrairie::Types[I]);
        Repartiteur->bApplyMeshBoundsToPoints=false;
        Repartiteur->bSynchronousLoad=false;
        Repartiteur->bAllowDescriptorChanges=true;
        N->SetNodePosition(300,-160+I*197);
        N->NodeTitle=FName(*FString::Printf(TEXT("%s | %d m"),*LyonPrairie::Types[I].ToString(),Distance[I]/100));
        if(!Graphe->AddEdge(I==3?Massifs:Herbes,LyonPrairie::Types[I],N,PCGPinConstants::DefaultInputLabel))return false;
    }
    if(auto* Entree=Graphe->GetInputNode())Entree->SetNodePosition(-1000,-220);
    if(auto* Sortie=Graphe->GetOutputNode())Sortie->SetNodePosition(780,-220);
    Graphe->PostEditChange();
    Graphe->MarkPackageDirty();
    return Graphe->IsHierarchicalGenerationEnabled() && Graphe->GetDefaultGrid()==EPCGHiGenGrid::Grid64
        && Graphe->Use2DGrid() && Graphe->GetNodes().Num()==7;
#else
    return false;
#endif
}

AActor* Lyon::InstallerPrairies(UWorld* Monde)
{
    if(!Monde || !Monde->IsGameWorld() || FParse::Param(FCommandLine::Get(),TEXT("NoLyonPCG"))
        || FParse::Param(FCommandLine::Get(),TEXT("NullRHI")))return nullptr;
    if(!IFileManager::Get().FileExists(*FPaths::Combine(LyonPrairie::Dossier(),TEXT("territoire.json"))))return nullptr;
    auto* Systeme=UPCGSubsystem::GetInstance(Monde);
    if(!Systeme)return nullptr;
    auto* Graphe=LoadObject<UPCGGraph>(nullptr,TEXT("/Game/Rives/Botanique/PCG_Bas.PCG_Bas"));
    if(!Graphe || !Graphe->IsHierarchicalGenerationEnabled())return nullptr;
    if(!Systeme->FindPCGWorldActor())
    {
        FActorSpawnParameters Options;
        Options.OverrideLevel=Monde->PersistentLevel;
        Options.ObjectFlags=RF_Transient;
        if(!Monde->SpawnActor<APCGWorldActor>(Options))return nullptr;
    }
    FActorSpawnParameters Options;
    Options.ObjectFlags=RF_Transient;
    AActor* Support=Monde->SpawnActor<AActor>(Options);
    if(!Support)return nullptr;
    auto* Zone=NewObject<UBoxComponent>(Support,TEXT("EmpriseLyon"),RF_Transient);
    Support->SetRootComponent(Zone);
    Zone->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Zone->SetGenerateOverlapEvents(false);
    Zone->SetCanEverAffectNavigation(false);
    Zone->InitBoxExtent(FVector(1500000.,2200000.,32000.));
    Zone->SetWorldLocation(FVector(300000.,100000.,23000.));
    Zone->SetMobility(EComponentMobility::Static);
    Zone->RegisterComponent();
    auto* PCG=NewObject<UPCGComponent>(Support,TEXT("PrairiesLyon"),RF_Transient);
    PCG->GenerationTrigger=EPCGComponentGenerationTrigger::GenerateAtRuntime;
    PCG->bIsComponentPartitioned=true;
    PCG->SetGraphLocal(Graphe);
    PCG->RegisterComponent();
    UE_LOG(LogTemp,Display,TEXT("LYON_PCG | Graphe actif, grille %u cm, partition %d, bornes %s"),
        Graphe->GetDefaultGridSize(),int32(PCG->IsPartitioned()),*PCG->GetGridBounds().ToString());
    return Support;
}
void Lyon::RetirerPrairies(AActor* Support)
{
    if(IsValid(Support))Support->Destroy();
}
