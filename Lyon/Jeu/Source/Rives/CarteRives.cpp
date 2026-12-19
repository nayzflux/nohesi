#include "TableauRives.h"
#include "RivesMode.h"
#include "GraphismeRives.h"

namespace CarteLyon
{
using namespace Lyon;
struct Fenetre
{
    V2 Min,Max;
    // Découpe géométrique des rues et de l'eau avant l'envoi au canevas.
    bool Ligne(V2& A,V2& B,double Marge)const
    {
        const auto V=B-A;
        double U=0.,T=1.;
        for(int I=0;I<2;++I)
        {
            double Bas=Min[I]+Marge,Haut=Max[I]-Marge;
            if(FMath::Abs(V[I])<1.e-6){if(A[I]<Bas||A[I]>Haut)return false;continue;}
            double D=(Bas-A[I])/V[I],F=(Haut-A[I])/V[I];
            if(D>F)Swap(D,F);
            U=FMath::Max(U,D);T=FMath::Min(T,F);
            if(T<=U)return false;
        }
        B=A+V*T;A+=V*U;return true;
    }
    void Eau(FDessin& D,V2 A,V2 B,V2 C,Couleur T)const
    {
        V2 Q[2][10];Q[0][0]=A;Q[0][1]=B;Q[0][2]=C;
        int N=3;
        for(int J=0;J<4;++J)
        {
            const int I=J>>1;
            const double Fin=(J&1)?Max[I]:Min[I];
            auto* P=Q[J&1];auto* R=Q[1-(J&1)];int O=0;
            V2 U=P[N-1];bool Avant=(J&1)?U[I]<=Fin:U[I]>=Fin;
            for(int K=0;K<N;++K)
            {
                auto V=P[K];bool Apres=(J&1)?V[I]<=Fin:V[I]>=Fin;
                if(Avant!=Apres)R[O++]=U+(V-U)*((Fin-U[I])/(V[I]-U[I]));
                if(Apres)R[O++]=V;
                U=V;Avant=Apres;
            }
            if(O<3)return;N=O;
        }
        for(int I=2;I<N;++I)D.Triangle(Q[0][0],Q[0][I-1],Q[0][I],T);
    }
};
}
void ATableauRives::PlanVille(Lyon::FDessin& D,ARivesMode& M,float X,float Y,float L,float H,bool Detail)
{
    using namespace Lyon;
    using P=EPolice;
    const bool GrandPlan=!Detail;
    auto& Zone=Detail?Proche:Grand;
    const V2 O(X+L*.5,Y+H*(Detail?.676:.5));
    const auto Position=M.Libre?M.PositionLibre:M.Point;
    const double Cap=M.Libre?FMath::DegreesToRadians(M.RotationLibre.Yaw):M.Voiture.Cap;
    auto& G=M.GPS;
    const bool Carte=GrandPlan && M.Panneau==EPanneau::Carte;
    const bool Guide=G.Actif() && (Carte||Detail);
    const V2 Centre=Detail?V2(Position):Carte?G.Centre:V2(79.,-30.);
    const double Echelle=Detail?(H<100?.213:.33)/(1.+.013*FMath::Min(FMath::Abs(M.Voiture.Vitesse),49.)):FMath::Min(L/1340.,H/630.)*(Carte?G.Zoom:1.);
    if(Carte){G.Cadre=FBox2D(V2(X,Y)*D.S,V2(X+L,Y+H)*D.S);G.Pixels=D.S*Echelle;}
    const double Angle=Detail?(-PI*.5-Cap):0.;
    const double S=FMath::Sin(Angle)*Echelle,C=FMath::Cos(Angle)*Echelle;
    auto Projet=[&](V2 Pt){V2 V=Pt-Centre;return O+V2(C*V.X-S*V.Y,S*V.X+C*V.Y);};
    CarteLyon::Fenetre F{{X,Y},{X+L,Y+H}};
    Plan.Chercher(Centre,FMath::Sqrt(L*L+H*H)*.64/Echelle,Zone);
    const Couleur Route=RVB(0x465b6d),Eau=RVB(0x1c506b),Grd=RVB(0x698499);
    D.Cadre(X,Y,L,H,RVB(0x102332,.96f));
    for(auto I:Zone.Eau)
    {
        if(I>=Plan.NombreEau && Echelle<.159)continue;
        const auto& T=Plan.Fleuves[I];
        const auto A=Projet(V2(T.A)),B=Projet(V2(T.B)),C0=Projet(V2(T.C));
        if(FMath::Max3(A.X,B.X,C0.X)<X || FMath::Max3(A.Y,B.Y,C0.Y)<Y ||
           FMath::Min3(A.X,B.X,C0.X)>X+L || FMath::Min3(A.Y,B.Y,C0.Y)>Y+H)continue;
        F.Eau(D,A,B,C0,I<Plan.NombreEau?Eau:RVB(0x213847));
    }
    for(auto I:Zone.Lignes)
    {
        const auto& R=Plan.Rues[I];
        if((Echelle<.035 && R.Style<3) || (Echelle<.12 && R.Style<2))continue;
        V2 A=Projet({R.A.X,R.A.Y}),B=Projet({R.B.X,R.B.Y});
        float Ep=R.Style==0?1.f:R.Style==1?2.45f:R.Style==2?4.f:5.7f;
        if(Carte)Ep*=FMath::Clamp(Echelle*2.35,.31,1.42);
        if(!F.Ligne(A,B,Ep*.54))continue;
        // Recouvrement sous-pixel aux jonctions des tronçons de voirie.
        auto E=(B-A).GetSafeNormal()*(.65/D.S);
        D.Trait(A-E,B+E,Ep,R.Style>=2?Grd:R.Style?Route:RVB(0x344653),Echelle>.055);
    }
    const bool Hors=FVector::Dist2D(M.Point,M.Axe[M.Index])>22.;
    // Limiter la densité du tracé à l'échelle de la carte, sans déformer le parcours de conduite.
    const auto& CheminGPS=Guide?G.Trajet:M.Axe;
    for(int Couche=0;Couche<2;++Couche)
    {
        const float Ep=Couche?5.f:9.f;
        V2 A=Projet(V2(CheminGPS[0]));
        for(int I=1;I<CheminGPS.Num();++I)
        {
            V2 B=Projet(V2(CheminGPS[I]));
            if((B-A).SizeSquared()<35. && I+1<CheminGPS.Num())continue;
            V2 U=A,V=B;
            if(F.Ligne(U,V,5.))
            {
                const bool Passe=Guide?I<=G.Index:I<=M.Index && !Hors && !GrandPlan;
                auto T=Couche?(Passe?RVB(0xb2aba0):Guide?Turquoise:Or):Encre;
                D.Trait(U,V,Ep,T);
                D.Disque(V,Ep*.395f,T);
            }
            A=B;
        }
    }
    auto Dans=[&](V2 V,double MX,double MY){return V.X>X+MX && V.X<X+L-MX && V.Y>Y+MY && V.Y<Y+H-MY;};
    if(Carte && Echelle<.34)
    {
        TArray<V2> Places;
        Places.Add(Projet(V2(Position)));
        if(Guide)Places.Add(Projet(V2(G.Trajet.Last())));
        for(const auto& Localite:G.Communes)
        {
            V2 V=Projet(Localite.Position);
            if(!Dans(V,86,44) || V.Y>Y+H-85)continue;
            if(Places.ContainsByPredicate([&](V2 Q){return FMath::Abs(Q.X-V.X)<139 && FMath::Abs(Q.Y-V.Y)<33;}))continue;
            Places.Add(V);
            const float Large=FMath::Min(D.Mesurer(Localite.Nom,15,P::Gras),146.f)+14.f;
            D.Cadre(V.X-Large*.5,V.Y-12,Large,24,Opacite(Encre,.83f),6);
            D.Texte(V.X,V.Y,Localite.Nom,15,Blanc,P::Gras,.5,Large-12);
        }
    }
    if(Guide)
    {
        const auto Pin=Projet(V2(G.Trajet.Last()));
        if(Dans(Pin,16,16))
        {
            D.Disque(Pin,13,Encre);D.Disque(Pin,10,Turquoise);D.Disque(Pin,4,Encre);
        }
    }
    if(GrandPlan)
    {
        auto EauTexte=Projet(V2(-55.,-320.));
        if(Echelle>.38 && Dans(EauTexte,61,28))D.Texte(EauTexte.X,EauTexte.Y,TEXT("RHÔNE"),15,RVB(0x90d3ed),P::Gras,.5f);
        int Metres=10;
        for(int Choix:{20,50,100,200,500,1000,2000,5000,10000})if(Choix*Echelle<130.)Metres=Choix;
        D.Cadre(X+18,Y+H-74,Metres*Echelle+28,54,Opacite(Encre,.88f),8);
        D.Texte(X+32,Y+H-57,Metres>=1000?FString::Printf(TEXT("%d km"),Metres/1000):FString::Printf(TEXT("%d m"),Metres),14,Blanc,P::Gras);
        D.Cadre(X+32,Y+H-39,Metres*Echelle,3,Blanc);
        D.Texte(X+L-44,Y+36,TEXT("N"),16,Blanc,P::Gras,.5f);
        D.Triangle({X+L-44,Y+51},{X+L-52,Y+73},{X+L-36,Y+73},Blanc);
        if(!Guide && Echelle>.29)for(int I=0;I<4;++I)
        {
            auto V=Projet(V2(M.Halte(I)));
            if(!Dans(V,26,74))continue;
            const bool Actif=I==M.Selection;
            auto Pastille=V+V2(0.,I%2?-48.:48.);
            D.Trait(V,Pastille,2,Actif?Or:Blanc);
            D.Disque(V,6,Encre);D.Disque(V,3.8f,Actif?Or:Blanc);
            D.Disque(Pastille,Actif?22:18,Encre);D.Disque(Pastille,Actif?19:15,Actif?Or:Blanc);
            D.Texte(Pastille.X,Pastille.Y,FString::FromInt(I+1),Actif?22:17,Encre,P::Gras,.5f);
            // Les départs rapides restent accessibles dans la colonne de gauche.
        }
    }
    else
    {
        // Nord projeté, conservé dans la fenêtre lorsque le véhicule tourne.
        const V2 Nord(-FMath::Cos(Cap),FMath::Sin(Cap));
        V2 Bord=O+Nord*1000.,A=O;
        F.Ligne(A,Bord,16.);
        D.Disque(Bord,10,Opacite(Encre,.85f));D.Texte(Bord.X,Bord.Y,TEXT("N"),12,Blanc,P::Gras,.5);
    }
    V2 Pos=Projet(V2(Position));
    if(Pos.X>X+16 && Pos.X<X+L-16 && Pos.Y>Y+16 && Pos.Y<Y+H-16)
    {
        const auto U=Direction(Detail?-90.:FMath::RadiansToDegrees(Cap)),V=V2(-U.Y,U.X);
        D.Disque(Pos,16,Opacite(Encre,.82f));
        D.Anneau(Pos,15,1.3f,0,360,Turquoise);
        D.Triangle(Pos+U*12.,Pos-U*8.+V*8.,Pos-U*4.,Blanc);
        D.Triangle(Pos+U*12.,Pos-U*4.,Pos-U*8.-V*8.,Turquoise);
    }
}
