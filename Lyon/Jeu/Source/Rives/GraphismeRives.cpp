#include "GraphismeRives.h"
#include "RivesMode.h"
#include "Engine/Font.h"
#include "CanvasItem.h"
#include "CanvasTypes.h"
#include "RenderUtils.h"
#include "Framework/Application/SlateApplication.h"
#include "Rendering/SlateRenderer.h"
#include "Fonts/FontMeasure.h"

namespace Lyon
{
FDessin::FDessin(UCanvas* Toile,UFont* FontBase,ARivesMode& ModeJeu):Canvas(Toile),Police(FontBase),Mode(ModeJeu)
{
    S=FMath::Max(.15f,FMath::Min(Canvas->SizeX/1600.f,Canvas->SizeY/900.f));
    if(Mode.Panneau==EPanneau::Jeu && !Mode.Attente)S*=.01f*Mode.Pref.Taille;
    W=Canvas->SizeX/S;H=Canvas->SizeY/S;
    Remplissage.Reserve(3000);
}
void FDessin::Tri(V2 A,V2 B,V2 C,Couleur CA,Couleur CB,Couleur CC)
{
    FCanvasUVTri& T=Remplissage.AddDefaulted_GetRef();
    T.V0_Pos=A*S;T.V1_Pos=B*S;T.V2_Pos=C*S;
    T.V0_Color=CA;T.V1_Color=CB;T.V2_Color=CC;
}
void FDessin::Quad(V2 A,V2 B,V2 C,V2 D,Couleur CA,Couleur CB,Couleur CC,Couleur CD)
{
    Tri(A,B,C,CA,CB,CC);Tri(A,C,D,CA,CC,CD);
}
void FDessin::Envoyer()
{
    if(Remplissage.IsEmpty())return;
    FCanvasTriangleItem Forme(Remplissage,GWhiteTexture);
    Forme.BlendMode=SE_BLEND_Translucent;
    Canvas->DrawItem(Forme);
    Remplissage.Reset();
}
void FDessin::Gradient(float X,float Y,float L,float Ht,Couleur A,Couleur B,bool Vertical)
{
    Quad({X,Y},{X+L,Y},{X+L,Y+Ht},{X,Y+Ht},A,Vertical?A:B,B,Vertical?B:A);
}
void FDessin::Cadre(float X,float Y,float L,float Ht,Couleur C,float R)
{
    if(L<=0||Ht<=0)return;
    if(R<=0){Gradient(X,Y,L,Ht,C,C);return;}
    R=FMath::Min3(R,L*.5f,Ht*.5f);
    const V2 P(X+L*.5,Y+Ht*.5);
    const V2 Coins[]={{X+L-R,Y+R},{X+L-R,Y+Ht-R},{X+R,Y+Ht-R},{X+R,Y+R}};
    V2 A(X+R,Y),Ext(X+R,Y-.95/S);
    const int32 N=FMath::Clamp(int32(.53f*R+2),4,16);
    for(int K=0;K<4;++K)for(int J=0;J<=N;++J)
    {
        auto D=Direction((K-1)*90.+90.*J/N);
        auto B=Coins[K]+D*R;
        auto E=Coins[K]+D*(R+.95/S);
        Triangle(P,A,B,C);
        Quad(A,Ext,E,B,C,Opacite(C,0),Opacite(C,0),C);
        A=B;Ext=E;
    }
}
void FDessin::Trait(V2 A,V2 B,float Largeur,Couleur C,bool Lisse)
{
    const V2 D=B-A;
    if(D.SizeSquared()<.0001 || Largeur<=0)return;
    const auto N=V2(-D.Y,D.X).GetSafeNormal();
    const float Rayon=FMath::Max(.025f,Largeur*.5f-(Lisse?.45f/S:0.f));
    const auto E=N*Rayon;
    Quad(A+E,B+E,B-E,A-E,C,C,C,C);
    if(Lisse)
    {
        const auto F=N*(Rayon+1./S);
        auto T=Opacite(C,0);
        Quad(A+E,A+F,B+F,B+E,C,T,T,C);
        Quad(A-E,A-F,B-F,B-E,C,T,T,C);
    }
}
void FDessin::Disque(V2 Centre,float R,Couleur C)
{
    const int N=FMath::Clamp(int32(12+R*1.6f),16,112);
    auto Prev=V2(1.,0.);auto T=Opacite(C,0);
    for(int I=1;I<=N;++I)
    {
        auto D=Direction(360.*I/N);
        Triangle(Centre,Centre+Prev*R,Centre+D*R,C);
        Quad(Centre+Prev*R,Centre+D*R,Centre+D*(R+1./S),Centre+Prev*(R+1./S),C,C,T,T);
        Prev=D;
    }
}
void FDessin::Anneau(V2 Centre,float R,float Ep,float Debut,float Fin,Couleur C)
{
    if(FMath::Abs(Fin-Debut)<.001f)return;
    int N=FMath::Clamp(FMath::CeilToInt(FMath::Abs(Fin-Debut)*R/205.f),2,200);
    auto A=Direction(Debut);
    double L=R-.5*Ep+.4/S,Haut=R+.5*Ep-.4/S;
    if(Haut<L)Haut=L;
    auto T=Opacite(C,0);
    for(int I=1;I<=N;++I)
    {
        auto B=Direction(Debut+(Fin-Debut)*I/N);
        Quad(Centre+A*L,Centre+A*Haut,Centre+B*Haut,Centre+B*L,C,C,C,C);
        Quad(Centre+A*Haut,Centre+A*(Haut+1./S),Centre+B*(Haut+1./S),Centre+B*Haut,C,T,T,C);
        Quad(Centre+A*L,Centre+A*(L-1./S),Centre+B*(L-1./S),Centre+B*L,C,T,T,C);
        A=B;
    }
}
FSlateFontInfo FDessin::Font(float Taille,EPolice Style)const
{
    const FName Face=Style==EPolice::Gras?FName(TEXT("Bold")):Style==EPolice::Chiffre?FName(TEXT("BoldItalic")):FName(TEXT("Regular"));
    return FSlateFontInfo(Police,FMath::Max(6.f,Taille*S*.75f),Face);
}
float FDessin::Mesurer(const FString& T,float Taille,EPolice Style)const
{
    return FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(T,Font(Taille,Style)).X/S;
}
void FDessin::Texte(float X,float Y,const FString& T,float Taille,Couleur C,EPolice Style,float Ancre,float Maxi)
{
    if(T.IsEmpty() || C.A<.005f)return;
    Envoyer();
    auto Info=Font(Taille,Style);
    const auto& Mesure=FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
    auto Size=Mesure->Measure(T,Info);
    if(Maxi>0 && Size.X>Maxi*S)
    {
        Info=Font(float(Taille*Maxi*S/Size.X),Style);
        Size=Mesure->Measure(T,Info);
    }
    const auto Pos=V2(FMath::RoundToDouble(X*S-Size.X*Ancre),FMath::RoundToDouble(Y*S-.5*Size.Y));
    FCanvasTextItem Item(Pos,FText::FromString(T),Info,C);
    Item.BlendMode=SE_BLEND_Translucent;
    Canvas->DrawItem(Item);
}
void FDessin::Zone(float X,float Y,float L,float Ht,int32 Index,int32 Delta)
{
    Mode.Cibles.Add({FBox2D(V2(X*S,Y*S),V2((X+L)*S,(Y+Ht)*S)),Index,Delta});
}
void FDessin::Touche(float X,float Y,const FString& Nom,float L,float T,bool Actif)
{
    Cadre(X,Y-14,L,28,Actif?Or:RVB(0x435768,.94f),5);
    if(!Actif)Cadre(X+1,Y-13,L-2,24,RVB(0x1d303f),4);
    Texte(X+L*.5f,Y-1,Nom,T,Actif?Encre:Blanc,EPolice::Gras,.5f,L-5);
}
void FDessin::Logo(float X,float Y,float U,Couleur C)
{
    // Signature en deux courbes, Rhône et Saône.
    V2 P(X,Y);
    for(int I=0;I<2;++I)
    {
        V2 A=P+V2(I*4.,I*6.)*U;
        for(int J=1;J<=19;++J)
        {
            double T=J/19.;
            V2 B=P+V2(4.*I+29.*T,I*6.-3.8*FMath::Sin(T*2.*PI))*U;
            Trait(A,B,2.7f*U,C);A=B;
        }
    }
}
}
