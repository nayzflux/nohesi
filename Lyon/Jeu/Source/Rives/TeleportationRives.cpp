#include "RivesMode.h"
#include "MondeRives.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/PlayerController.h"

void ARivesMode::Teleporter(bool Rappel)
{
    if(Transfert || (!Rappel && !GPS.Actif()))return;
    if(Rappel && !DernierSaut){Demarrer(Reprise);return;}
    CibleSaut=Rappel?PointRappel:GPS.Trajet.Last();
    CapSaut=Rappel?CapRappel:GPS.CapArrivee;
    if(Ville->EstPhoto())ChangerReference();
    Libre=Auto=Retro=Recentre=false;
    VecteurLibre=FVector::ZeroVector;
    if(Panneau!=EPanneau::Jeu)OuvrirMenu(EPanneau::Jeu);
    Transfert=Attente=AttendreRelachement=true;
    MaxAttente=1;Chargement=0;BlocageSouris=2;
    // Charger la zone avant de changer la position physique du véhicule.
    // Les coordonnées de départ restent valides en cas d'échec.
}
bool ARivesMode::PoserVoiture()
{
    const FVector2D Avant(FMath::Cos(CapSaut),FMath::Sin(CapSaut)),Droite(-Avant.Y,Avant.X);
    const FVector2D Origine(CibleSaut);
    // En carrefour ou sur une voie avec terre-plein, tester d'abord les positions proches.
    for(double Longi:{0.,-2.5,2.5,-5.,5.,-8.,8.,-12.,12.,-18.,18.,-24.,24.})
    for(double Lateral:{0.,1.45,-1.45,2.9,-2.9,4.35,-4.35})
    {
        const auto P=Origine+Avant*Longi+Droite*Lateral;
        const auto Centre=Ville->Sol(P.X,P.Y,CibleSaut.Z);
        if(!Centre.Trouve || !Centre.Route)continue;
        bool OK=true;
        for(double K:{-1.42,0.,1.42})
            if(Ville->Contact(P+Avant*K,Centre.H,1.02).Profondeur>0){OK=false;break;}
        if(!OK)continue;
        double H[4];
        for(int I=0;I<4;++I)
        {
            const auto XY=P+Avant*(I<2?1.425:-1.425)+Droite*(I%2?.81:-.81);
            auto Appui=Ville->Sol(XY.X,XY.Y,Centre.H);
            if(!Appui.Trouve || !Appui.Route || FMath::Abs(Appui.H-Centre.H)>.48){OK=false;break;}
            H[I]=Appui.H;
        }
        if(!OK || FMath::Abs(H[0]-H[1])>.23 || FMath::Abs(H[2]-H[3])>.23)continue;
        Altitude=(H[0]+H[1]+H[2]+H[3])*.25;
        Pente=FMath::Atan2(H[0]+H[1]-H[2]-H[3],5.7);
        Devers=FMath::Atan2(H[0]+H[2]-H[1]-H[3],3.24);
        Point=FVector(P,Altitude);Route=true;
        Voiture=Lyon::FConduite();
        Voiture.X=P.X;Voiture.Y=P.Y;Voiture.Cap=CapSaut;
        Index=Proche(Point,0,Axe.Num()-1);Progression=Abscisses[Index];
        PointRappel=Point;CapRappel=CapSaut;DernierSaut=true;
        Regard=FRotator::ZeroRotator;Premier=true;GPS.Effacer();
        if(Joueur->PlayerCameraManager)Joueur->PlayerCameraManager->SetGameCameraCutThisFrame();
        Informer(TEXT("Voiture placée sur la chaussée"));
        UE_LOG(LogTemp,Display,TEXT("LYON_TELEPORT | %s, écart %.1f m, cap %.1f"),*Point.ToString(),FVector2D::Distance(P,Origine),FMath::RadiansToDegrees(CapSaut));
        return true;
    }
    UE_LOG(LogTemp,Display,TEXT("LYON_TELEPORT | Aucun emplacement libre près de %s"),*CibleSaut.ToString());
    return false;
}
