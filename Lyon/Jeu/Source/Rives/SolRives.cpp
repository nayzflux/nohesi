#include "SolRives.h"
namespace Lyon
{
bool FSol::Necessaire(const FLot& L)
{
    return L.Role==TEXT("road") || L.Role==TEXT("ground") || L.Role==TEXT("barrier") || L.Role==TEXT("terrain");
}
void FSol::Construire(const FLot& L,const FPaquet& P)
{
    if(!Necessaire(L))return;
    if(L.Role==TEXT("road")) Type=EType::Route;
    if(L.Role==TEXT("ground")) Type=EType::Bordure;
    if(L.Role==TEXT("barrier")) Type=EType::Mur;
    if(L.Role==TEXT("terrain")) Type=EType::Terrain;
    B=L.Limites.ExpandBy(.004);
    NX=1+FMath::FloorToInt(B.GetSize().X/Pas);
    NY=1+FMath::FloorToInt(B.GetSize().Y/Pas);
    if(NX<1 || NY<1 || int64(NX)*NY>4000000){Type=EType::Inerte;return;}
    Grille.SetNum(NX*NY);
    Faces.Reserve(P.NI/3);
    const FSommet* V=P.Sommets();
    const uint32* T=P.Indices();
    for(int32 I=0;I<P.NI;I+=3)
    {
        FVector3f A=V[T[I]].Point(),D=V[T[I+1]].Point(),C=V[T[I+2]].Point();
        auto N=(D-A)^(C-A);
        if(Type==EType::Mur)
        {
            if(FMath::Abs(N.Z)>.7f*N.Size()) continue;
        }
        else if(FMath::Abs(N.Z)<1.e-10f || FMath::Abs(N.Z)<.33f*N.Size())continue;
        int32 Id=Faces.Add({A,D,C,Type==EType::Mur?0.f:1.f/N.Z});
        int32 X0=Ix(FMath::Min3(A.X,D.X,C.X)),X1=Ix(FMath::Max3(A.X,D.X,C.X));
        int32 Y0=Iy(FMath::Min3(A.Y,D.Y,C.Y)),Y1=Iy(FMath::Max3(A.Y,D.Y,C.Y));
        for(int32 Y=Y0;Y<=Y1;++Y)for(int32 X=X0;X<=X1;++X)Grille[Y*NX+X].Add(Id);
    }
}
void FSol::Altitude(double X,double Y,double Estimation,FAppui& Choix)const
{
    if(Type==EType::Inerte || Type==EType::Mur || X<B.Min.X || X>B.Max.X || Y<B.Min.Y || Y>B.Max.Y)return;
    const int32 Priorite=Type==EType::Route?0:(Type==EType::Bordure?1:2);
    if(Priorite>Choix.Priorite)return;
    for(int32 Id:Grille[Iy(Y)*NX+Ix(X)])
    {
        const auto& T=Faces[Id];
        double Dx=X-T.A.X,Dy=Y-T.A.Y;
        double U=(Dx*(T.C.Y-T.A.Y)-Dy*(T.C.X-T.A.X))*T.Inv;
        if(U<-.00002 || U>1.00002)continue;
        double V=(Dy*(T.B.X-T.A.X)-Dx*(T.B.Y-T.A.Y))*T.Inv;
        if(V<-.00002 || U+V>1.00002)continue;
        double H=T.A.Z+U*(T.B.Z-T.A.Z)+V*(T.C.Z-T.A.Z);
        double Cout=FMath::Abs(H-Estimation);
        if(Cout>1.85 || (Choix.Priorite==Priorite && Cout>=Choix.Cout))continue;
        Choix={true,Type==EType::Route,H,Cout,Priorite};
    }
}
void FSol::Paroi(FVector2D Centre,double Sol,double Rayon,FFrappe& Contact)const
{
    if(Type!=EType::Mur || Centre.X<B.Min.X-Rayon || Centre.X>B.Max.X+Rayon ||
       Centre.Y<B.Min.Y-Rayon || Centre.Y>B.Max.Y+Rayon || Sol+.19>B.Max.Z || Sol+1.31<B.Min.Z)return;
    int32 X0=Ix(Centre.X-Rayon),X1=Ix(Centre.X+Rayon),Y0=Iy(Centre.Y-Rayon),Y1=Iy(Centre.Y+Rayon);
    for(int32 Y=Y0;Y<=Y1;++Y) for(int32 X=X0;X<=X1;++X)
    for(int32 Id:Grille[Y*NX+X])
    {
        const auto& T=Faces[Id];
        if(Sol+.19>FMath::Max3(T.A.Z,T.B.Z,T.C.Z)||Sol+1.31<FMath::Min3(T.A.Z,T.B.Z,T.C.Z))continue;
        auto Segment=[&](const FVector3f& A,const FVector3f& D){
            FVector2D Offset(Centre.X-A.X,Centre.Y-A.Y),Dir(D.X-A.X,D.Y-A.Y);
            double K=FMath::Clamp((Offset|Dir)/FMath::Max(Dir.SizeSquared(),1.e-9),0.,1.);
            FVector2D N=Offset-K*Dir;
            double Distance=N.Size();
            if(Distance<1.e-7 || Distance>=Rayon-Contact.Profondeur)return;
            Contact={Rayon-Distance,N/Distance};
        };
        Segment(T.A,T.B);Segment(T.B,T.C);Segment(T.C,T.A);
    }
}
}
