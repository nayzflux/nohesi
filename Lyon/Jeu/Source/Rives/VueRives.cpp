#include "RivesMode.h"
#include "Conducteur.h"
#include "MondeRives.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"

namespace
{
double AxeFiltre(double V,double Seuil)
{
    const double A=FMath::Clamp((FMath::Abs(V)-Seuil)/(1.-Seuil),0.,1.);
    return FMath::Sign(V)*A*(.45+.55*A);
}
}
void ARivesMode::SuivrePointeur(float Dt)
{
    auto Press=[&](FKey K){return Joueur->WasInputKeyJustPressed(K);};
    auto Down=[&](FKey K){return Joueur->IsInputKeyDown(K);};
    auto Stick=[&](FKey K){return double(Joueur->GetInputAnalogKeyState(K));};
    const bool AvantRetro=Retro;
    Retro=!Libre && (Down(EKeys::LeftShift)||Down(EKeys::Gamepad_RightShoulder));
    if(AvantRetro!=Retro && Joueur->PlayerCameraManager)Joueur->PlayerCameraManager->SetGameCameraCutThisFrame();
    const int Cran=int(Press(EKeys::MouseScrollUp))-int(Press(EKeys::MouseScrollDown));
    const bool Centre=Press(EKeys::MiddleMouseButton)||Press(EKeys::Gamepad_RightThumbstick)||Press(EKeys::X);
    double DX=0,DY=0;
    Joueur->GetInputMouseDelta(DX,DY);
    // La souris fournit un déplacement par image. Une manette donne une vitesse angulaire.
    if(BlocageSouris>0){DX=DY=0;--BlocageSouris;}
    const bool Clic=Down(EKeys::RightMouseButton);
    const bool Direct=(Vue==1 || Vue==2) && Pref.RegardDirect!=0;
    const bool Souris=Libre||Clic||Direct;
    const double SX=AxeFiltre(Stick(EKeys::Gamepad_RightX),.13);
    const double SY=AxeFiltre(Stick(EKeys::Gamepad_RightY),.13);
    const double Gain=Pref.Sensibilite*.01*(Libre?.152:.123)*(Libre?Champ/75.:1.);
    const double H=(Souris?DX*Gain:0.)+SX*Dt*147.;
    const double V=((Souris?DY*Gain:0.)+SY*Dt*102.)*(Pref.Inversion?-1.:1.);
    if(Libre)
    {
        if(Centre)
        {
            FVector Cible=Point+FVector(0,0,.94)-PositionLibre;
            if(Cible.Size()>2.)RotationLibre=Cible.Rotation();
            else RotationLibre=FRotator(-4.,FMath::RadiansToDegrees(Voiture.Cap),0.);
        }
        RotationLibre.Yaw=FMath::UnwindDegrees(RotationLibre.Yaw+H);
        RotationLibre.Pitch=FMath::Clamp(RotationLibre.Pitch+V,-89.5,89.5);
        RotationLibre.Roll=0.;
        if(Clic)Champ=FMath::Clamp(Champ-Cran*4.f,20.f,108.f);
        else if(Cran || Press(EKeys::Gamepad_DPad_Left) || Press(EKeys::Gamepad_DPad_Down))
            VitesseLibre=FMath::Clamp(VitesseLibre*FMath::Pow(1.34,Cran+int(Press(EKeys::Gamepad_DPad_Left))-int(Press(EKeys::Gamepad_DPad_Down))),.35,145.);
        const double Accel=Down(EKeys::LeftShift)||Down(EKeys::Gamepad_RightShoulder)?4.:Down(EKeys::LeftAlt)||Down(EKeys::Gamepad_LeftShoulder)?.18:1.;
        const double Longi=int(Down(EKeys::Z)||Down(EKeys::W)||Down(EKeys::Up))-int(Down(EKeys::S)||Down(EKeys::Down))+AxeFiltre(Stick(EKeys::Gamepad_LeftY),.14);
        const double Lat=int(Down(EKeys::D)||Down(EKeys::Right))-int(Down(EKeys::A)||Down(EKeys::Q)||Down(EKeys::Left))+AxeFiltre(Stick(EKeys::Gamepad_LeftX),.14);
        const double Vert=int(Down(EKeys::SpaceBar)||Down(EKeys::E))-int(Down(EKeys::LeftControl))-Stick(EKeys::Gamepad_LeftTriggerAxis)+Stick(EKeys::Gamepad_RightTriggerAxis);
        auto But=Longi*RotationLibre.Vector()+Lat*FRotationMatrix(RotationLibre).GetScaledAxis(EAxis::Y)+Vert*FVector::UpVector;
        But=But.GetClampedToMaxSize(1.)*VitesseLibre*Accel;
        // Intégrale exacte du lissage exponentiel, pour que le freinage ne dépende pas du nombre d'images.
        const double Tau=But.IsNearlyZero()?.026:.042;
        const double D=FMath::Min(double(Dt),.08);
        const double K=1.-FMath::Exp(-D/Tau);
        PositionLibre+=But*D+(VecteurLibre-But)*Tau*K;
        VecteurLibre+=(But-VecteurLibre)*K;
        if(VecteurLibre.SizeSquared()<.00001)VecteurLibre=FVector::ZeroVector;
        return;
    }
    if(Vue==1)
    {
        const int Av=int(Press(EKeys::Home))-int(Press(EKeys::End));
        const int Haut=int(Press(EKeys::PageUp))-int(Press(EKeys::PageDown));
        if(Cran || Av || Haut)
        {
            Pref.ChampSiege=FMath::Clamp(Pref.ChampSiege-Cran*2,65,112);
            Pref.Avance=FMath::Clamp(Pref.Avance+Av,-14,13);
            Pref.Hauteur=FMath::Clamp(Pref.Hauteur+Haut,-9,10);
            Informer(FString::Printf(TEXT("Champ %d°    /    Siège %+d cm    /    Hauteur %+d cm"),Pref.ChampSiege,Pref.Avance,Pref.Hauteur));
        }
    }
    else if(Vue==0||Vue==3)Zoom=FMath::Clamp(Zoom-.09*Cran,.66,1.7);
    if(Centre)Recentre=true;
    if(!Retro && !Centre && (FMath::Abs(H)>.0001||FMath::Abs(V)>.0001))
    {
        Recentre=false;DernierRegard=Horloge;
        Regard.Yaw=FMath::UnwindDegrees(Regard.Yaw+H);
        if(Vue==1||Vue==2)Regard.Yaw=FMath::Clamp(Regard.Yaw,Vue==1?-119.:-95.,Vue==1?119.:95.);
        Regard.Pitch=FMath::Clamp(Regard.Pitch+V,Vue==1?-56.:-47.,Vue==1?52.:32.);
    }
    if(Recentre || (!Direct && !Clic && Horloge-DernierRegard>.18))
    {
        const double K=FMath::Exp(-double(Dt)*(Recentre?19.:8.));
        Regard.Yaw*=K;Regard.Pitch*=K;
        if(Regard.IsNearlyZero(.08)){Regard=FRotator::ZeroRotator;Recentre=false;}
    }
}

