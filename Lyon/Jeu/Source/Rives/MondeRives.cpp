#include "MondeRives.h"
#include "Async/Async.h"
#include "Engine/World.h"
#include "Components/StaticMeshComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Camera/CameraComponent.h"
#include "IImageWrapperModule.h"
#include "GameFramework/Actor.h"

namespace Lyon
{
template<typename T> static T* InstallerCiel(AActor* Owner)
{
    T* C=NewObject<T>(Owner);
    C->SetupAttachment(Owner->GetRootComponent());
    C->SetMobility(EComponentMobility::Movable);
    C->RegisterComponent();
    return C;
}
void FMonde::Ouvrir(UWorld* W)
{
    SansImage=FParse::Param(FCommandLine::Get(),TEXT("nullrhi"));
    FParse::Value(FCommandLine::Get(),TEXT("-LyonDistance="),Rayon);
    Rayon=FMath::Clamp(Rayon,.25,3.);
    FParse::Value(FCommandLine::Get(),TEXT("-LyonCellules="),PasSections);
    if(SansImage || FParse::Param(FCommandLine::Get(),TEXT("LyonNatif")) || PasSections<25.)PasSections=0.;
    Monde=W->SpawnActor<AActor>();
    Repere=NewObject<USceneComponent>(Monde);
    Repere->SetMobility(EComponentMobility::Static);
    Monde->SetRootComponent(Repere);
    Repere->RegisterComponent();
    if(!SansImage)
    {
        Palette.LireCatalogue();
        Images=&FModuleManager::LoadModuleChecked<IImageWrapperModule>(TEXT("ImageWrapper"));
        Soleil=InstallerCiel<UDirectionalLightComponent>(Monde);
        Soleil->SetAtmosphereSunLight(true);
        Soleil->SetLightSourceAngle(1.05f);
        Soleil->SetDynamicShadowDistanceMovableLight(160000.f);
        InstallerCiel<USkyAtmosphereComponent>(Monde);
        Lumiere=InstallerCiel<USkyLightComponent>(Monde);
        Lumiere->SetRealTimeCapture(true);
        Lumiere->SetLowerHemisphereColor(FLinearColor(.07f,.076f,.088f));
        Brume=InstallerCiel<UExponentialHeightFogComponent>(Monde);
        Brume->SetStartDistance(4500.f);
        Brume->SetFogHeightFalloff(.10f);
        Eclairer(0);
    }
    const bool AvecForets=!SansImage && Forets.Ouvrir(Monde,Rayon);
    if(!AvecForets && !SansImage)for(const auto& P:Liste(TEXT("plantations")))
    {
        auto O=P->AsObject();
        FVector Pos=Position(O->GetNumberField(TEXT("e")),O->GetNumberField(TEXT("n")),O->GetNumberField(TEXT("h")));
        FString Id=O->GetStringField(TEXT("id"));
        auto Scale=Triplet(O->GetArrayField(TEXT("scale")));
        FRotator Rotation(0.,-O->GetNumberField(TEXT("yaw")),0.);
        Plantation.FindOrAdd(Id).Emplace(Rotation,Pos*100.,Scale);
    }
    TArray<FLot> Lots;
    for(const TCHAR* C:{TEXT("pont"),TEXT("rhone"),TEXT("voirie"),TEXT("hotel"),TEXT("facades"),TEXT("mobilier"),TEXT("terrain"),TEXT("bati"),TEXT("axes"),TEXT("tolyon"),TEXT("ajouts"),TEXT("eaux"),TEXT("mutualite"),TEXT("courmont"),TEXT("arbres"),TEXT("photo")})
        Catalogue(C,Lots);
    if(!SansImage)Catalogue(TEXT("horizon"),Lots);
    // Un toit et ses murs partagent le même seuil de chargement, même si leurs
    // emprises diffèrent. Donner plus de portée aux tours qui dépassent la ligne des toits.
    TMap<FString,FBox> Emprises;
    auto Ilot=[](const FLot& Lot)->FString
    {
        if(Lot.Couche!=TEXT("bati") && Lot.Couche!=TEXT("ajouts") && Lot.Couche!=TEXT("tolyon"))return {};
        int32 Fin;
        return Lot.Fichier.FindLastChar(TEXT('_'),Fin)?Lot.Fichier.Left(Fin):FString();
    };
    for(const auto& L:Lots)
    {
        const auto Cle=Ilot(L);
        if(!Cle.IsEmpty())Emprises.FindOrAdd(Cle,FBox(ForceInit))+=L.Limites;
    }
    for(auto& L:Lots)
    {
        if(SansImage && !FSol::Necessaire(L))continue;
        if(const auto* B=Emprises.Find(Ilot(L)))
        {
            L.Limites=*B;
            if(B->GetSize().Z>70.)L.Portee=FMath::Max(3050.,L.Portee);
        }
        if(L.Couche==TEXT("arbres"))
        {
            if(!Plantation.Contains(L.Modele))continue;
            L.Limites=FBox(FVector(-680,-600,-15),FVector(680,390,150));
        }
        if(!L.Portee)
        {
            if(L.Couche==TEXT("terrain"))L.Portee=1550;
            else if(L.Couche==TEXT("bati"))L.Portee=1500;
            else if(L.Couche==TEXT("axes"))L.Portee=810;
            else if(L.Couche==TEXT("arbres") || L.Couche==TEXT("mobilier"))L.Portee=680;
            else if(L.Couche==TEXT("photo"))L.Portee=1400;
            else L.Portee=1650;
        }
        FCase& A=Cases.AddDefaulted_GetRef();A.Info=MoveTemp(L);
    }
    // Les toits, les façades et leurs substituts doivent changer ensemble.
    TMap<FString,int32> Groupes,ParSource;
    for(int32 I=0;I<Cases.Num();++I)
    {
        auto& A=Cases[I];
        if(A.Info.Couche!=TEXT("horizon"))continue;
        int32& K=Groupes.FindOrAdd(A.Info.Groupe,INDEX_NONE);
        if(K==INDEX_NONE)K=Quartiers.AddDefaulted();
        auto& Q=Quartiers[K];
        A.Quartier=K;
        A.Niveau=A.Info.Modele==TEXT("2")?2:1;
        Q.Lots[A.Niveau].Add(I);
        Q.Terrain=A.Info.Matiere==TEXT("terrain");
        Q.Emprise+=A.Info.Limites;
        for(const auto& F:A.Info.SourcesLOD)ParSource.Add(F,K);
        A.Info.SourcesLOD.Empty();
    }
    for(int32 I=0;I<Cases.Num();++I)
    {
        auto& A=Cases[I];
        if(const auto* K=ParSource.Find(A.Info.Fichier))
        {
            A.Quartier=*K;
            Quartiers[*K].Lots[0].Add(I);
        }
        // Garder les silhouettes particulières qui n'existent pas dans le bâti courant.
        if(!SansImage && (A.Info.Couche==TEXT("tolyon") || A.Info.Couche==TEXT("hotel")))
            A.Info.Portee=FMath::Max(A.Info.Portee,5200./Rayon);
    }
    TMap<FString,int32> Index;
    for(int32 I=0;I<Cases.Num();++I)
        if(!Cases[I].Info.IdentitePhoto.IsEmpty())Index.Add(Cases[I].Info.IdentitePhoto,I);
    for(const auto& Cle:Index)
    {
        const auto& L=Cases[Cle.Value].Info;
        if(auto* Pere=Index.Find(L.ParentPhoto))Descendance.FindOrAdd(*Pere).Add(Cle.Value);
        else if(L.NiveauPhoto==4)Racines.Add(Cle.Value);
    }
    UE_LOG(LogTemp,Display,TEXT("LYON | Territoire %d sections, %d espèces et variantes"),Cases.Num(),Plantation.Num());
}
void FMonde::Fermer()
{
    for(int32 I:EnCours)Cases[I].Chargement.Wait();
    Cases.Reset();EnCours.Reset();Sols.Reset();Active.Reset();
}
void FMonde::Eclairer(int32 Option)
{
    Jour=Option;
    Nuit=Option==2?1.f:0.f;
    Eau=Option==3?.88f:0.f;
    Palette.Ambiance(Eau,Nuit);
    if(!Soleil)return;
    // Le pont conserve ses consoles inclinées. Ailleurs, les optiques donnent le centre de chaque foyer.
    if(Nuit && Lanternes.IsEmpty())
    {
        for(const TCHAR* Secteur:{TEXT("lampes"),TEXT("eclairage-mobilier"),TEXT("eclairage-rhone"),TEXT("eclairage-hotel")})
        for(const auto& Ligne:Liste(Secteur))
        {
            const auto O=Ligne->AsObject();
            const auto Source=Triplet(O->GetArrayField(TEXT("source")));
            const bool Pont=O->HasField(TEXT("pied"));
            const auto Pied=Pont?Triplet(O->GetArrayField(TEXT("pied"))):Source-FVector(0,0,6.);
            const float Cd=Pont?1160.f:float(O->GetNumberField(TEXT("cd")));
            const float Portee=Pont?2100.f:float(O->GetNumberField(TEXT("portee"))*100.);
            auto* Lampe=NewObject<USpotLightComponent>(Monde);
            Lampe->SetupAttachment(Repere);
            Lampe->SetMobility(EComponentMobility::Movable);
            Lampe->SetRelativeLocation(Position(Source.X,Source.Y,Source.Z-.048)*100.);
            Lampe->SetRelativeRotation(Modele(FVector(Source.X-Pied.X,Source.Y-Pied.Y,Pied.Z-Source.Z)).Rotation());
            Lampe->SetIntensityUnits(ELightUnits::Candelas);
            Lampe->SetIntensity(Cd);
            Lampe->SetLightColor(FLinearColor(1.f,.71f,.46f));
            Lampe->SetInnerConeAngle(27.f);Lampe->SetOuterConeAngle(Pont?72.f:74.f);
            Lampe->SetAttenuationRadius(Portee);Lampe->SetSourceRadius(14.f);
            Lampe->SetCastShadows(false);
            Lampe->RegisterComponent();
            Lanternes.Add(Lampe);
        }
        UE_LOG(LogTemp,Display,TEXT("LYON_ECLAIRAGE | %d foyers nocturnes"),Lanternes.Num());
    }
    for(auto* Lampe:Lanternes)Lampe->SetVisibility(Nuit>0 && !Temoins);
    const bool Bas=Option==1;
    const bool Gris=Option==3;
    Soleil->SetWorldRotation(FRotator(Nuit? -9.:(Bas?-10.5:-42.),Bas?3.:-47.,0.));
    Soleil->SetIntensity(Nuit?3.55f:(Gris?3600.f:(Bas?18000.f:68000.f)));
    Soleil->SetLightColor(Nuit?FLinearColor(.50f,.66f,1.f):Bas?FLinearColor(1.f,.65f,.43f):FLinearColor(1.f,.956f,.89f));
    Soleil->SetLightSourceAngle(Gris?9.f:1.f);
    Lumiere->SetIntensity(Gris?2.45f:Nuit?2.f:1.4f);
    // L'éclairement vient de changer de plusieurs ordres de grandeur.
    Lumiere->MarkRenderStateDirty();
    Brume->SetFogDensity(Gris?.026f:(Bas?.009f:.0052f));
    Brume->SetFogInscatteringColor(Nuit?FLinearColor(.005f,.009f,.018f):FLinearColor(.5f,.64f,.85f));
}
void FMonde::ReglerCamera(UCameraComponent* Camera)const
{
    auto& PP=Camera->PostProcessSettings;
    PP.bOverride_AutoExposureMinBrightness=true;
    PP.bOverride_AutoExposureMaxBrightness=true;
    PP.bOverride_AutoExposureBias=true;
    PP.AutoExposureMinBrightness=Jour==2?1.f:Jour==1?10.f:(Jour==3?9.5f:12.9f);
    PP.AutoExposureMaxBrightness=Jour==2?4.f:Jour==1?14.1f:(Jour==3?13.5f:15.6f);
    PP.AutoExposureBias=.12f;
    PP.bOverride_BloomIntensity=true;PP.BloomIntensity=.26f;
    PP.bOverride_VignetteIntensity=true;PP.VignetteIntensity=.24f;
    PP.bOverride_MotionBlurAmount=true;PP.MotionBlurAmount=0.f;
}
void FMonde::Photo()
{
    if(Racines.IsEmpty())return;
    Temoins=!Temoins;Revoir=true;
    for(auto* Lampe:Lanternes)Lampe->SetVisibility(Nuit>0 && !Temoins);
}
void FMonde::Descendre(int32 I)
{
    const auto& L=Cases[I].Info;
    const double D=FMath::Sqrt(L.Limites.ComputeSquaredDistanceToPoint(Centre));
    if(D>FMath::Max(875.,2000.*Rayon))return;
    static constexpr double Distances[]={0,0,0,0,2300,2100,1400,800,400,206,102,40,0};
    const int32 Niveau=FMath::Clamp(L.NiveauPhoto,4,12);
    if(auto* Enfants=Descendance.Find(I); Enfants && Enfants->Num()==L.NbEnfants && D<Distances[Niveau])
    {
        for(int32 K:*Enfants)Descendre(K);
    }
    else VuesPhotos.Add(I);
}
void FMonde::Retirer(int32 I)
{
    FCase& A=Cases[I];
    if(!A.Actif)return;
    for(auto& C:A.Composants)if(C.IsValid())C->DestroyComponent();
    A.Composants.Reset(); A.Actif=false; A.Sol.Reset();
    Sols.Remove(I); Active.Remove(I);Triangles-=A.Info.Triangles;
}
void FMonde::Basculer(FQuartierLOD& Q)
{
    if(Q.Affiche==Q.Voulu)return;
    if(Q.Voulu>=0)
    {
        for(int32 I:Q.Lots[Q.Voulu])if(!Cases[I].Actif)return;
        for(int32 I:Q.Lots[Q.Voulu])
            for(auto& C:Cases[I].Composants)if(C.IsValid())C->SetVisibility(true);
    }
    if(Q.Affiche>=0)for(int32 I:Q.Lots[Q.Affiche])Retirer(I);
    Q.Affiche=Q.Voulu;
}
void FMonde::Selection(FVector PositionLocale)
{
    Centre=PositionLocale;
    Forets.Selection(Centre,!Temoins);
    Revoir=false;
    File.Reset();Curseur=0;VuesPhotos.Reset();
    if(Temoins)for(int32 Id:Racines)Descendre(Id);
    for(auto& Q:Quartiers)
    {
        const double D=FMath::Sqrt(Q.Emprise.ComputeSquaredDistanceToPoint(Centre));
        const double Proche=FMath::Max(600.,Rayon*1500.)+(Q.Affiche==0?130.:0.);
        const double Milieu=(Q.Terrain?3000.:3200.)+(Q.Affiche==1?220.:0.);
        const double Loin=(Q.Terrain?12500.:7600.)+(Q.Affiche>=0?300.:0.);
        Q.Voulu=Temoins || D>Loin ? -1 : D<Proche && Q.Lots[0].Num()?0:
            D<Milieu || Q.Lots[2].IsEmpty()?1:2;
        Basculer(Q);
    }
    for(int32 I=0;I<Cases.Num();++I)
    {
        auto& A=Cases[I];
        bool Photo=A.Info.Couche==TEXT("photo");
        bool Visible=Photo?(Temoins && VuesPhotos.Contains(I)):!Temoins;
        double D=FMath::Sqrt(A.Info.Limites.ComputeSquaredDistanceToPoint(Centre));
        A.Distance=D;
        if(A.Quartier>=0)
        {
            auto& Q=Quartiers[A.Quartier];
            if(A.Niveau!=Q.Voulu)
            {
                if(A.Niveau!=Q.Affiche)Retirer(I);
                continue;
            }
        }
        else if(!Visible || (!Photo && D>Rayon*A.Info.Portee*(A.Actif?1.12:1.)))
        {
            if(A.Actif) Retirer(I);
            continue;
        }
        if(!A.Actif && !A.Echec && !A.Chargement.IsValid())File.Add(I);
    }
    File.Sort([&](int32 A,int32 B){
        auto Score=[](const FCase& X){return X.Distance+(X.Info.Role==TEXT("road")?-200.:0.)+(X.Info.Couche==TEXT("arbres")?80.:0.);};
        return Score(Cases[A])<Score(Cases[B]);
    });
}
void FMonde::Demander(int32 I)
{
    auto& A=Cases[I]; EnCours.Add(I);
    int32 Taille=A.Info.Couche==TEXT("terrain") && A.Distance>600?512:4096;
    if(A.Info.Couche==TEXT("photo"))
        Taille=A.Distance<34.?1536:A.Distance<97.?1024:A.Distance<269.?512:256;
    auto* Backend=Images;
    const auto& L0=A.Info;
    const bool Decouper=PasSections>0 && L0.Couche!=TEXT("horizon") && L0.Couche!=TEXT("terrain") && L0.Couche!=TEXT("photo") &&
        L0.Couche!=TEXT("arbres") && L0.Matiere!=TEXT("water") && L0.Limites.GetSize().GetMax()>PasSections*1.72;
    const double Pas=Decouper?PasSections:0.;
    A.Chargement=Async(EAsyncExecution::ThreadPool,[L=A.Info,Backend,Taille,Pas]()
    {
        TSharedPtr<FLivraison> P=MakeShared<FLivraison>();
        P->OK=P->Mesh.Lire(L.Fichier,Backend,Taille);
        if(P->OK && FSol::Necessaire(L))
        {
            P->Collision=MakeUnique<FSol>();
            P->Collision->Construire(L,P->Mesh);
        }
        if(P->OK && Pas>0. && P->Mesh.Mips.IsEmpty())P->Mesh.Fractionner(Pas,P->Sections);
        return P;
    });
}
void FMonde::Reception(int32 I,TSharedPtr<FLivraison> Lot)
{
    auto& A=Cases[I];
    if(A.Info.Couche==TEXT("photo"))
    {
        if(!Temoins || !VuesPhotos.Contains(I))return;
    }
    else if(A.Quartier>=0)
    {
        if(Quartiers[A.Quartier].Voulu!=A.Niveau)return;
    }
    else if(Temoins || A.Distance>A.Info.Portee*Rayon*1.12)return;
    if(Lot->OK && !SansImage)
    {
        auto* Transforms=A.Info.Couche==TEXT("arbres")?Plantation.Find(A.Info.Modele):nullptr;
        auto Ajouter=[&](const FPaquet& P)
        {
            auto* C=Palette.Installer(Monde,A.Info,P,Repere,false,FVector::ZeroVector,Transforms);
            if(C)A.Composants.Emplace(C);
            else Lot->OK=false;
        };
        if(Lot->Sections.IsEmpty())Ajouter(Lot->Mesh);
        else for(const FPaquet& P:Lot->Sections)Ajouter(P);
        if(!Lot->OK)
        {
            for(auto& C:A.Composants)if(C.IsValid())C->DestroyComponent();
            A.Composants.Reset();
        }
    }
    if(!Lot->OK)
    {
        ++Erreurs;A.Echec=true;
        UE_LOG(LogTemp,Error,TEXT("LYON | Lecture impossible %s"),*A.Info.Fichier);
        return;
    }
    A.Actif=true;Active.Add(I);Triangles+=A.Info.Triangles;
    if(Lot->Collision){A.Sol=MoveTemp(Lot->Collision);Sols.Add(I);}
    if(A.Quartier>=0)
    {
        auto& Q=Quartiers[A.Quartier];
        if(Q.Affiche>=0 && Q.Affiche!=A.Niveau)
            for(auto& C:A.Composants)if(C.IsValid())C->SetVisibility(false);
        Basculer(Q);
    }
}
void FMonde::Charger(FVector P,double Secondes)
{
    Horloge+=Secondes;
    if(Revoir || FVector::DistSquared(Centre,P)>FMath::Square(Temoins?38.:90.))Selection(P);
    Forets.Avancer();
    const double Fin=FPlatformTime::Seconds()+(Sols.IsEmpty()?.04:.008);
    for(int32 I=EnCours.Num()-1;I>=0;--I)
    {
        int32 Index=EnCours[I];
        auto& Travail=Cases[Index].Chargement;
        if(!Travail.IsReady())continue;
        auto Lot=Travail.Get();
        Travail=TFuture<TSharedPtr<FLivraison>>();
        EnCours.RemoveAtSwap(I);
        Reception(Index,Lot);
        if(FPlatformTime::Seconds()>Fin)break;
    }
    while(Curseur<File.Num() && EnCours.Num()<12)Demander(File[Curseur++]);
}
FAppui FMonde::Sol(double X,double Y,double Estimation)const
{
    FAppui Appui;
    for(int32 I:Sols)Cases[I].Sol->Altitude(X,Y,Estimation,Appui);
    return Appui;
}
FFrappe FMonde::Contact(FVector2D P,double Hauteur,double RayonAuto)const
{
    FFrappe Collision;
    for(int32 I:Sols)Cases[I].Sol->Paroi(P,Hauteur,RayonAuto,Collision);
    return Collision;
}
}
