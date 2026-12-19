#include "RivesMode.h"
#include "Conducteur.h"
#include "MondeRives.h"
#include "Camera/CameraComponent.h"
#include "Engine/Engine.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/GameUserSettings.h"
#include "Framework/Application/SlateApplication.h"
#include "InputCoreTypes.h"
#include "Algo/BinarySearch.h"
#include "Camera/PlayerCameraManager.h"
#include "Kismet/KismetSystemLibrary.h"

FVector ARivesMode::Halte(int32 N)const
{
    if(Abscisses.IsEmpty())return FVector::ZeroVector;
    const int32 I=Algo::LowerBound(Abscisses,Lyon::Etapes[FMath::Clamp(N,0,3)]);
    return Axe[FMath::Min(I,Axe.Num()-1)];
}
int32 ARivesMode::NombreChoix()const
{
    switch(Panneau)
    {
        case EPanneau::Pause:return 8;
        case EPanneau::Aide:return 3;
        case EPanneau::Options:return int32(EOption::Nombre);
        case EPanneau::Carte:return 4;
        case EPanneau::Quitter:return 2;
        default:return 1;
    }
}
void ARivesMode::OuvrirMenu(EPanneau Page,bool Enfant)
{
    if(Panneau==EPanneau::Options && Page!=Panneau && !Capture && !Verification)Pref.Sauver();
    if(Enfant){Retour=Panneau;ChoixParent=Selection;}
    else Retour=EPanneau::Jeu;
    const bool Avant=Panneau!=EPanneau::Jeu;
    GPS.Presse=GPS.Glisse=false;
    Panneau=Page;
    Selection=0;
    if(Page==EPanneau::Aide)Selection=PageAide;
    if(Page==EPanneau::Carte)
    {
        GPS.Charger();GPS.Cadrer(Libre?PositionLibre:Point);
        for(int I=1;I<4;++I)
            if(FVector::DistSquared(Halte(I),Point)<FVector::DistSquared(Halte(Selection),Point))Selection=I;
    }
    DebutPanneau=Horloge;RelanceMenu=0;ToucheMenu=0;
    DernierCurseur=FVector2D(-1.,-1.);
    Cibles.Reset();
    bool Apres=Page!=EPanneau::Jeu;
    if(Apres==Avant || Capture)return;
    VecteurLibre=FVector::ZeroVector;
    Joueur->bShowMouseCursor=Apres;
    if(Apres)
    {
        FInputModeGameAndUI Mode;
        Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock).SetHideCursorDuringCapture(false);
        Joueur->SetInputMode(Mode);
    }
    else
    {
        FInputModeGameOnly Mode;
        Mode.SetConsumeCaptureMouseDown(false);
        Joueur->SetInputMode(Mode);
        BlocageSouris=2;
        AttendreRelachement=true;
    }
}
void ARivesMode::FermerMenu()
{
    auto Parent=Retour;
    OuvrirMenu(Parent);
    if(Parent==EPanneau::Pause)Selection=ChoixParent;
}
void ARivesMode::ChangerVue(int32 I)
{
    Vue=(I+4)%4;Libre=false;Premier=true;Regard=FRotator::ZeroRotator;
    Zoom=1.;Recentre=false;Retro=false;BlocageSouris=1;
    if(Joueur && Joueur->PlayerCameraManager)Joueur->PlayerCameraManager->SetGameCameraCutThisFrame();
    Informer(Lyon::Vue(Vue));
}
void ARivesMode::ChangerHeure(int32 I)
{
    Ville->Eclairer((I+4)%4);
    Ville->ReglerCamera(Pilote->Camera);
    if(Joueur->PlayerCameraManager)Joueur->PlayerCameraManager->SetGameCameraCutThisFrame();
    Informer(Lyon::Jour(Ville->Jour));
}
void ARivesMode::Demarrer(double Distance)
{
    GPS.Effacer();DernierSaut=false;
    bool Saut=Libre || Ville->EstPhoto();
    const auto Ancien=Point;
    if(Ville->EstPhoto())ChangerReference();
    Libre=false;Auto=false;Retro=false;Recentre=false;
    VecteurLibre=FVector::ZeroVector;
    Placer(Distance);
    if(Saut || FVector::DistSquared(Ancien,Point)>10000.){Attente=true;MaxAttente=1;Chargement=0;}
    if(Panneau!=EPanneau::Jeu)OuvrirMenu(EPanneau::Jeu);
    AttendreRelachement=true;BlocageSouris=2;
    if(Joueur->PlayerCameraManager)Joueur->PlayerCameraManager->SetGameCameraCutThisFrame();
}
void ARivesMode::Valider(int32 Sens)
{
    switch(Panneau)
    {
    case EPanneau::Pause:
        if(Selection==0)OuvrirMenu(EPanneau::Jeu);
        else if(Selection==1)OuvrirMenu(EPanneau::Carte,true);
        else if(Selection==2)ChangerHeure(Ville->Jour+Sens);
        else if(Selection==3)OuvrirMenu(EPanneau::Options,true);
        else if(Selection==4)OuvrirMenu(EPanneau::Aide,true);
        else if(Selection==5)Teleporter(true);
        else if(Selection==6)Survol();
        else if(Selection==7)OuvrirMenu(EPanneau::Quitter,true);
        break;
    case EPanneau::Aide:
        PageAide=Selection;break;
    case EPanneau::Carte:
        Demarrer(Lyon::Etapes[Selection]);break;
    case EPanneau::Quitter:
        if(!Selection)FermerMenu();
        else if(!Capture)UKismetSystemLibrary::QuitGame(this,Joueur,EQuitPreference::Quit,false);
        break;
    case EPanneau::Options:
    {
        EOption O=EOption(Selection);
        if(O==EOption::Ecran)
        {
            AppliquerFenetre(PleinEcran(),true);
        }
        else
        {
            Pref.Ajuster(O,Sens);
            if(O==EOption::Rendu || O==EOption::Reinitialiser)ReglerAffichage(true);
            if(O==EOption::Reinitialiser)Zoom=1.;
        }
        break;
    }
    default:break;
    }
}
void ARivesMode::Survol(bool Destination)
{
    if(Panneau!=EPanneau::Jeu)OuvrirMenu(EPanneau::Jeu);
    if(Destination && GPS.Actif())
    {
        Libre=true;Auto=false;Retro=false;Champ=74;
        PositionLibre=GPS.Trajet.Last()+FVector(0,66.,110.);
        RotationLibre=(GPS.Trajet.Last()-PositionLibre).Rotation();
        VecteurLibre=FVector::ZeroVector;BlocageSouris=2;AttendreRelachement=true;
        Attente=true;Chargement=0;MaxAttente=1;
    }
    else
    {
        Libre=!Libre;
        if(Libre)
        {
            Auto=false;
            PositionLibre=Pilote->Camera->GetComponentLocation()/100.;
            RotationLibre=Pilote->Camera->GetComponentRotation();
            Champ=FMath::Clamp(Pilote->Camera->FieldOfView,40.f,105.f);
        }
        else
        {
            if(FVector::DistSquared(PositionLibre,Point)>8100.){Attente=true;Chargement=0;MaxAttente=1;}
            Premier=true;
        }
        VecteurLibre=FVector::ZeroVector;BlocageSouris=1;Retro=false;AttendreRelachement=true;
        Informer(Libre?TEXT("Caméra libre"):TEXT("Retour au volant"));
    }
    if(Joueur->PlayerCameraManager)Joueur->PlayerCameraManager->SetGameCameraCutThisFrame();
}
void ARivesMode::Guider()
{
    Auto=false;
    if(Libre)Survol(false);
    if(Ville->EstPhoto())ChangerReference();
    OuvrirMenu(EPanneau::Jeu);
    Informer(TEXT("Trajet actif   •   ")+GPS.Mesure());
}
void ARivesMode::Commandes(float Dt)
{
    auto Press=[&](FKey K){return Joueur->WasInputKeyJustPressed(K);};
    auto Down=[&](FKey K){return Joueur->IsInputKeyDown(K);};
    auto Stick=[&](FKey K){return Joueur->GetInputAnalogKeyState(K);};
    const bool Focus=!FSlateApplication::IsInitialized() || FSlateApplication::Get().IsActive();
    if(!Verification && MemoFocus && !Focus && Panneau==EPanneau::Jeu){OuvrirMenu(EPanneau::Pause);MemoFocus=false;return;}
    MemoFocus=Focus;
    StickLu=Stick(EKeys::Gamepad_LeftX);
    const bool PadOK=Press(EKeys::Gamepad_FaceButton_Bottom),PadRetour=Press(EKeys::Gamepad_FaceButton_Right);
    const bool PadMenu=Press(EKeys::Gamepad_Special_Right),PadCarte=Press(EKeys::Gamepad_Special_Left);
    const bool PadVue=Press(EKeys::Gamepad_FaceButton_Top);
    if(PadOK||PadRetour||PadMenu||PadCarte||PadVue||FMath::Abs(Stick(EKeys::Gamepad_LeftX))>.24f ||
       FMath::Abs(Stick(EKeys::Gamepad_RightX))>.24f || Stick(EKeys::Gamepad_RightTriggerAxis)>.14f ||
       Press(EKeys::Gamepad_DPad_Up)||Press(EKeys::Gamepad_DPad_Down)||Press(EKeys::Gamepad_DPad_Right)||Press(EKeys::Gamepad_DPad_Left))Manette=true;
    if(Press(EKeys::O)||Press(EKeys::Right)||Press(EKeys::Left)||Press(EKeys::Down)||Press(EKeys::Enter)||
        Press(EKeys::Z)||Press(EKeys::W)||Press(EKeys::Up)||Press(EKeys::S)||Press(EKeys::D)||Press(EKeys::Q)||Press(EKeys::A)
        ||Press(EKeys::Escape)||Press(EKeys::P)||Press(EKeys::F1)||Press(EKeys::M)||Press(EKeys::C)||Press(EKeys::LeftMouseButton)||Press(EKeys::F))Manette=false;
    if(Press(EKeys::Escape)||Press(EKeys::P)||PadMenu)
    {
        if(Panneau==EPanneau::Jeu)OuvrirMenu(EPanneau::Pause);
        else FermerMenu();
        return;
    }
    if(Panneau==EPanneau::Quitter && PadRetour){FermerMenu();return;}
    auto Basculer=[&](EPanneau P)
    {
        if(Panneau==P)FermerMenu();else OuvrirMenu(P,Panneau==EPanneau::Pause);
    };
    if(Press(EKeys::F1)){Basculer(EPanneau::Aide);return;}
    if(Press(EKeys::M)||PadCarte){Basculer(EPanneau::Carte);return;}
    if(Press(EKeys::O)){Basculer(EPanneau::Options);return;}
    int32 Choix=-1;
    if(Press(EKeys::One)||Press(EKeys::NumPadOne))Choix=0;
    if(Press(EKeys::Two)||Press(EKeys::NumPadTwo))Choix=1;
    if(Press(EKeys::Three)||Press(EKeys::NumPadThree))Choix=2;
    if(Press(EKeys::Four)||Press(EKeys::NumPadFour))Choix=3;
    if(Choix>=0 && (Panneau==EPanneau::Jeu||Panneau==EPanneau::Carte))
    {
        Demarrer(Lyon::Etapes[Choix]);Informer(Lyon::Halte(Choix));return;
    }
    if((Panneau==EPanneau::Carte || Panneau==EPanneau::Pause) && Press(EKeys::F))
    {Survol(Panneau==EPanneau::Carte && GPS.Actif());return;}
    if(Panneau==EPanneau::Carte && GPS.Actif() && (Press(EKeys::T)||Press(EKeys::Gamepad_FaceButton_Left))){Teleporter();return;}
    if(Panneau==EPanneau::Carte && GPS.Actif() && (Press(EKeys::Enter)||PadOK)){Guider();return;}
    if(Panneau==EPanneau::Carte && Press(EKeys::Delete)){GPS.Effacer();return;}
    if(Panneau!=EPanneau::Jeu)
    {
        if(PadRetour||Press(EKeys::BackSpace)||Press(EKeys::RightMouseButton)){FermerMenu();return;}
        FVector2D P(-1.,-1.);
        if(Verification)P=CurseurEssai;
        const bool Souris=Verification?P.X>=0:Joueur->GetMousePosition(P.X,P.Y);
        if(Panneau==EPanneau::Carte && GPS.Cadre.bIsValid)
        {
            const bool Dedans=Souris && GPS.Cadre.IsInside(P);
            const int Molette=int(Press(EKeys::MouseScrollUp))-int(Press(EKeys::MouseScrollDown));
            if(!Souris && !Down(EKeys::LeftMouseButton))GPS.Presse=false;
            if(Dedans && Press(EKeys::MiddleMouseButton)){GPS.Cadrer(Libre?PositionLibre:Point);return;}
            if(Dedans && Molette && !GPS.Presse)
            {
                const auto Avant=GPS.Monde(P);
                const double Z=FMath::Clamp(GPS.Zoom*FMath::Pow(1.48,double(Molette)),.015,10.);
                GPS.Pixels*=Z/GPS.Zoom;GPS.Zoom=Z;
                GPS.Centre+=Avant-GPS.Monde(P);Manette=false;return;
            }
            if(Dedans && Press(EKeys::LeftMouseButton))
            {
                GPS.Ancre=P;GPS.Origine=GPS.Centre;
                GPS.Presse=true;GPS.Glisse=false;Manette=false;
            }
            if(GPS.Presse && Souris)
            {
                GPS.Glisse|=FVector2D::DistSquared(P,GPS.Ancre)>25.;
                if(GPS.Glisse)
                {
                    GPS.Centre=GPS.Origine-(P-GPS.Ancre)/GPS.Pixels;
                    GPS.Centre.X=FMath::Clamp(GPS.Centre.X,-22000.,22000.);
                    GPS.Centre.Y=FMath::Clamp(GPS.Centre.Y,-24000.,24000.);
                }
                if(!Down(EKeys::LeftMouseButton) || Joueur->WasInputKeyJustReleased(EKeys::LeftMouseButton))
                {
                    if(!GPS.Glisse && Dedans)
                    {
                        GPS.Effacer();
                        if(GPS.Calculer(Point,Voiture.Cap,GPS.Monde(P)))
                        {
                            Auto=false;
                            if(Down(EKeys::LeftShift)||Down(EKeys::RightShift))Teleporter();
                        }
                    }
                    GPS.Presse=false;
                }
                return;
            }
        }
        if(Souris)
        {
            const bool Bouge=DernierCurseur.X>=0 && FVector2D::DistSquared(P,DernierCurseur)>1.;
            DernierCurseur=P;
            const bool Clique=Press(EKeys::LeftMouseButton);
            if(Bouge||Clique)
            {
                Manette=false;
                for(int32 I=Cibles.Num()-1;I>=0;--I)if(Cibles[I].Rect.IsInside(P))
                {
                    const int Row=Cibles[I].Rang,Delta=Cibles[I].Delta;
                    if(Row<0)
                    {
                        if(Clique)
                        {
                            if(Row==-3)GPS.Effacer();
                            else if(Row==-4)GPS.Cadrer(Libre?PositionLibre:Point);
                            else if(Row==-5)Survol(true);
                            else if(Row==-6)Guider();
                            else if(Row==-7)Teleporter();
                            else if(Row==-2)Valider();
                            else FermerMenu();
                        }
                        return;
                    }
                    Selection=Row;
                    if(Clique){Valider(Delta?Delta:1);return;}
                    break;
                }
            }
        }
        int V=int(Press(EKeys::Down)||Press(EKeys::S)||Press(EKeys::Gamepad_DPad_Down))-
              int(Press(EKeys::Up)||Press(EKeys::Z)||Press(EKeys::W)||Press(EKeys::Gamepad_DPad_Up));
        int L=int(Press(EKeys::Right)||Press(EKeys::D)||Press(EKeys::Gamepad_DPad_Right))-
              int(Press(EKeys::Left)||Press(EKeys::Q)||Press(EKeys::A)||Press(EKeys::Gamepad_DPad_Left));
        const int W=int(Press(EKeys::MouseScrollUp))-int(Press(EKeys::MouseScrollDown));
        const float LX=Stick(EKeys::Gamepad_LeftX),LY=Stick(EKeys::Gamepad_LeftY);
        // Répétition unique pour les flèches, la croix et le stick. Jamais sur une validation.
        const bool AxeHorizontal=FMath::Abs(LX)>FMath::Abs(LY);
        const int TenuV=int(Down(EKeys::Down)||Down(EKeys::Gamepad_DPad_Down)||(!AxeHorizontal && LY<-.57f))-
                        int(Down(EKeys::Up)||Down(EKeys::Gamepad_DPad_Up)||(!AxeHorizontal && LY>.57f));
        const int TenuL=int(Down(EKeys::Right)||Down(EKeys::Gamepad_DPad_Right)||(AxeHorizontal && LX>.57f))-
                        int(Down(EKeys::Left)||Down(EKeys::Gamepad_DPad_Left)||(AxeHorizontal && LX<-.57f));
        const int Code=TenuV?TenuV:2*TenuL;
        const bool Repeter=Panneau==EPanneau::Options && ((Selection>=int32(EOption::Stick) && Selection<=int32(EOption::Souris)) ||
            (Selection>=int32(EOption::Champ) && Selection<=int32(EOption::Taille)));
        if(Code && (Code!=ToucheMenu || Horloge>=RelanceMenu))
        {
            if(TenuV)V=TenuV;
            else if(Code!=ToucheMenu || Repeter || Panneau==EPanneau::Carte || Panneau==EPanneau::Aide)L=TenuL;
            RelanceMenu=Horloge+(Code!=ToucheMenu?.37:TenuV?.124:.085);
        }
        ToucheMenu=Code;
        if(Panneau==EPanneau::Options && W)
        {
            if(Selection!=int32(EOption::Ecran))L=W;
        }
        else V-=W;
        if(Panneau==EPanneau::Aide || Panneau==EPanneau::Carte || Panneau==EPanneau::Quitter){V+=L;L=0;}
        if(V){Selection=(NombreChoix()+Selection+FMath::Clamp(V,-1,1))%NombreChoix();if(Panneau==EPanneau::Aide)PageAide=Selection;}
        if(L && ((Panneau==EPanneau::Options && Selection!=int32(EOption::Reinitialiser)) || (Panneau==EPanneau::Pause && Selection==2)))Valider(L);
        else if(Press(EKeys::Enter)||Press(EKeys::SpaceBar)||PadOK)Valider();
        return;
    }
    const bool Fourviere=Press(EKeys::F6);
    if(Fourviere || Press(EKeys::F7))
    {
        Libre=true;Auto=false;Retro=false;Champ=57;
        PositionLibre=Fourviere?FVector(-1314,-750,136):FVector(-1402,90,102);
        RotationLibre=(FVector(1110,-690,35)-PositionLibre).Rotation();
        VecteurLibre=FVector::ZeroVector;BlocageSouris=2;
        Attente=true;Chargement=0;MaxAttente=1;
        Informer(Fourviere?TEXT("Fourvière   •   F pour revenir"):TEXT("Jardin des Curiosités   •   F pour revenir"));
        return;
    }
    if(Press(EKeys::H))Interface=!Interface;
    if(Press(EKeys::T)||Press(EKeys::Gamepad_DPad_Right))ChangerHeure(Ville->Jour+1);
    if(Press(EKeys::V))
    {
        ChangerReference();
        Informer(Ville->EstPhoto()?TEXT("Photomaillage 2023  •  Conduite suspendue"):TEXT("Retour à la reconstruction"));
        return;
    }
    if(Press(EKeys::R)||PadRetour){Teleporter(true);return;}
    if(Press(EKeys::C)||PadVue)
    {
        if(Libre)Attente=true;
        ChangerVue(Vue+(Down(EKeys::LeftShift)?-1:1));
    }
    if(Press(EKeys::F)||Press(EKeys::Gamepad_DPad_Up))
    {
        Survol();
    }
    if(Press(EKeys::B) && !Libre && !Ville->EstPhoto())
    {
        if(GPS.Actif() || FVector::Dist2D(Axe[Index],Point)>22.){Informer(TEXT("Hors du parcours automatique   •   Conduite manuelle"));return;}
        Auto=!Auto;Informer(Auto?TEXT("Suivi du parcours  •  Freiner pour reprendre"):TEXT("Conduite libre"));
    }
    SuivrePointeur(Dt);
}