void ARivesMode::Orienter(float Dt)
{
    const FRotator Rotation=Pilote->GetActorRotation();
    FVector CameraPos;
    FRotator Angle;
    float Fov=72.f;
    if(Libre)
    {
        CameraPos=PositionLibre;Angle=RotationLibre;Fov=Champ;
    }
    else if(Vue==1 || Vue==2)
    {
        const auto Transfo=Pilote->GetActorTransform();
        const FRotator Corps=Pilote->RotationCaisse();
        const double Az=FMath::DegreesToRadians(Regard.Yaw);
        // Le cou pivote en retrait des yeux, avec une excursion latérale limitée.
        FVector Oeil=Vue==1?FVector(-.10+.01*Pref.Avance+.08*(FMath::Cos(Az)-1.),-.375+.067*FMath::Sin(Az),1.151+.01*Pref.Hauteur):FVector(.946,0,1.013);
        if(Retro)Oeil=FVector(-2.20,0.,1.09);
        CameraPos=Point+FVector(0,0,.006)+Transfo.TransformVectorNoScale(Corps.RotateVector(Oeil));
        FRotator Tete=Retro?FRotator(-5.,180.,0.):FRotator(Vue==1?-4.1:-4.3,0.,0.)+Regard;
        FRotator Mouvement=Corps;
        Mouvement.Roll*=.50;Mouvement.Pitch*=.63;
        Angle=(Rotation.Quaternion()*Mouvement.Quaternion()*Tete.Quaternion()).Rotator();
        Fov=Retro?79.f:Vue==1?float(Pref.ChampSiege):80.f;
    }
    else if(Vue==4)
    {
        CameraPos=FVector(-50,-14,62);
        Angle=(FVector(-193,-221,22)-CameraPos).Rotation();Fov=68.f;
    }
    else if(Vue==5)
    {
        CameraPos=FVector(-91,-25,7.3);
        Angle=(FVector(-142,-122,10)-CameraPos).Rotation();Fov=76.f;
    }
    else
    {
        const FRotator Voulue(Rotation.Pitch*.7,Rotation.Yaw,0.);
        double Facteur=1.-FMath::Exp(-12.*double(Dt));
        if(Premier)VueSuivi=Voulue;
        else VueSuivi=(VueSuivi+(Voulue-VueSuivi).GetNormalized()*Facteur).GetNormalized();
        const bool Tourner=FMath::Abs(Regard.Yaw)>.2 || FMath::Abs(Regard.Pitch)>.2 || Retro;
        FRotator RotationCam=VueSuivi+Regard;
        if(Retro)RotationCam=VueSuivi+FRotator(0.,180.,0.);
        if(Vue==6)RotationCam=Rotation+FRotator(0,148.,0.);
        double L=Vue==3?15.6:Vue==6?6.7:7.6;
        double H=Vue==3?7.2:Vue==6?1.02:2.74;
        FRotator Fixe=Vue==6?Rotation:VueSuivi;
        // La caméra orbite autour du véhicule. Empêcher la traversée du sol à forte élévation.
        CameraPos=Point+FVector(0,0,1.+(H-1.)*Zoom)-RotationCam.Vector()*(L*Zoom);
        if(Tourner && Vue!=6)
        {
            CameraPos.Z=FMath::Max(CameraPos.Z,Point.Z+.46);
            auto Surface=Ville->Sol(CameraPos.X,CameraPos.Y,Point.Z);
            if(Surface.Trouve)CameraPos.Z=FMath::Max(CameraPos.Z,Surface.H+.36);
        }
        double Centrage=Retro?1.:FMath::Clamp((FMath::Abs(Regard.Yaw)+FMath::Abs(Regard.Pitch))/37.,0.,1.);
        FVector Cible=Point+FVector(0,0,Vue==6?.85:.86+.12*Centrage)+Fixe.Vector()*(Vue==6?.2:(Vue==3?6.:3.45)*(1.-Centrage));
        Angle=(Cible-CameraPos).Rotation();
        Fov=Vue==6?54.f:float(67.5+FMath::Clamp(FMath::Abs(Voiture.Vitesse)*.32,0.,10.));
    }
    Premier=false;
    Pilote->Camera->SetWorldLocationAndRotation(CameraPos*100.,Angle);
    Pilote->Camera->SetFieldOfView(Fov);
}
