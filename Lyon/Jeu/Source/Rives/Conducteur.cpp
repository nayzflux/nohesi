#include "Conducteur.h"
#include "Camera/CameraComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "PaysageSonore.h"
#include "MondeRives.h"
#include "IImageWrapperModule.h"

AConducteur::AConducteur()
{
    auto* Base=CreateDefaultSubobject<USceneComponent>(TEXT("Chassis"));
    RootComponent=Base;
    Caisse=CreateDefaultSubobject<USceneComponent>(TEXT("Caisse"));
    Caisse->SetupAttachment(Base);
    Camera=CreateDefaultSubobject<UCameraComponent>(TEXT("PointDeVue"));
    Camera->SetupAttachment(Base);
    Camera->SetAbsolute(true,true,false);
    Camera->bConstrainAspectRatio=false;
    Ambiance=CreateDefaultSubobject<UPaysageSonore>(TEXT("Son"));
    PrimaryActorTick.bCanEverTick=false;
}
FRotator AConducteur::RotationCaisse()const{return Caisse->GetRelativeRotation();}
void AConducteur::Monter(Lyon::FMonde& Ville)
{
    if(FParse::Param(FCommandLine::Get(),TEXT("nullrhi")))return;
    PrisesRetro.SetNum(3);ImagesRetro.SetNum(3);Miroirs.SetNum(3);
    TArray<Lyon::FLot> Lots;
    Lyon::Catalogue(TEXT("auto"),Lots);
    auto Docs=Lyon::Document(TEXT("berline"));
    if(!Docs)return;
    const auto& Pivots=Docs->GetObjectField(TEXT("pivots"));
    AxeDirection=Lyon::Modele(Lyon::Triplet(Docs->GetArrayField(TEXT("steering_axis")))).GetSafeNormal();
    AxeAiguille=Lyon::Modele(Lyon::Triplet(Docs->GetArrayField(TEXT("needle_axis")))).GetSafeNormal();
    auto& Images=FModuleManager::LoadModuleChecked<IImageWrapperModule>(TEXT("ImageWrapper"));
    for(auto& L:Lots)
    {
        const Lyon::FValeurs* V=nullptr;
        FVector Pivot=FVector::ZeroVector;
        if(Pivots->TryGetArrayField(L.Groupe,V))Pivot=Lyon::Modele(Lyon::Triplet(*V));
        auto& Noeud=Organes.FindOrAdd(L.Groupe);
        if(!Noeud)
        {
            Noeud=NewObject<USceneComponent>(this);
            const bool Train=L.Groupe.StartsWith(TEXT("wheel"))||L.Groupe.StartsWith(TEXT("brake"));
            Noeud->SetupAttachment(Train?GetRootComponent():Caisse.Get());
            Noeud->SetMobility(EComponentMobility::Movable);
            Noeud->SetRelativeLocation(Pivot*100.);
            Noeud->RegisterComponent();
        }
        Lyon::FPaquet Paquet;
        if(Paquet.Lire(L.Fichier,&Images))
        {
            if(L.Matiere==TEXT("chrome") && (L.Groupe==TEXT("body") || L.Groupe==TEXT("cabin")))ConstruireMiroirs(Paquet,L,Noeud);
            Ville.Palette.Installer(this,L,Paquet,Noeud,true,Pivot);
        }
        else UE_LOG(LogTemp,Error,TEXT("LYON | Véhicule %s manquant"),*L.Fichier);
    }
    UE_LOG(LogTemp,Display,TEXT("LYON | Berline %d groupes, %d éléments"),Organes.Num(),Lots.Num());
}
void AConducteur::Allumer(bool Nuit)
{
    if(Nuit && Phares.IsEmpty())
    {
        for(int32 Sens:{-1,1})
        {
            auto* L=NewObject<USpotLightComponent>(this,NAME_None,RF_Transient);
            L->SetupAttachment(Caisse);
            L->SetMobility(EComponentMobility::Movable);
            L->SetRelativeLocation(FVector(243.,Sens*68.,67.));
            L->SetRelativeRotation(FRotator(-3.1,Sens*6.,0.));
            L->SetIntensityUnits(ELightUnits::Candelas);
            L->SetIntensity(4400.f);
            L->SetLightColor(FLinearColor(1.f,.947f,.886f));
            L->SetInnerConeAngle(6.f);L->SetOuterConeAngle(23.f);
            L->SetAttenuationRadius(7800.f);L->SetSourceRadius(7.f);
            L->SetCastShadows(false);
            L->RegisterComponent();
            Phares.Add(L);
        }
    }
    for(auto& L:Phares)if(L->IsVisible()!=Nuit)L->SetVisibility(Nuit);
}
void AConducteur::Actualiser(const Lyon::FConduite& S,double Hauteur,double Pente,double Devers,int32 Vue)
{
    SetActorLocationAndRotation(FVector(S.X,S.Y,Hauteur+.006)*100.,FRotator(FMath::RadiansToDegrees(Pente),FMath::RadiansToDegrees(S.Cap),FMath::RadiansToDegrees(Devers)));
    const double Butee=FMath::Min(1.,.034/FMath::Max(.0001,1.80*FMath::Abs(S.Tangage)+1.15*FMath::Abs(S.Roulis)));
    Caisse->SetRelativeRotation(FRotator(FMath::RadiansToDegrees(S.Tangage*Butee),0,FMath::RadiansToDegrees(S.Roulis*Butee)));
    for(auto& [Groupe,C]:Organes)
    {
        if(Groupe.StartsWith(TEXT("wheel")) || Groupe.StartsWith(TEXT("brake")))
        {
            bool Avant=Groupe.EndsWith(TEXT("FL")) || Groupe.EndsWith(TEXT("FR"));
            bool Droite=Groupe.EndsWith(TEXT("FR")) || Groupe.EndsWith(TEXT("RR"));
            double Angle=Avant?FMath::Atan2(2.85*FMath::Tan(S.Angle),2.85-(Droite?.81:-.81)*FMath::Tan(S.Angle)):0.;
            double Roue=Groupe.StartsWith(TEXT("wheel"))?S.Roue:0.;
            C->SetRelativeRotation(FQuat(FVector::UpVector,Angle)*FQuat(FVector::RightVector,Roue));
        }
        else if(Groupe==TEXT("glazing"))C->SetVisibility(Vue!=1,true);
        else if(Groupe==TEXT("steering"))C->SetRelativeRotation(FQuat(AxeDirection,-S.Angle*13.4));
        else if(Groupe.StartsWith(TEXT("needle")))
        {
            double Fraction=Groupe==TEXT("needleSpeed")?FMath::Abs(S.Vitesse)*3.6/260.:S.Rpm/8000.;
            C->SetRelativeRotation(FQuat(AxeAiguille,-FMath::DegreesToRadians(260.)*FMath::Clamp(Fraction,0.,1.)));
        }
    }
}
