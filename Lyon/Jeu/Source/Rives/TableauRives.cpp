#include "TableauRives.h"
#include "GraphismeRives.h"
#include "RivesMode.h"
#include "MondeRives.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "Engine/Font.h"

void ATableauRives::DrawHUD()
{
    Super::DrawHUD();
    auto* M=GetWorld()->GetAuthGameMode<ARivesMode>();
    if(!Canvas || !M || !M->Ville || M->Test || M->Axe.Num()<4 || Canvas->SizeX<=0 || Canvas->SizeY<=0)return;
    M->Cibles.Reset();
    if(M->Panneau==EPanneau::Jeu && !M->Interface && (!M->Attente || M->Capture))return;
    if(!Lu)
    {
        Police=LoadObject<UFont>(nullptr,TEXT("/Engine/EngineFonts/Roboto.Roboto"));
        if(!Police)Police=GEngine->GetLargeFont();
        Plan.Charger();Lu=true;
    }
    if(!Police)return;
    if(!M->Attente && !M->Libre && (M->Panneau==EPanneau::Jeu || M->Panneau==EPanneau::Pause))
    {
        if(FVector::Dist2D(M->Axe[M->Index],M->Point)<=22.)
        {
            Adresse=M->Progression<445.?Lyon::Halte(0):M->Progression<562.?Lyon::Halte(1):M->Progression<640.?TEXT("Place Antonin-Jutard"):M->Progression<850.?Lyon::Halte(2):M->Progression<927.?TEXT("Quai Jules-Courmont"):M->Progression<1145.?Lyon::Halte(3):TEXT("Place Bellecour");
            DateAdresse=-1.;
        }
        else if(DateAdresse<0. || DateAdresse<M->Horloge-.35 || FVector::Dist2D(PointAdresse,M->Point)>12.)
        {
            PointAdresse=M->Point;
            Plan.Chercher(FVector2D(PointAdresse),60.,Quartier);
            Adresse=Plan.Identifier(PointAdresse,M->Voiture.Cap,Quartier);
            if(Adresse.IsEmpty())Adresse=TEXT("Métropole de Lyon");
            DateAdresse=M->Horloge;
        }
    }
    Lyon::FDessin D(Canvas,Police,*M);
    if(M->Panneau!=EPanneau::Jeu)Panneau(D,*M);
    else if(M->Attente)Chargement(D,*M);
    else Instruments(D,*M);
}
void ATableauRives::Chargement(Lyon::FDessin& D,ARivesMode& M)
{
    using namespace Lyon;
    using P=EPolice;
    D.Gradient(0,0,D.W,D.H,RVB(0x06121c),RVB(0x123443));
    PlanVille(D,M,D.W*.30f,0,D.W*.7f,D.H,false);
    D.Gradient(0,0,D.W*.31f,D.H,RVB(0x081721),RVB(0x081721));
    D.Gradient(D.W*.31f,0,D.W*.59f,D.H,RVB(0x081721),RVB(0x081721,.46f));
    D.Gradient(D.W*.90f,0,D.W*.1f,D.H,RVB(0x081721,.46f),RVB(0x081721,.46f));
    D.Logo(86,78,1.15f,Turquoise);
    D.Texte(146,82,TEXT("R I V E S"),20,Blanc,P::Gras);
    D.Texte(84,D.H*.44f,TEXT("LYON"),125,Blanc,P::Chiffre);
    D.Texte(90,D.H*.44f+100,TEXT("Gambetta   /   Guillotière   /   Bellecour"),24,Or,P::Gras);
    D.Texte(90,D.H-150,M.Ville->EstPhoto()?TEXT("Ouverture du relevé 3D"):TEXT("Chargement de la ville"),20,Blanc,P::Gras);
    D.Texte(620,D.H-150,FString::Printf(TEXT("%.0f %%"),M.Chargement*100.),18,Turquoise,P::Gras,1);
    D.Cadre(90,D.H-118,530,5,RVB(0x264452),2);
    D.Cadre(90,D.H-118,530*M.Chargement,5,Turquoise,2);
    D.Texte(90,D.H-73,TEXT("F1   Commandes        M   Parcours        Échap   Pause"),16,Moyen);
    M.Cibles.Reset();
}
void ATableauRives::Instruments(Lyon::FDessin& D,ARivesMode& M)
{
    using namespace Lyon;
    using P=EPolice;
    const bool Photo=M.Ville->EstPhoto(), Vol=M.Libre;
    bool Simple=Vol||Photo;
    const float Marge=39;
    const auto& V=M.Voiture;
    if(!Simple)
    {
        // La carte suit le cap du véhicule. L'indice de progression ne guide que sur l'axe levé.
        const bool Interieur=M.Vue==1 && !M.Retro;
        const bool Compact=M.Pref.Disposition==2 || M.Pref.Disposition==3 || (Interieur && M.Pref.Disposition==0);
        const bool Observation=Interieur && (FMath::Abs(M.Regard.Yaw)>22. || FMath::Abs(M.Regard.Pitch)>12.);
        const bool Navigation=!M.Retro && !Observation && M.Pref.Disposition!=3;
        if(Navigation)
        {
            const float X=Marge,L=Compact?277:311,H=Compact?83:143;
            const float Bas=Interieur?FMath::Clamp(D.H*.206f-H-56.f,12.f,Marge):Marge;
            const float Y=D.H-Bas-H-56;
            D.Cadre(X-2,Y-2,L+4,H+61,RVB(0x06131f,.90f),13);
            D.Cadre(X,Y,L,H+57,Opacite(Fond,.88f),11);
            PlanVille(D,M,X+5,Y+5,L-10,H-5,true);
            D.Gradient(X+5,Y+H-24,L-10,25,Opacite(Fond,0),Fond,true);
            D.Cadre(X+17,Y+H+9,3,36,Or,1.5f);
            D.Texte(X+32,Y+H+15,Adresse,20,Blanc,P::Gras,0,L-47);
            const bool EnRoute=FVector::Dist2D(M.Axe[M.Index],M.Point)<22.;
            const float Reste=FMath::Max(0.,M.Longueur-M.Progression);
            FString Etape=!EnRoute?TEXT("Conduite libre"):Reste<9?TEXT("Arrivée à Bellecour"):FString::Printf(TEXT("Bellecour    •    %.0f m"),Reste);
            if(M.GPS.Actif())Etape=TEXT("Destination   •   ")+M.GPS.Mesure();
            D.Texte(X+32,Y+H+38,Etape,15,M.GPS.Actif()?Turquoise:Moyen);
            D.Texte(X+L-18,Y+H+38,M.Manette?TEXT("VIEW"):TEXT("M"),14,Or,P::Gras,1);
        }
        const float Pleine=FMath::Clamp(V.Rpm/8000.,0.,1.);
        const auto Aiguille=Pleine>.82?Corail:Or;
        const FString Rapport=V.Rapport<0?TEXT("R"):FString::Printf(TEXT("D%d"),V.Rapport);
        const FString Vitesse=FString::FromInt(int32(FMath::RoundToInt(FMath::Abs(V.Vitesse)*3.6)));
        if(Compact || M.Retro)
        {
            const float X=D.W-Marge-203,Y=D.H-Marge-94;
            D.Cadre(X,Y,203,94,Opacite(Encre,.86f),13);
            D.Texte(X+104,Y+40,Vitesse,57,Blanc,P::Chiffre,1,92);
            D.Texte(X+119,Y+52,TEXT("km/h"),16,Moyen,P::Gras);
            D.Cadre(X+119,Y+15,41,23,Aiguille,6);
            D.Texte(X+139,Y+26,Rapport,16,Encre,P::Gras,.5);
            for(int K=0;K<24;++K)
            {
                const bool Allume=K<Pleine*24.f;
                D.Cadre(X+18+7*K,Y+75,5,7,K>19?(Allume?Corail:RVB(0x854643)):(Allume?Aiguille:RVB(0x435969)),1.f);
            }
            if(M.FreinMain || M.Auto)
            {
                D.Cadre(X+49,Y-38,154,29,M.FreinMain?Corail:Turquoise,7);
                D.Texte(X+126,Y-24,M.FreinMain?TEXT("FREIN À MAIN"):TEXT("SUIVI AUTO"),14,Encre,P::Gras,.5);
            }
        }
        else
        {
            // Compte-tours, rapport et vitesse. Les graduations sont dessinées à la définition de sortie.
            const V2 O(D.W-Marge-108,D.H-146);
            const float Alpha=136.f,Beta=404.f;
            D.Disque(O,106,Opacite(Encre,.80f));
            D.Anneau(O,105,1.3f,0,360,Opacite(Blanc,.30f));
            D.Anneau(O,96,7,Alpha,Beta,RVB(0x415767,.88f));
            D.Anneau(O,96,7,Alpha+(Beta-Alpha)*.84f,Beta,RVB(0xa84643));
            D.Anneau(O,96,7,Alpha,Alpha+(Beta-Alpha)*Pleine,Aiguille);
            for(int I=0;I<=32;++I)
            {
                double Angle=Alpha+I*(Beta-Alpha)/32.;
                const auto U=Direction(Angle);
                D.Trait(O+U*(I%4==0?81.:87.),O+U*90.,I%4==0?2.1:1.,I>=27?Corail:Opacite(Blanc,I%4==0?.87f:.58f));
            }
            const auto U=Direction(Alpha+(Beta-Alpha)*Pleine);
            D.Trait(O+U*80.,O+U*102.,3.2f,Blanc);
            D.Cadre(O.X-23,O.Y-74,46,26,Opacite(Aiguille,.97f),7);
            D.Texte(O.X,O.Y-61,Rapport,19,Encre,P::Gras,.5f);
            D.Texte(O.X-1,O.Y-5,Vitesse,78,Blanc,P::Chiffre,.5f,148);
            D.Texte(O.X,O.Y+40,TEXT("km/h"),17,Moyen,P::Gras,.5f);
            D.Texte(O.X,O.Y+68,FString::Printf(TEXT("%d tr/min"),int32(FMath::RoundToInt(V.Rpm/50.))*50),14,Moyen,P::Gras,.5f);
            D.Cadre(O.X-39,O.Y+84,37,4,RVB(0x425366),2);
            D.Cadre(O.X+2,O.Y+84,37,4,RVB(0x425366),2);
            D.Cadre(O.X-2-37*M.FreinAffiche,O.Y+84,37*M.FreinAffiche,4,Corail,2);
            D.Cadre(O.X+2,O.Y+84,37*M.GazAffiche,4,Turquoise,2);
            if(M.FreinMain || M.Auto)
            {
                D.Cadre(O.X-77,O.Y-145,154,29,M.FreinMain?Corail:Turquoise,7);
                D.Texte(O.X,O.Y-131,M.FreinMain?TEXT("FREIN À MAIN"):TEXT("SUIVI AUTO"),14,Encre,P::Gras,.5);
            }
        }
    }
    if(Simple)
    {
        D.Cadre(40,38,Photo?368:302,71,Opacite(Encre,.89f),10);
        D.Logo(56,68,.93f,Photo?Or:Turquoise);
        D.Texte(104,60,Photo?TEXT("Photomaillage 2023"):TEXT("Caméra libre"),21,Blanc,P::Gras);
        FString SousTitre=Vol?FString::Printf(TEXT("%.1f m/s    •    Champ %.0f°"),M.VitesseLibre,M.Champ):TEXT("Conduite suspendue");
        D.Texte(104,87,SousTitre,16,Moyen);
        FString Aide=Vol?(M.Manette?TEXT("Stick G   Vol     LT / RT   Hauteur     Haut   Retour"):TEXT("Molette   Vitesse       Maj   Accélérer       Alt   Ralentir       Espace / Ctrl   Hauteur       F   Retour")):TEXT("F   Caméra libre");
        if(Photo)Aide+=TEXT("       V   Revenir au jeu");
        const float Long=D.Mesurer(Aide,16,P::Gras)+44;
        D.Cadre((D.W-Long)*.5f,D.H-85,Long,45,Opacite(Encre,.88f),10);
        D.Texte(D.W*.5f,D.H-63,Aide,16,Blanc,P::Gras,.5);
    }
    if(!Simple && M.Horloge<15. && !M.Retro && !M.Auto)
    {
        D.Cadre(40,37,381,43,Opacite(Encre,.82f),9);
        D.Logo(57,55,.77f,Turquoise);
        D.Texte(99,58,M.Manette?TEXT("Menu   •   Commandes"):TEXT("Échap   Pause     F   Vol libre     M   Carte"),16,Blanc,P::Gras);
    }
    if(M.Horloge<M.FinMessage && !Simple)
    {
        float L=FMath::Min(D.W-70.f,D.Mesurer(M.Message,18,P::Gras)+48);
        D.Cadre((D.W-L)*.5f,45,L,46,Opacite(Encre,.9f),10);
        D.Texte(D.W*.5f,68,M.Message,18,Blanc,P::Gras,.5,L-24);
    }
}
