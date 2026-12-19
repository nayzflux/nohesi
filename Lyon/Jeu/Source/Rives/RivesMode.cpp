#include "RivesMode.h"
#include "Conducteur.h"
#include "TableauRives.h"
#include "MondeRives.h"
#include "PaysageSonore.h"
#include "PrairiesRives.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/World.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"
#include "InputCoreTypes.h"
#include "Serialization/JsonSerializer.h"
#include "Misc/FileHelper.h"
#if WITH_EDITOR
#include "AssetCompilingManager.h"
#include "ShaderCompiler.h"
#endif

ARivesMode::ARivesMode()
{
    PrimaryActorTick.bCanEverTick=true;
    PrimaryActorTick.TickGroup=TG_PostPhysics;
    DefaultPawnClass=AConducteur::StaticClass();
    HUDClass=ATableauRives::StaticClass();
}
void ARivesMode::BeginPlay()
{
    Super::BeginPlay();
    TempsReel=FPlatformTime::Seconds();
    const TCHAR* Args=FCommandLine::Get();
    Test=FParse::Param(Args,TEXT("LyonTest"));
    Chauffe=FParse::Param(Args,TEXT("LyonWarm"));
    Capture=FParse::Param(Args,TEXT("LyonCapture"));
#if !UE_BUILD_SHIPPING
    Verification=FParse::Param(Args,TEXT("LyonCommandes")) && !Capture && !Chauffe && !Test && FApp::IsUnattended();
#endif
    Interface=!Capture || FParse::Param(Args,TEXT("LyonHUD"));
    Auto=FParse::Param(Args,TEXT("LyonAuto"));
    FParse::Value(Args,TEXT("-LyonVue="),Vue);
    FParse::Value(Args,TEXT("-LyonFrames="),DureeCapture);
    FParse::Value(Args,TEXT("-LyonTimeout="),MaxDur);
    if(!FParse::Value(Args,TEXT("-LyonNom="),Etiquette))Etiquette=TEXT("Guillotiere");
    Etiquette=FPaths::MakeValidFileName(Etiquette);
    Joueur=GetWorld()->GetFirstPlayerController();
    Pilote=Joueur?Cast<AConducteur>(Joueur->GetPawn()):nullptr;
    if(!Pilote && Joueur)
    {
        Pilote=GetWorld()->SpawnActor<AConducteur>();
        Joueur->Possess(Pilote);
    }
    if(!Pilote || !Joueur)
    {
        UE_LOG(LogTemp,Error,TEXT("LYON | Contrôleur joueur absent"));
        if(Capture || Test || Chauffe || Verification)FPlatformMisc::RequestExitWithStatus(false,2);
        return;
    }
    AddTickPrerequisiteActor(Joueur);
    ConfigurerEntrees();
    Ville=MakeShared<Lyon::FMonde>();
    Ville->Ouvrir(GetWorld());
    if(FParse::Param(Args,TEXT("LyonPhoto")))ChangerReference();
    else if(!Test && FParse::Param(Args,TEXT("LyonPCG")))Prairies=Lyon::InstallerPrairies(GetWorld());
    int32 Jour=0;
    if(FParse::Value(Args,TEXT("-LyonJour="),Jour))Ville->Eclairer(Jour);
    Ville->ReglerCamera(Pilote->Camera);
    Pilote->Monter(*Ville);
    Joueur->SetViewTarget(Pilote);
    Joueur->SetInputMode(FInputModeGameOnly());
    Axe=Lyon::Trajet(TEXT("parcours"));
    if(Axe.Num()<4)Axe=Lyon::Trajet(TEXT("pont-ouest"));
    if(Axe.Num()<4)
    {
        UE_LOG(LogTemp,Error,TEXT("LYON | Le parcours de conduite est absent. Relancer l’assemblage."));
        if(Capture || Test || Chauffe || Verification)FPlatformMisc::RequestExitWithStatus(false,3);
        return;
    }
    for(int32 I=0;I<Axe.Num();++I)Abscisses.Add(I?Abscisses.Last()+FVector::Dist(Axe[I-1],Axe[I]):0.);
    Longueur=Abscisses.Last();
    double Distance=Abscisses.Last()>900.?732.:36.;
    FParse::Value(Args,TEXT("-LyonEtape="),Distance);
    Placer(Distance);
    FString Serie, JSON;
    if(Capture && FParse::Value(Args,TEXT("-LyonSerie="),Serie) &&
       FFileHelper::LoadFileToString(JSON,*(FPaths::ProjectSavedDir()/TEXT("Prises")/(FPaths::MakeValidFileName(Serie)+TEXT(".json")))) &&
       FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(JSON),Plans) && !Plans.IsEmpty())
    {
        Prefixe=Etiquette+TEXT("-");
        Prise();
    }
    Orienter(0);
    UE_LOG(LogTemp,Display,TEXT("LYON | Départ %s, %d stations, %.2f m, vue=%d, cap=%.2f"),*Point.ToString(),Axe.Num(),Abscisses.Last(),Vue,FMath::RadiansToDegrees(Voiture.Cap));
}
void ARivesMode::EndPlay(const EEndPlayReason::Type Raison)
{
    if(!Test && !Chauffe && !Capture && !Verification && Joueur && GConfig)Pref.Sauver();
    Lyon::RetirerPrairies(Prairies);Prairies=nullptr;
    if(Ville){Ville->Fermer();Ville.Reset();}
    Super::EndPlay(Raison);
}
void ARivesMode::Placer(double Distance)
{
    if(Axe.Num()<4)return;
    Index=1;
    while(Index<Axe.Num()-2 && Abscisses[Index]<Distance)++Index;
    Point=Axe[Index];
    Voiture=Lyon::FConduite();
    Voiture.X=Point.X; Voiture.Y=Point.Y;
    FVector D=Axe[FMath::Min(Index+3,Axe.Num()-1)]-Axe[FMath::Max(Index-3,0)];
    Voiture.Cap=FMath::Atan2(D.Y,D.X);
    Altitude=Point.Z;
    Pente=FMath::Atan2(D.Z,D.Size2D());Devers=0;
    Progression=Abscisses[Index];Reprise=Progression;
    Premier=true;Regard=FRotator::ZeroRotator;
    Pilote->Actualiser(Voiture,Altitude,Pente,Devers,Libre?0:Vue);
}
int32 ARivesMode::Proche(FVector P,int32 Depuis,int32 JusquA)const
{
    double Min=1.e30;int32 K=0;
    for(int32 I=FMath::Max(0,Depuis);I<=FMath::Min(JusquA,Axe.Num()-1);++I)
    {
        double V=FVector::DistSquared(P,Axe[I]);
        if(V<Min){Min=V;K=I;}
    }
    return K;
}
void ARivesMode::Informer(const FString& Texte)
{
    Message=Texte;FinMessage=Horloge+3.6;
}
void ARivesMode::Rouler(float Dt)
{
    auto Down=[&](FKey K){return Joueur->IsInputKeyDown(K);};
    auto Stick=[&](FKey K){return Joueur->GetInputAnalogKeyState(K);};
    double Gaz=(Down(EKeys::Up)||Down(EKeys::Z)||Down(EKeys::W))?1.:FMath::Max(0.f,Stick(EKeys::Gamepad_RightTriggerAxis));
    double Frein=(Down(EKeys::Down)||Down(EKeys::S))?1.:FMath::Max(0.f,Stick(EKeys::Gamepad_LeftTriggerAxis));
    bool Main=Down(EKeys::SpaceBar)||Down(EKeys::Gamepad_FaceButton_Bottom);
    double Direction=double(Down(EKeys::D)||Down(EKeys::Right))-double(Down(EKeys::Q)||Down(EKeys::A)||Down(EKeys::Left));
    Voiture.DirectionProfil=Pref.Direction;
    Voiture.ZoneMorte=Pref.Zone*.01;
    const double AxeX=Stick(EKeys::Gamepad_LeftX);
    bool Analogique=Direction==0 && FMath::Abs(AxeX)>Voiture.ZoneMorte;
    if(Analogique)Direction=AxeX;
    if(Gaz<.035)Gaz=0;
    if(Frein<.035)Frein=0;
    const bool Stop=Libre || Panneau!=EPanneau::Jeu || Ville->EstPhoto() || Attente;
    // Une touche de navigation encore enfoncée ne devient pas une pédale au retour.
    const uint8 Tenues=(Gaz>0?1:0) | (Frein>0?2:0) | (Direction>0?4:0) | (Direction<0?8:0) | (Main?16:0);
    if(AttendreRelachement && !Stop){VerrouEntrees=Tenues;AttendreRelachement=false;}
    VerrouEntrees&=Tenues;
    if(VerrouEntrees&1)Gaz=0;
    if(VerrouEntrees&2)Frein=0;
    if(VerrouEntrees&12)Direction=0;
    if(VerrouEntrees&16)Main=false;
    if(!Stop && (Gaz>.1 || Frein>.1 || Direction!=0 || Main))Auto=false;
    FreinMain=Main && !Stop;
    double Impact=0;
    double V0=Voiture.Vitesse;
    int32 Pas=FMath::Clamp(FMath::CeilToInt(Dt*60.f),1,15);
    if(!Stop)
    for(int32 I=0;I<Pas;++I)
    {
        if(Auto)
        {
            double Vit=FMath::Abs(Voiture.Vitesse);
            double Distance=FMath::Clamp(4.5+.43*Vit,4.5,11.);
            int32 Cible=Index;
            while(Cible<Axe.Num()-1 && Abscisses[Cible]<Progression+Distance)++Cible;
            FVector C=Axe[Cible]-Point;
            double A=FMath::UnwindRadians(FMath::Atan2(C.Y,C.X)-Voiture.Cap);
            double Angle=FMath::Atan2(5.7*FMath::Sin(A),FMath::Max(C.Size2D(),1.));
            const double T=Vit/7.7;
            const double Limite=FMath::DegreesToRadians(32./(1.+T*T)+1.08*FMath::SmoothStep(0.,16.,Vit));
            Direction=FMath::Clamp(Angle/Limite,-1.,1.);
            Analogique=false;
            VitesseCible=FMath::Min(8.35,FMath::Sqrt(4.25*FMath::Max(0.,Abscisses.Last()-Progression-5.)));
            Gaz=FMath::Clamp(.046+.28*(VitesseCible-Voiture.Vitesse),0.,.5);
            Frein=FMath::Clamp(.20*(Voiture.Vitesse-VitesseCible),0.,.85);
            if(C.Size2D()>32 || Progression>=Abscisses.Last()-6) { Auto=false;Gaz=0;Frein=1; }
        }
        double X0=Voiture.X,Y0=Voiture.Y;
        Voiture.Avancer(Dt/Pas,Gaz,Frein,Direction,Main,Pente,Ville->Eau,Analogique);
        FVector2D Avant(FMath::Cos(Voiture.Cap),FMath::Sin(Voiture.Cap));
        FVector2D Droite(-Avant.Y,Avant.X);
        for(double K:{-1.42,0.,1.42})
        {
            FVector2D Centre(Voiture.X,Voiture.Y);
            auto T=Ville->Contact(Centre+Avant*K,Altitude,.937);
            if(T.Profondeur>0)
            {
                Impact=FMath::Max(Impact,FMath::Clamp(FMath::Abs(Voiture.Vitesse*(Avant|T.Normale))*.076,0.,1.));
                Voiture.X+=T.Normale.X*(T.Profondeur+.0002);
                Voiture.Y+=T.Normale.Y*(T.Profondeur+.0002);
                Voiture.Choc(T.Normale.X,T.Normale.Y);
            }
        }
        FVector2D Centre(Voiture.X,Voiture.Y);
        auto Millieu=Ville->Sol(Centre.X,Centre.Y,Altitude);
        if(!Millieu.Trouve)
        {
            Voiture.X=X0;Voiture.Y=Y0;
            Voiture.Vitesse=Voiture.Lateral=Voiture.Lacet=0;
            if(FMath::Abs(V0)>.15)Informer(TEXT("Sol non disponible • R pour reprendre"));
            break;
        }
        Route=Millieu.Route;
        double H[4];
        for(int32 Iroue=0;Iroue<4;++Iroue)
        {
            FVector2D Roue=Centre+Avant*(Iroue<2?1.425:-1.425)+Droite*(Iroue%2?.81:-.81);
            auto Appui=Ville->Sol(Roue.X,Roue.Y,Millieu.H);
            H[Iroue]=Appui.Trouve && FMath::Abs(Appui.H-Millieu.H)<.53?Appui.H:Millieu.H;
        }
        double CibleH=(H[0]+H[1]+H[2]+H[3])*.25;
        double K=1.-FMath::Exp(-38.*Dt/Pas);
        Pente=FMath::Lerp(Pente,FMath::Atan2(H[0]+H[1]-H[2]-H[3],5.7),K);
        Devers=FMath::Lerp(Devers,FMath::Atan2(H[0]+H[2]-H[1]-H[3],3.24),K);
        Altitude=FMath::Lerp(Altitude,CibleH,K);
        Point=FVector(Voiture.X,Voiture.Y,Altitude);
        Parcouru+=FVector2D(Voiture.X-X0,Voiture.Y-Y0).Size();
        Index=Proche(Point,Index-18,Index+18);
        Progression=Abscisses[Index];
        if(Route && FVector::DistSquared(Axe[Index],Point)<9 && FMath::Abs(Reprise-Progression)>40.)Reprise=Progression;
    }
    Pilote->Actualiser(Voiture,Altitude,Pente,Devers,Libre?0:Vue);
    GazAffiche=Stop?0.f:float(Gaz);FreinAffiche=Stop?0.f:float(Frein);DirectionAffiche=Stop?0.f:float(Direction);
    float Fleuve=FMath::Clamp(1.f-float(FMath::Abs(Voiture.X+110.))*.0047f,0.f,1.f);
    Pilote->Ambiance->Conduire(Dt,Stop?810.:Voiture.Rpm,Stop?0.:Voiture.Charge,Stop?0.:Voiture.Vitesse,Voiture.Rapport,Stop?0.:Voiture.Glisse,Ville->Eau,Fleuve,.17f,Vue==1 && !Libre,!Stop && (Down(EKeys::K)||Down(EKeys::Gamepad_LeftThumbstick)),false,Impact);
    TempsSignal+=Dt;
    if(TempsSignal>.088)
    {
        Ville->Palette.Signal(Horloge,Frein>.05 || Main);TempsSignal=0;
    }
}
void ARivesMode::Mesurer()
{
    int32 Valides=0,Manques=0,Heurts=0;
    double Max=0;
    for(int32 I=5;I<Axe.Num()-5;++I)
    {
        FVector P=Axe[I];
        auto Appui=Ville->Sol(P.X,P.Y,P.Z);
        if(!Appui.Trouve || !Appui.Route)
        {
            if(Manques<5)UE_LOG(LogTemp,Warning,TEXT("LYON | Absence chaussée station %d (%.2f m), %s"),I,Abscisses[I],*P.ToString());
            ++Manques;continue;
        }
        ++Valides;Max=FMath::Max(Max,FMath::Abs(P.Z-Appui.H));
        auto Contact=Ville->Contact(FVector2D(P),P.Z,.94);
        if(Contact.Profondeur>0)
        {
            if(Heurts<4)UE_LOG(LogTemp,Warning,TEXT("LYON | Contact au centre à %.2f m, enfoncement %.3f"),Abscisses[I],Contact.Profondeur);
            ++Heurts;
        }
    }
    UE_LOG(LogTemp,Display,TEXT("LYON_TEST | %d appuis, %d absences, %d obstacles, erreur maximale %.4f m"),Valides,Manques,Heurts,Max);
    bool Echec=Manques>0 || Heurts>0 || Max>.15 || Valides==0 || Ville->Erreurs>0;
    FPlatformMisc::RequestExitWithStatus(false,Echec?4:0);
}
void ARivesMode::ChangerReference()
{
    Ville->Photo();
    if(Ville->EstPhoto())
    {
        Lyon::RetirerPrairies(Prairies);Prairies=nullptr;
    }
    else if(!Test && !Prairies && FParse::Param(FCommandLine::Get(),TEXT("LyonPCG")))Prairies=Lyon::InstallerPrairies(GetWorld());
    Pilote->SetActorHiddenInGame(Ville->EstPhoto());
    Attente=true;Chargement=0.;MaxAttente=1;
}
void ARivesMode::Prise()
{
    auto O=Plans[Plan]->AsObject();
    Etiquette=Prefixe+FPaths::MakeValidFileName(O->GetStringField(TEXT("nom")));
    double Etape=739;int32 Jour=0;
    Vue=0; Champ=72; Libre=false;Interface=false;Panneau=EPanneau::Jeu;Retro=false;Selection=PageAide=0;Zoom=1.;
    SeuilPrise=DureeCapture;Balayage=0.;Auto=false;Manette=false;Precedente=0.;Intervalles.Reset();
    O->TryGetNumberField(TEXT("frames"),SeuilPrise);
    O->TryGetNumberField(TEXT("balayage"),Balayage);
    O->TryGetBoolField(TEXT("conduire"),Auto);
    O->TryGetNumberField(TEXT("etape"),Etape);
    Pref=FPreferencesRives();
    O->TryGetNumberField(TEXT("miroirs"),Pref.Miroirs);
    O->TryGetNumberField(TEXT("taille"),Pref.Taille);
    O->TryGetNumberField(TEXT("disposition"),Pref.Disposition);
    O->TryGetNumberField(TEXT("rendu"),Pref.Rendu);
    Pref.Taille=FMath::Clamp(Pref.Taille,80,130);
    ReglerAffichage(true);
    O->TryGetNumberField(TEXT("vue"),Vue);
    O->TryGetNumberField(TEXT("jour"),Jour);
    O->TryGetNumberField(TEXT("angle"),Champ);
    O->TryGetBoolField(TEXT("hud"),Interface);
    bool Aide=false,Carte=false,Options=false,Pause=false,Sortie=false;
    O->TryGetBoolField(TEXT("aide"),Aide);
    O->TryGetBoolField(TEXT("carte"),Carte);
    O->TryGetBoolField(TEXT("options"),Options);
    O->TryGetBoolField(TEXT("pause"),Pause);
    O->TryGetBoolField(TEXT("quit"),Sortie);
    O->TryGetBoolField(TEXT("pad"),Manette);
    O->TryGetBoolField(TEXT("retro"),Retro);
    Panneau=Aide?EPanneau::Aide:Carte?EPanneau::Carte:Options?EPanneau::Options:Pause?EPanneau::Pause:Sortie?EPanneau::Quitter:EPanneau::Jeu;
    O->TryGetNumberField(TEXT("selection"),Selection);
    Selection=FMath::Clamp(Selection,0,NombreChoix()-1);
    PageAide=FMath::Clamp(Selection,0,2);
    if(Jour!=Ville->Jour)
    {
        Ville->Eclairer(Jour);Ville->ReglerCamera(Pilote->Camera);
        if(Joueur->PlayerCameraManager)Joueur->PlayerCameraManager->SetGameCameraCutThisFrame();
    }
    Placer(Etape);
    O->TryGetNumberField(TEXT("vitesse"),Voiture.Vitesse);
    O->TryGetNumberField(TEXT("yaw"),Regard.Yaw);
    O->TryGetNumberField(TEXT("pitch"),Regard.Pitch);
    const Lyon::FValeurs* V=nullptr;
    if(O->TryGetArrayField(TEXT("position"),V))
    {
        Point=Lyon::Triplet(*V);Voiture.X=Point.X; Voiture.Y=Point.Y;
        Altitude=Point.Z;Voiture.Cap=FMath::DegreesToRadians(O->GetNumberField(TEXT("cap")));
    }
    if(O->TryGetArrayField(TEXT("oeil"),V))
    {
        Libre=true;
        PositionLibre=Lyon::Triplet(*V);
        RotationLibre=(Lyon::Triplet(O->GetArrayField(TEXT("visee")))-PositionLibre).Rotation();
    }
    GPS.Effacer();
    if(Carte)GPS.Charger();
    if(O->TryGetArrayField(TEXT("destination"),V) && V->Num()>=2)
        GPS.Calculer(Point,Voiture.Cap,{(*V)[0]->AsNumber(),(*V)[1]->AsNumber()});
    GPS.Cadrer(Libre?PositionLibre:Point);
    O->TryGetNumberField(TEXT("zoomCarte"),GPS.Zoom);
    bool Ref=false;
    O->TryGetBoolField(TEXT("temoin"),Ref);
    if(Ref!=Ville->EstPhoto())ChangerReference();
    bool Saut=false;
    if(O->TryGetBoolField(TEXT("teleporter"),Saut) && Saut && GPS.Actif())Teleporter();
    Images=0;Compteur=0;Attente=true;Premier=true;
    UE_LOG(LogTemp,Display,TEXT("LYON | Vue %d sur %d, %s"),Plan+1,Plans.Num(),*Etiquette);
}
void ARivesMode::Photographier()
{
    if(Images==0)
    {
        if(Intervalles.Num()>=24)
        {
            double Total=0.;
            for(double Ms:Intervalles)Total+=Ms;
            Intervalles.Sort();
            UE_LOG(LogTemp,Display,TEXT("LYON_CHRONO | %s %d images, moyenne %.2f ms, médiane %.2f ms, P95 %.2f ms, %.1f km/h, lacet %.1f"),*Etiquette,Intervalles.Num(),Total/Intervalles.Num(),Intervalles[Intervalles.Num()/2],Intervalles[FMath::FloorToInt(Intervalles.Num()*.95)],3.6*Voiture.Vitesse,Regard.Yaw);
        }
        const FString Dest=FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir()/TEXT("Lyon")/(Etiquette+TEXT(".png")));
        IFileManager::Get().MakeDirectory(*FPaths::GetPath(Dest),true);
        FScreenshotRequest::RequestScreenshot(Dest,false,false);
        UE_LOG(LogTemp,Display,TEXT("LYON_CAPTURE | %s, %lld triangles, %d erreurs"),*Dest,Ville->Triangles,Ville->Erreurs);
    }
    if(++Images>=7 && !FScreenshotRequest::IsScreenshotRequested())
    {
        if(++Plan<Plans.Num())Prise();
        else FPlatformMisc::RequestExitWithStatus(false,Ville->Erreurs?5:0);
    }
}
void ARivesMode::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if(!Ville || !Pilote || Axe.Num()<4)return;
    const double Ecoule=FPlatformTime::Seconds()-TempsReel;
    if((Capture || Test || Chauffe || Verification) && Ecoule>MaxDur)
    {
        UE_LOG(LogTemp,Error,TEXT("LYON | Délai %.1f s dépassé, %d lots à traiter"),Ecoule,Ville->EnAttente());
        FPlatformMisc::RequestExitWithStatus(false,8);
        return;
    }
    float Dt=FMath::Clamp(DeltaSeconds,.0001f,.20f);
    Horloge+=Dt;
    ReglerAffichage();
    if(!Test && !Chauffe && !Capture && !Transfert && !EchecSaut)Commandes(Dt);
    Ville->Charger(Transfert?CibleSaut:Libre?PositionLibre:Point,Dt);
    if(Attente)
    {
        MaxAttente=FMath::Max(MaxAttente,Ville->EnAttente());
        Chargement=FMath::Max(Chargement,1.f-float(Ville->EnAttente())/float(MaxAttente));
    }
    if(Attente && Ville->Pret())
    {
        if(Transfert)
        {
            Transfert=false;
            if(!PoserVoiture())
            {
                EchecSaut=true;Chargement=0;MaxAttente=1;
                Ville->Charger(Point,0.);
                return;
            }
        }
        else if(EchecSaut)
        {
            EchecSaut=false;
            Informer(TEXT("Aucune chaussée libre ici   •   Position conservée"));
        }
        Attente=false;
#if WITH_EDITOR
        if(Capture || Chauffe)
        {
            UE_LOG(LogTemp,Display,TEXT("LYON | Préchauffage des surfaces, %d éléments en file"),FAssetCompilingManager::Get().GetNumRemainingAssets());
            if(GShaderCompilingManager)GShaderCompilingManager->FinishAllCompilation();
            FAssetCompilingManager::Get().FinishAllCompilation();
            FlushRenderingCommands();
        }
#endif
        UE_LOG(LogTemp,Display,TEXT("LYON | Arbres chargés %d, lots illisibles %d"),Ville->Forets.Nombre,Ville->Forets.Erreurs);
        UE_LOG(LogTemp,Display,TEXT("LYON | Objets natifs chargés cumulés %d dont Nanite %d"),Ville->Palette.Natifs,Ville->Palette.Nanites);
        UE_LOG(LogTemp,Display,TEXT("LYON_PRET | %d sections actives, %lld triangles hors instances, %d erreurs en %.2f s"),Ville->Nombre(),Ville->Triangles,Ville->Erreurs,Ecoule);
        if(Test){Mesurer();return;}
    }
    if(Test)return;
    if(Capture && !Attente && Compteur>=20 && Images==0)
    {
        if(Precedente>0)Intervalles.Add((Ecoule-Precedente)*1000.);
        Precedente=Ecoule;
        if(Balayage!=0)Regard.Yaw=FMath::Clamp(Regard.Yaw+Balayage*Dt,-119.,119.);
    }
    Rouler(Dt);
    if(!Libre && !Attente && Panneau==EPanneau::Jeu)GPS.Suivre(Point,Voiture.Cap,Horloge);
    Orienter(Dt);
    Pilote->Allumer(Ville->Nuit>0 && !Ville->EstPhoto());
    Pilote->Refleter(Dt,Pref.Miroirs,Vue==1 && !Libre && !Retro && !Attente && !Ville->EstPhoto() && Panneau==EPanneau::Jeu,Compteur<3 && Capture);
#if !UE_BUILD_SHIPPING
    if(Verification && !Attente)Sonde(Dt);
#endif
    if(!Attente && Ville->Pret())
    {
        ++Compteur;
        if(Capture && Compteur>=(SeuilPrise>0?SeuilPrise:DureeCapture))Photographier();
        if(Chauffe && Compteur>10)FPlatformMisc::RequestExitWithStatus(false,0);
    }
}
