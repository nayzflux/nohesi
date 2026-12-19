#pragma once
#include "CoreMinimal.h"
#include "Engine/Canvas.h"
#include "Fonts/SlateFontInfo.h"
#include "InterfaceRives.h"

class ARivesMode;
class UFont;
namespace Lyon
{
    using V2=FVector2D;
    using Couleur=FLinearColor;
    inline Couleur RVB(uint32 Hex,float Alpha=1.f)
    {
        auto C=FLinearColor::FromSRGBColor(FColor(Hex>>16,(Hex>>8)&255,Hex&255));
        C.A=Alpha;return C;
    }
    inline Couleur Opacite(Couleur C,float Alpha){C.A=Alpha;return C;}
    inline const Couleur Blanc=RVB(0xf7fbff),Moyen=RVB(0xb9cbd5),Froid=RVB(0x82a4b9),Fond=RVB(0x091521),
        Encre=RVB(0x06121b),Or=RVB(0xffcf56),Turquoise=RVB(0x6ef2d4),Corail=RVB(0xff765f);
    enum class EPolice { Texte,Gras,Chiffre };
    inline V2 Direction(double Deg){const double A=FMath::DegreesToRadians(Deg);return V2(FMath::Cos(A),FMath::Sin(A));}
    class FDessin
    {
        UCanvas* Canvas;
        UFont* Police;
        ARivesMode& Mode;
        TArray<FCanvasUVTri> Remplissage;
        void Tri(V2 A,V2 B,V2 C,Couleur CA,Couleur CB,Couleur CC);
        void Quad(V2 A,V2 B,V2 C,V2 D,Couleur CA,Couleur CB,Couleur CC,Couleur CD);
        FSlateFontInfo Font(float Taille,EPolice Style) const;
    public:
        float S,W,H;
        FDessin(UCanvas* Toile,UFont* FontBase,ARivesMode& ModeJeu);
        ~FDessin(){Envoyer();}
        void Envoyer();
        void Trait(V2 A,V2 B,float Largeur,Couleur C,bool Lisse=true);
        void Triangle(V2 A,V2 B,V2 C,Couleur T){Tri(A,B,C,T,T,T);}
        void Gradient(float X,float Y,float L,float Ht,Couleur Debut,Couleur Fin,bool Vertical=false);
        void Cadre(float X,float Y,float L,float Ht,Couleur C,float R=0);
        void Anneau(V2 Centre,float R,float Ep,float Debut,float Fin,Couleur C);
        void Disque(V2 Centre,float R,Couleur C);
        void Logo(float X,float Y,float U,Couleur C);
        void Touche(float X,float Y,const FString& Nom,float L=40.f,float T=14.f,bool Actif=false);
        float Mesurer(const FString& Texte,float Taille,EPolice Style=EPolice::Texte)const;
        void Texte(float X,float Y,const FString& T,float Taille,Couleur C,EPolice Style=EPolice::Texte,float Ancre=0,float Maxi=0);
        void Zone(float X,float Y,float L,float Ht,int32 Index,int32 Delta=0);
    };
}
