#include "RivesMode.h"
#if !UE_BUILD_SHIPPING
#include "Conducteur.h"
#include "MondeRives.h"
#include "Camera/CameraComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerInput.h"
#include "InputKeyEventArgs.h"
#include "GenericPlatform/GenericPlatformInputDeviceMapper.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "UnrealClient.h"

struct FEssaiRives
{
    int32 Temps=0,Echecs=0,Nombre=0;
    FVector Origine=FVector::ZeroVector,Depart=FVector::ZeroVector;
    FRotator Rotation=FRotator::ZeroRotator;
    double Vitesse=0,Champ=0;
    TArray<FKey> Relacher;
    bool AttendreHUD=false;
};

void ARivesMode::Sonde(float Dt)
{
    // Tests du contrôleur Unreal uniquement en session autonome non interactive.
    // Les événements passent par PlayerInput et sont évalués à l'image suivante.
    if(!Essai)Essai=MakeShared<FEssaiRives>();
    auto& E=*Essai;
    const auto Device=IPlatformInputDeviceMapper::Get().GetDefaultInputDevice();
    FViewport* VP=GetWorld()->GetGameViewport()->Viewport;
    auto Action=[&](FKey K,bool Bas=true)
    {
        Joueur->InputKey(FInputKeyEventArgs(VP,Device,K,Bas?IE_Pressed:IE_Released,Bas?1.f:0.f,false,FPlatformTime::Cycles64()));
    };
    auto Presser=[&](FKey K){Action(K);E.Relacher.Add(K);};
    auto Analogique=[&](FKey K,float V){Joueur->InputKey(FInputKeyEventArgs(VP,Device,K,V,Dt,1,FPlatformTime::Cycles64()));};
    auto Essayer=[&](bool Ok,const TCHAR* Nom)
    {
        ++E.Nombre;
        if(!Ok)
        {
            ++E.Echecs;
            UE_LOG(LogTemp,Error,TEXT("LYON_SONDE | Échec %d, %s. Menu %d choix %d vue %d libre %d regard %.2f %.2f"),E.Temps,Nom,int32(Panneau),Selection,Vue,Libre,Regard.Yaw,Regard.Pitch);
        }
        else UE_LOG(LogTemp,Display,TEXT("LYON_SONDE | OK %s"),Nom);
    };
    auto Clic=[&](int Ligne,int Delta=0)
    {
        for(int I=Cibles.Num()-1;I>=0;--I)if(Cibles[I].Rang==Ligne && Cibles[I].Delta==Delta)
        {
            CurseurEssai=Cibles[I].Rect.GetCenter();
            Presser(EKeys::LeftMouseButton);return;
        }
        Essayer(false,TEXT("zone cliquable absente"));
    };
    for(const auto& K:E.Relacher)Action(K,false);
    E.Relacher.Reset();
    CurseurEssai=FVector2D(-1.,-1.);
    // Le premier rendu de la page crée les zones de clic après le Tick du GameMode.
    if(Panneau!=EPanneau::Jeu && Cibles.IsEmpty() && !E.AttendreHUD){E.AttendreHUD=true;return;}
    E.AttendreHUD=false;
    switch(E.Temps++)
    {
        case 6:Presser(EKeys::F1);break;
        case 7:
            Essayer(Panneau==EPanneau::Aide && !VP->GetClient()->GetEngineShowFlags()->Wireframe,TEXT("F1 ouvre l'aide en mode éclairé"));
            Essayer(Joueur->bShowMouseCursor,TEXT("curseur dans le menu"));
            Presser(EKeys::Right);break;
        case 8:Essayer(PageAide==1,TEXT("onglet caméra"));Clic(2);break;
        case 9:Essayer(PageAide==2,TEXT("clic sur l'onglet manette"));Clic(-1);break;
        case 10:Essayer(Panneau==EPanneau::Jeu && !Joueur->bShowMouseCursor,TEXT("retour cliquable"));Presser(EKeys::Escape);break;
        case 11:Essayer(Panneau==EPanneau::Pause,TEXT("pause par Échap"));Clic(3);break;
        case 12:Essayer(Panneau==EPanneau::Options,TEXT("ouvrir les réglages par clic"));Clic(0,1);break;
        case 13:Essayer(Pref.Direction==2,TEXT("profil vif"));Clic(0,-1);break;
        case 14:Essayer(Pref.Direction==1,TEXT("restaurer le profil"));Presser(EKeys::Down);break;
        case 15:Essayer(Selection==1,TEXT("navigation verticale"));Presser(EKeys::MouseScrollUp);break;
        case 16:Essayer(Pref.Zone==10,TEXT("molette sur la zone morte"));Presser(EKeys::Gamepad_FaceButton_Right);break;
        case 17:Essayer(Panneau==EPanneau::Pause && Selection==3 && Manette,TEXT("bouton B et mémorisation de la ligne"));Presser(EKeys::Gamepad_DPad_Up);break;
        case 18:Essayer(Selection==2,TEXT("croix de la manette"));Clic(0);break;
        case 19:Essayer(Panneau==EPanneau::Jeu,TEXT("reprise"));Presser(EKeys::C);break;
        case 22:Essayer(Vue==1 && !Libre,TEXT("cockpit"));Analogique(EKeys::MouseX,100);Analogique(EKeys::MouseY,40);break;
        case 23:
            Essayer(FMath::Abs(Regard.Yaw-12.3)<.03 && FMath::Abs(Regard.Pitch-4.92)<.03,TEXT("déplacement souris et sens vertical"));
            Presser(EKeys::PageUp);Presser(EKeys::Home);Presser(EKeys::MouseScrollUp);break;
        case 24:
            Essayer(Pref.Hauteur==1 && Pref.Avance==-4 && Pref.ChampSiege==95,TEXT("siège et champ de vision"));Presser(EKeys::MiddleMouseButton);break;
        case 48:Essayer(Regard.IsNearlyZero(.10),TEXT("recentrage"));Action(EKeys::LeftShift);break;
        case 49:Essayer(Retro,TEXT("vue arrière"));Action(EKeys::LeftShift,false);break;
        case 50:Essayer(!Retro,TEXT("fin de vue arrière"));Presser(EKeys::F);break;
        case 52:
            Essayer(Libre,TEXT("caméra libre"));E.Origine=Point;E.Depart=PositionLibre;E.Rotation=RotationLibre;
            Analogique(EKeys::MouseX,-50);Analogique(EKeys::MouseY,30);break;
        case 53:
            Essayer(RotationLibre.Yaw<E.Rotation.Yaw-4 && RotationLibre.Pitch>E.Rotation.Pitch+3,TEXT("souris pendant le survol"));
            Presser(EKeys::MouseScrollUp);Action(EKeys::Z);Action(EKeys::SpaceBar);break;
        case 63:
            Essayer(VitesseLibre>16. && FVector::Dist(E.Depart,PositionLibre)>1. && PositionLibre.Z>E.Depart.Z+.7,TEXT("vol, vitesse et élévation"));
            Essayer(FVector::Dist(E.Origine,Point)<.001,TEXT("voiture immobile en survol"));
            E.Champ=Champ;Action(EKeys::RightMouseButton);Presser(EKeys::MouseScrollUp);break;
        case 64:Essayer(Champ<E.Champ,TEXT("zoom indépendant"));Action(EKeys::RightMouseButton,false);Presser(EKeys::F);break;
        case 65:Essayer(!Libre && GazAffiche==0 && !FreinMain,TEXT("retour sans accélération ni frein parasite"));Action(EKeys::Z,false);Action(EKeys::SpaceBar,false);break;
        case 68:Action(EKeys::Z);Action(EKeys::Q);break;
        case 80:Essayer(Voiture.Vitesse>.1 && Voiture.Angle<0 && GazAffiche>.98f,TEXT("accélération et braquage AZERTY"));Action(EKeys::Q,false);Presser(EKeys::P);break;
        case 81:E.Origine=Point;E.Vitesse=Voiture.Vitesse;break;
        case 87:Essayer(Panneau==EPanneau::Pause && Point==E.Origine && Voiture.Vitesse==E.Vitesse,TEXT("pause réelle"));Presser(EKeys::Gamepad_FaceButton_Bottom);break;
        case 88:Essayer(Panneau==EPanneau::Jeu && !FreinMain && GazAffiche==0,TEXT("A valide sans action parasite"));Action(EKeys::Z,false);break;
        case 90:Presser(EKeys::Gamepad_Special_Left);break;
        case 91:Essayer(Panneau==EPanneau::Carte,TEXT("touche View"));Clic(3);break;
        case 93:Essayer(Panneau==EPanneau::Jeu && FMath::Abs(Progression-1015.)<4,TEXT("clic sur le départ rue de la Barre"));Presser(EKeys::NumPadThree);break;
        case 95:Essayer(FMath::Abs(Progression-739.)<4,TEXT("pavé numérique"));Analogique(EKeys::Gamepad_LeftX,.05f);break;
        case 96:Essayer(DirectionAffiche==0,TEXT("zone morte"));Analogique(EKeys::Gamepad_LeftX,.65f);Analogique(EKeys::Gamepad_RightTriggerAxis,.7f);Analogique(EKeys::Gamepad_RightX,.78f);break;
        case 97:
            Essayer(FMath::Abs(DirectionAffiche-.65)<.02 && FMath::Abs(GazAffiche-.7)<.02,TEXT("stick et gâchette proportionnels"));
            Essayer(Regard.Yaw>0,TEXT("stick droit"));
            Analogique(EKeys::Gamepad_LeftX,0);Analogique(EKeys::Gamepad_RightTriggerAxis,0);Analogique(EKeys::Gamepad_RightX,0);
            Presser(EKeys::Gamepad_FaceButton_Top);break;
        case 98:Essayer(Vue==2,TEXT("bouton Y"));Presser(EKeys::H);break;
        case 99:Essayer(!Interface,TEXT("masquer les instruments"));Presser(EKeys::H);break;
        case 100:Essayer(Interface,TEXT("rétablir les instruments"));Presser(EKeys::Escape);break;
        case 101:Clic(7);break;
        case 102:Essayer(Panneau==EPanneau::Quitter && Selection==0,TEXT("confirmation de sortie"));Presser(EKeys::Enter);break;
        case 103:Essayer(Panneau==EPanneau::Pause,TEXT("annuler la sortie"));Presser(EKeys::P);break;
        case 105:Essayer(Panneau==EPanneau::Jeu && !Ville->Erreurs,TEXT("retour à la conduite"));Presser(EKeys::Escape);break;
        case 106:Clic(6);break;
        case 107:Essayer(Libre && Panneau==EPanneau::Jeu,TEXT("caméra libre via pause"));Presser(EKeys::F);break;
        case 108:Presser(EKeys::M);break;
        case 109:
            Essayer(!Libre && GPS.Arcs.Num()>90000 && GPS.Communes.Num()==58,TEXT("réseau métropolitain chargé"));
            CurseurEssai=GPS.Cadre.GetCenter();Presser(EKeys::MouseScrollDown);break;
        case 110:
            Essayer(GPS.Zoom<1.,TEXT("dézoom de la carte"));
            CurseurEssai=GPS.Cadre.GetCenter();Action(EKeys::LeftMouseButton);break;
        case 111:CurseurEssai=GPS.Cadre.GetCenter()+FVector2D(-90,30);break;
        case 112:CurseurEssai=GPS.Cadre.GetCenter()+FVector2D(-90,30);Action(EKeys::LeftMouseButton,false);break;
        case 113:
            Essayer(!GPS.Actif() && GPS.Centre.X>130,TEXT("glisser sans créer de trajet"));
            CurseurEssai=GPS.Cadre.GetCenter();Presser(EKeys::MouseScrollDown);break;
        case 114:case 115:case 116:case 117:case 118:
            CurseurEssai=GPS.Cadre.GetCenter();Presser(EKeys::MouseScrollDown);break;
        case 119:case 120:
            CurseurEssai=GPS.Cadre.GetCenter()+(FVector2D(3762.4,-1765.)-GPS.Centre)*GPS.Pixels;
            if(E.Temps==120)Action(EKeys::LeftMouseButton);else Action(EKeys::LeftMouseButton,false);
            break;
        case 121:
            Essayer(GPS.Actif() && GPS.Distance>4000 && GPS.Distance<15000 && FVector2D::Distance(FVector2D(GPS.Trajet.Last()),FVector2D(3762.4,-1765.))<35,TEXT("clic et itinéraire vers Villeurbanne"));
            break;
        case 122:Clic(-6);break;
        case 123:
            Essayer(Panneau==EPanneau::Jeu && GPS.Actif() && !Libre,TEXT("guidage en conduite"));Presser(EKeys::M);break;
        case 124:break;
        case 125:Clic(-3);break;
        case 126:Essayer(!GPS.Actif(),TEXT("effacer le trajet"));Presser(EKeys::M);break;
        case 127:
            Essayer(GPS.Calculer(Point,Voiture.Cap,FVector2D(3762.4,-1765.)),TEXT("destination de téléportation"));
            Presser(EKeys::M);break;
        case 129:Clic(-7);break;
        case 130:
            Essayer(DernierSaut && !GPS.Actif() && !Libre && !Transfert && Panneau==EPanneau::Jeu &&
                FVector2D::Distance(FVector2D(Point),FVector2D(3762.4,-1765.))<40,TEXT("bouton téléporter la voiture à Villeurbanne"));
            Essayer(Ville->Sol(Point.X,Point.Y,Point.Z).Route && FMath::Abs(Voiture.Vitesse)<.01 &&
                Ville->Contact(FVector2D(Point),Point.Z,.937).Profondeur==0,TEXT("chaussée libre et voiture arrêtée"));
            E.Depart=Point;Presser(EKeys::R);break;
        case 131:
            Essayer(FVector::Dist(Point,E.Depart)<.25,TEXT("R conserve le nouveau point de départ"));
            Presser(EKeys::F);break;
        case 132:
            Essayer(Libre && GPS.Calculer(Point,Voiture.Cap,{5641.,2144.}),TEXT("destination depuis la caméra libre"));
            Presser(EKeys::M);break;
        case 134:Presser(EKeys::T);break;
        case 135:
            Essayer(!Libre && !GPS.Actif() && FVector2D::Distance(FVector2D(Point),FVector2D(5641.,2144.))<50 &&
                Ville->Sol(Point.X,Point.Y,Point.Z).Route,TEXT("téléportation par T à Bron"));
            E.Depart=Point;Teleporter(true);CibleSaut.Z+=1000.;break;
        case 136:
            Essayer(FVector::Dist(Point,E.Depart)<.1 && !Transfert && !EchecSaut,TEXT("aucun sol valide, retour à la voiture"));
            GPS.Effacer();Presser(EKeys::Three);break;
        case 137:Presser(EKeys::M);break;
        case 139:case 140:
            CurseurEssai=GPS.Cadre.GetCenter()+(FVector2D(-50.,-111.)-GPS.Centre)*GPS.Pixels;
            if(E.Temps==140){Action(EKeys::LeftShift);Action(EKeys::LeftMouseButton);}
            else Action(EKeys::LeftMouseButton,false);
            break;
        case 141:
            Essayer(DernierSaut && !GPS.Actif() && Panneau==EPanneau::Jeu && FMath::Abs(Point.Z-11.8)<2. &&
                FVector2D::Distance(FVector2D(Point),FVector2D(-50.,-111.))<25,TEXT("Maj + clic sur le tablier du pont"));
            Action(EKeys::LeftShift,false);break;
        case 143:
            Essayer(Ville->Erreurs==0,TEXT("changements de secteur sans lot manquant"));
            UE_LOG(LogTemp,Display,TEXT("LYON_SONDE_FIN | %d essais, %d échecs"),E.Nombre,E.Echecs);
            FPlatformMisc::RequestExitWithStatus(false,E.Echecs?6:0);
            break;
    }
}
#endif
