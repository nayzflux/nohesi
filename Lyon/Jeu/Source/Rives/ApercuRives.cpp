#include "TableauRives.h"
#include "GraphismeRives.h"
#include "RivesMode.h"

// Un aperçu par famille. Les valeurs sont lues dans les réglages réellement appliqués.
void ATableauRives::Apercu(Lyon::FDessin& D,ARivesMode& M,float X,float Y,float L,const TCHAR* Titre)
{
    using namespace Lyon;
    using P=EPolice;
    const auto O=EOption(M.Selection);
    const auto& R=M.Pref;
    struct Notice {const TCHAR* Rubrique;const TCHAR* A;const TCHAR* B;};
    static constexpr Notice Aide[]={
        {TEXT("CONDUITE"),TEXT("Le profil règle la rapidité du braquage et du rappel."),TEXT("Souple facilite les petits écarts. Vive accélère les corrections.")},
        {TEXT("CONDUITE"),TEXT("Relâche le stick gauche. Le point doit rester dans la zone."),TEXT("Augmente le seuil si la voiture dévie toute seule.")},
        {TEXT("CAMÉRA"),TEXT("La sensibilité agit sur le regard et le survol."),TEXT("Recentrer avec X ou le bouton du milieu.")},
        {TEXT("CAMÉRA"),TEXT("En mode normal, lever la souris relève le regard."),TEXT("Ce réglage s’applique aussi au stick droit.")},
        {TEXT("CAMÉRA"),TEXT("Regard libre suit la souris en continu dans le cockpit."),TEXT("Avec Clic droit, relâcher le bouton recentre la vue.")},
        {TEXT("POSITION DE CONDUITE"),TEXT("Un champ large rend les rétroviseurs plus visibles."),TEXT("Dans le cockpit, la molette ajuste aussi le champ.")},
        {TEXT("POSITION DE CONDUITE"),TEXT("La hauteur déplace le regard par pas de 1 cm."),TEXT("Raccourcis en roulant   •   Page haut et Page bas")},
        {TEXT("POSITION DE CONDUITE"),TEXT("Avancer rapproche le volant et les compteurs."),TEXT("Raccourcis en roulant   •   Début et Fin")},
        {TEXT("INTERFACE"),TEXT("Les instruments changent de taille. Les menus restent fixes."),TEXT("H masque ou réaffiche les instruments en conduite.")},
        {TEXT("IMAGE"),TEXT("Seule la scène 3D change de définition avant le lissage."),TEXT("Le texte et les instruments gardent la netteté de l’écran.")},
        {TEXT("IMAGE"),TEXT("Les glaces visibles montrent la route en temps réel."),TEXT("Une fréquence plus basse réduit la charge graphique.")},
        {TEXT("INTERFACE"),TEXT("Automatique allège les instruments dans le cockpit."),TEXT("Le regard latéral dégage la vue sur les rétroviseurs.")},
        {TEXT("IMAGE"),TEXT("Le plein écran sans bordure suit la définition du bureau."),TEXT("La fenêtre peut être redimensionnée librement.")},
        {TEXT("PRÉFÉRENCES"),TEXT("Rétablir les réglages de conduite, de caméra et d’image."),TEXT("Le mode de fenêtre et la position de la voiture sont conservés.")}
    };
    static_assert(UE_ARRAY_COUNT(Aide)==int(EOption::Nombre));
    const auto& N=Aide[M.Selection];
    const auto FondClair=RVB(0x152b3b),Piste=RVB(0x3d5769);
    const V2 Centre(X+L*.5,Y+245);
    D.Cadre(X,Y,L,550,Opacite(Fond,.96f),20);
    D.Cadre(X+36,Y+34,3,15,Turquoise,1);
    D.Texte(X+50,Y+41,N.Rubrique,15,Turquoise,P::Gras);
    D.Texte(X+36,Y+93,Titre,34,Blanc,P::Gras,0,L-72);
    D.Cadre(X+36,Y+140,L-72,210,FondClair,11);
    FString Valeur=R.Valeur(O);
    if(O==EOption::Ecran)Valeur=M.PleinEcran()?TEXT("Plein écran"):TEXT("Fenêtre");
    if(O==EOption::Reinitialiser)Valeur=TEXT("Valider pour rétablir");
    if(O==EOption::Profil)
    {
        const double G=X+72,Largeur=L-144,Base=Y+310;
        for(int I=0;I<=4;++I)D.Trait({G,Base-I*32.},{G+Largeur,Base-I*32.},1.,Piste);
        for(int J=0;J<4;++J)
        {
            if(R.Direction==J)continue;
            FConduite V;
            V.DirectionProfil=J==3?R.Direction:J;
            V2 Avant(G,Base);
            for(int K=1;K<=84;++K)
            {
                V.Avancer(1./240.,0,0,1.,false,0,0,M.Manette);
                V2 Pos(G+Largeur*K/84.,Base-126.*FMath::RadiansToDegrees(V.Angle)/32.);
                D.Trait(Avant,Pos,J==3?3.5:1.75,J==3?Or:Froid);
                Avant=Pos;
            }
        }
        D.Texte(G,Y+168,TEXT("Braquage à l’arrêt"),15,Moyen,P::Gras);
        D.Texte(G,Y+328,TEXT("0 ms"),14,Moyen);
        D.Texte(G+Largeur,Y+328,TEXT("350 ms"),14,Moyen,P::Texte,1);
    }
    else if(O==EOption::Stick)
    {
        double W=L*.5-77;
        D.Cadre(Centre.X-W,Centre.Y-4,2*W,8,Piste,4);
        D.Cadre(Centre.X-W*R.Zone*.01,Centre.Y-27,W*R.Zone*.02,54,Opacite(Or,.29f),6);
        D.Trait(Centre-V2(0,22),Centre+V2(0,22),2,Moyen);
        D.Disque(Centre+V2(W*M.StickLu,0),9,Turquoise);
        D.Texte(Centre.X,Y+186,FString::Printf(TEXT("Stick gauche   %+.0f %%"),100.*M.StickLu),19,Blanc,P::Gras,.5);
        D.Texte(Centre.X,Y+304,TEXT("Zone morte"),16,Or,P::Gras,.5);
    }
    else if(O>=EOption::Champ && O<=EOption::SiegeX)
    {
        const V2 Oeil=Centre+V2(-125+R.Avance*2.7,-8-R.Hauteur*2.7);
        const double H=FMath::DegreesToRadians(R.ChampSiege*.5);
        const V2 Avant=Oeil+V2(166.,0.);
        D.Triangle(Oeil,Avant+V2(53,-62*FMath::Sin(H)),Avant+V2(53,62*FMath::Sin(H)),Opacite(Turquoise,.18f));
        D.Trait(Oeil,Avant+V2(53,-62*FMath::Sin(H)),2.2f,Turquoise);
        D.Trait(Oeil,Avant+V2(53,62*FMath::Sin(H)),2.2f,Turquoise);
        D.Trait(Oeil+V2(-25,-22),Oeil+V2(-4,76),11,Piste);
        D.Trait(Oeil+V2(-4,76),Oeil+V2(80,76),11,Piste);
        D.Trait(Centre+V2(49,31),Centre+V2(68,86),10,Moyen);
        D.Trait(Centre+V2(131,-75),Centre+V2(211,43),5,Piste);
        D.Disque(Oeil,7,Or);
        D.Texte(X+L-64,Y+321,FString::Printf(TEXT("Champ %d°"),R.ChampSiege),16,Blanc,P::Gras,1);
    }
    else if(O==EOption::Rendu || O==EOption::Ecran)
    {
        D.Cadre(Centre.X-121,Centre.Y-72,242,135,Encre,9);
        D.Cadre(Centre.X-116,Centre.Y-67,232,125,RVB(0x203c50),6);
        D.Cadre(Centre.X-6,Centre.Y+63,12,10,Encre);
        D.Cadre(Centre.X-46,Centre.Y+72,92,6,Moyen,3);
        D.Texte(Centre.X,Centre.Y-22,FString::Printf(TEXT("%d × %d"),M.Resolution.X,M.Resolution.Y),27,Blanc,P::Gras,.5);
        D.Texte(Centre.X,Centre.Y+17,FString::Printf(TEXT("Scène à %d %%"),M.Pourcentage),18,Turquoise,P::Gras,.5);
    }
    else if(O==EOption::Miroirs)
    {
        for(int I=-1;I<=1;++I)
        {
            double W=I?90.:220.;
            V2 C=Centre+V2(I*194.,I?35.:-26.);
            D.Cadre(C.X-W*.5-6,C.Y-37,W+12,74,Encre,15);
            D.Cadre(C.X-W*.5,C.Y-31,W,62,R.Miroirs?RVB(0x285574):Piste,11);
            if(!R.Miroirs)continue;
            D.Triangle(C-V2(13,8),C+V2(13,-8),C+V2(-W*.44,30),Moyen);
            D.Triangle(C+V2(13,-8),C+V2(W*.44,30),C+V2(-W*.44,30),Moyen);
            D.Trait(C+V2(I*11,25),C+V2(I*3,-5),2,Encre);
        }
    }
    else if(O==EOption::Taille || O==EOption::Disposition)
    {
        const float U=R.Taille*.01f;
        const bool Petit=R.Disposition>1 || (R.Disposition==0 && M.Vue==1);
        V2 Pos=Centre+V2(R.Disposition==3?0.:104.,0.);
        if(R.Disposition!=3)
        {
            V2 A=Centre-V2(86.,0.);
            D.Cadre(A.X-72*U,A.Y-45*U,144*U,90*U,Encre,8);
            for(int I=-1;I<=1;++I)D.Trait(A+V2(-61.,I*21.-8.)*U,A+V2(61.,I*21.+8.)*U,3*U,Piste);
            D.Trait(A+V2(12,-36)*U,A+V2(-10,36)*U,4*U,Or);
            D.Disque(A,7*U,Turquoise);
        }
        if(!Petit){D.Disque(Pos,68*U,Encre);D.Anneau(Pos,60*U,4*U,138,402,Piste);D.Anneau(Pos,60*U,4*U,138,221,Or);}
        else D.Cadre(Pos.X-63*U,Pos.Y-33*U,126*U,66*U,Encre,8);
        D.Texte(Pos.X,Pos.Y-8*U,TEXT("48"),37*U,Blanc,P::Chiffre,.5);
        D.Texte(Pos.X,Pos.Y+17*U,TEXT("km/h"),14*U,Moyen,P::Gras,.5);
    }
    else if(O==EOption::Reinitialiser)
    {
        D.Logo(Centre.X-46,Centre.Y-10,2.7f,Turquoise);
    }
    else
    {
        D.Anneau(Centre,62,2,0,360,Piste);
        D.Trait(Centre-V2(97,0),Centre+V2(97,0),2,Froid);
        D.Trait(Centre-V2(0,78),Centre+V2(0,78),2,Froid);
        D.Disque(Centre,6,Blanc);
        const V2 V(32.*R.Sensibilite/100.,(R.Inversion?1:-1)*25.*R.Sensibilite/100.);
        D.Trait(Centre,Centre+V,3,Or);D.Disque(Centre+V,7,Or);
    }
    D.Texte(X+36,Y+393,Valeur,25,Turquoise,P::Gras);
    D.Texte(X+36,Y+443,N.A,19,Blanc,P::Texte,0,L-72);
    D.Texte(X+36,Y+483,N.B,18,Moyen,P::Texte,0,L-72);
    D.Texte(X+4,Y+590,TEXT("Enregistrement automatique à la fermeture des réglages"),16,Moyen,P::Texte,0,L-12);
}
