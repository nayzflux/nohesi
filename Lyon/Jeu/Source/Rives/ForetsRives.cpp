#include "ForetsRives.h"
#include "FichierRives.h"
#include "FoliageInstancedStaticMeshComponent.h"
#include "GameFramework/Actor.h"
#include "Misc/FileHelper.h"
namespace Lyon
{
bool FForets::Ouvrir(AActor* Owner,double Rayon)
{
    if(FParse::Param(FCommandLine::Get(),TEXT("NoLyonForets")))return false;
    auto Index=Document(TEXT("forets"));
    if(!Index || Index->GetStringField(TEXT("format"))!=TEXT("ARB1"))return false;
    Support=Owner;
    Distance=FMath::Clamp(Rayon*960.,440.,1750.);
    for(const auto& V:Index->GetArrayField(TEXT("modeles")))
    {
        FString Asset=V->AsString();
        if(!Asset.StartsWith(TEXT("/Game/Rives/Botanique/")))return false;
        UStaticMesh* Mesh=LoadObject<UStaticMesh>(nullptr,*(Asset+TEXT(".")+FPaths::GetCleanFilename(Asset)));
        if(!Mesh){Modeles.Reset();return false;}
        Modeles.Emplace(Mesh);
    }
    for(const auto& V:Index->GetArrayField(TEXT("lots")))
    {
        auto O=V->AsObject();
        auto& M=Mailles.AddDefaulted_GetRef();
        const auto& B=O->GetArrayField(TEXT("b"));
        M.Box=FBox(Triplet(B),Triplet(B,3));
        M.Fichier=O->GetStringField(TEXT("f"));
        M.Nombre=O->GetIntegerField(TEXT("n"));
    }
    UE_LOG(LogTemp,Display,TEXT("LYON | Foliage %d mailles, %d variantes, %d arbres"),Mailles.Num(),Modeles.Num(),Index->GetIntegerField(TEXT("total")));
    return !Mailles.IsEmpty();
}
void FForets::Selection(FVector Position,bool Visible)
{
    File.Reset();Debut=0;
    for(int32 I=0;I<Mailles.Num();++I)
    {
        auto& M=Mailles[I];
        bool Actif=!M.Composants.IsEmpty();
        if(Visible && M.Box.ComputeSquaredDistanceToPoint(Position)<=FMath::Square(Distance+(Actif?172.:94.)))
        {
            if(!Actif)File.Add(I);
        }
        else if(Actif)
        {
            for(auto& C:M.Composants)if(C.IsValid())C->DestroyComponent();
            Nombre-=M.Nombre;
            M.Composants.Reset();
        }
    }
    File.Sort([&](int32 A,int32 B){return Mailles[A].Box.ComputeSquaredDistanceToPoint(Position)<Mailles[B].Box.ComputeSquaredDistanceToPoint(Position);});
}
bool FForets::Ajouter(FMaille& M)
{
    struct FPlant {float X,Y,Z,SX,SY,SZ,Yaw;uint16 Type,Rayon;};
    static_assert(sizeof(FPlant)==32);
    TArray<uint8> Bloc;
    if(M.Nombre<=0 || M.Nombre>100000 || !M.Fichier.StartsWith(TEXT("forets/")) || M.Fichier.Contains(TEXT(".."))
        || !FFileHelper::LoadFileToArray(Bloc,*Chemin(M.Fichier)) || Bloc.Num()!=8+32*M.Nombre || FMemory::Memcmp(Bloc.GetData(),"ARB1",4))return false;
    const auto* Plant=reinterpret_cast<const FPlant*>(Bloc.GetData()+8);
    FVector Centre=M.Box.GetCenter();
    TArray<TArray<FTransform>> Groupes;
    Groupes.SetNum(Modeles.Num());
    for(int32 I=0;I<M.Nombre;++I)
    {
        const auto& P=Plant[I];
        if(!Groupes.IsValidIndex(P.Type))return false;
        Groupes[P.Type].Emplace(FRotator(0.,P.Yaw,0.),(FVector(P.X,P.Y,P.Z)-Centre)*100.,FVector(P.SX,P.SY,P.SZ));
    }
    for(int32 I=0;I<Groupes.Num();++I)
    {
        if(Groupes[I].IsEmpty())continue;
        auto* C=NewObject<UFoliageInstancedStaticMeshComponent>(Support,NAME_None,RF_Transient);
        C->SetupAttachment(Support->GetRootComponent());
        C->SetMobility(EComponentMobility::Static);
        C->SetRelativeLocation(Centre*100.);
        C->SetCanEverAffectNavigation(false);
        C->SetGenerateOverlapEvents(false);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetStaticMesh(Modeles[I].Get());
        C->SetCullDistances(int32(Distance*86),int32(Distance*100));
        C->bAutoRebuildTreeOnInstanceChanges=false;
        C->AddInstances(Groupes[I],false,false,false);
        C->bAutoRebuildTreeOnInstanceChanges=true;
        C->RegisterComponent();
        C->BuildTreeIfOutdated(true,false);
        M.Composants.Add(C);
    }
    Nombre+=M.Nombre;
    return true;
}
void FForets::Avancer()
{
    if(Debut<File.Num() && !Ajouter(Mailles[File[Debut++]]))++Erreurs;
}
}
