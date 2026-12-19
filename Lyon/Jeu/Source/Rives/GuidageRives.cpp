#include "GuidageRives.h"
#include "FichierRives.h"
#include "Misc/FileHelper.h"
#include <queue>

namespace Lyon
{
bool FGuidage::Charger()
{
    if(Arcs.Num())return true;
    TArray<uint8> Bloc;
    if(!FFileHelper::LoadFileToArray(Bloc,*Chemin(TEXT("guidage.nav"))) || Bloc.Num()<16 ||
       FMemory::Memcmp(Bloc.GetData(),"NAV1",4))return false;
    const auto* H=reinterpret_cast<const uint32*>(Bloc.GetData());
    static_assert(sizeof(FArc)==20 && sizeof(FVector3f)==12);
    if(!H[1] || 16ull+20ull*H[1]+12ull*H[2]+4ull*H[3]!=uint64(Bloc.Num()))return false;
    const uint8* It=Bloc.GetData()+16;
    auto Lire=[&](auto& Liste,int32 N){
        Liste.SetNumUninitialized(N);
        const int64 Taille=int64(N)*sizeof(Liste[0]);
        FMemory::Memcpy(Liste.GetData(),It,Taille);It+=Taille;
    };
    Lire(Arcs,H[1]);Lire(Points,H[2]);Lire(Liens,H[3]);
    Longueurs.Reset();
    for(int32 I:Liens)if(!Arcs.IsValidIndex(I)){Arcs.Reset();return false;}
    for(const auto& A:Arcs)
    {
        if(A.Nombre<2 || A.Debut<0 || A.Nombre>Points.Num()-A.Debut ||
           A.Premier<0 || A.Fin<A.Premier || A.Fin>Liens.Num()){Arcs.Reset();return false;}
        double L=0;
        for(int I=A.Debut+1;I<A.Debut+A.Nombre;++I)L+=FVector::Dist(FVector(Points[I-1]),FVector(Points[I]));
        Longueurs.Add(L);
    }
    for(const auto& Objet:Liste(TEXT("communes")))
    {
        auto O=Objet->AsObject();
        Communes.Add(FLieu{{O->GetNumberField(TEXT("x")),O->GetNumberField(TEXT("y"))},O->GetStringField(TEXT("nom"))});
    }
    UE_LOG(LogTemp,Display,TEXT("LYON_GUIDAGE | %d arcs, %d transitions, %d communes"),Arcs.Num(),Liens.Num(),Communes.Num());
    return true;
}
void FGuidage::Cadrer(FVector Position)
{
    Centre=FVector2D(Position);Zoom=1.;Presse=Glisse=false;Erreur.Reset();
    if(Actif())
    {
        FBox2D B(ForceInit);
        B+=Centre;
        for(auto P:Trajet)B+=FVector2D(P);
        Centre=B.GetCenter();
        Zoom=FMath::Clamp(FMath::Min(1080./FMath::Max(1.,B.GetSize().X),525./FMath::Max(1.,B.GetSize().Y)),.015,2.);
    }
    else if(Centre.Size()<560.)Centre={79.,-30.};
}
FString FGuidage::Mesure()const
{
    if(Distance<12.)return TEXT("Arrivée");
    if(Distance<1000.)return FString::Printf(TEXT("%.0f m"),Distance);
    return FString::Printf(TEXT("%.1f km"),Distance/1000.).Replace(TEXT("."),TEXT(","));
}
bool FGuidage::Calculer(FVector Depart,double Cap,FVector2D But)
{
    Erreur.Reset();
    if(!Charger()){Erreur=TEXT("Réseau routier absent");return false;}
    // Projeter sur les chaussées, sans imposer de détour par le carrefour le plus proche.
    struct FAcces {int32 Id,Segment;double S;FVector Pied;};
    TArray<FAcces> Sources,Cibles;
    double MinA=120.*120.,MinB=500.*500.;
    const FVector Avant(FMath::Cos(Cap),FMath::Sin(Cap),0.);
    for(int J=0;J<Arcs.Num();++J)
    {
        const auto& A=Arcs[J];
        double S=0;
        FVector P(Points[A.Debut]);
        for(int I=A.Debut+1;I<A.Debut+A.Nombre;++I)
        {
            const FVector Q(Points[I]),V=Q-P;
            const double L=V.Size(),D=FMath::Max(.000001,V.SizeSquared2D());
            auto Accrocher=[&](FVector2D X,bool Debut,double& Min,TArray<FAcces>& Choix){
                const double T=FMath::Clamp(((X-FVector2D(P))|FVector2D(V))/D,0.,1.);
                const FVector Pied=P+V*T;
                double Note=FVector2D::DistSquared(X,FVector2D(Pied));
                if(Debut)Note+=2.*FMath::Square(Pied.Z-Depart.Z)+20.*(1.-(V.GetSafeNormal2D()|Avant));
                if(Note>Min+.001)return;
                if(Note<Min-.001)Choix.Reset();
                Min=FMath::Min(Min,Note);
                Choix.Add({J,I,S+T*L,Pied});
            };
            Accrocher(FVector2D(Depart),true,MinA,Sources);
            Accrocher(But,false,MinB,Cibles);
            S+=L;P=Q;
        }
    }
    if(!Sources.Num() || !Cibles.Num()){Erreur=TEXT("Choisis un point plus proche du réseau");return false;}
    // Chaque état représente l'arrivée par une rue précise. La liste de transitions
    // tient compte des sens de circulation et des interdictions de tourner.
    struct FFile {double Cout;int32 Id;bool operator<(const FFile& B)const{return Cout>B.Cout;}};
    std::priority_queue<FFile> File;
    TArray<double> Cout;Cout.Init(1.e20,Arcs.Num());
    TArray<int32> Parent;Parent.Init(-1,Arcs.Num());
    double Meilleur=1.e20;
    FAcces Debut{},Fin{};
    int32 Dernier=-1;
    for(const auto& A:Sources)
    {
        const double D=Longueurs[A.Id]-A.S;
        if(D<Cout[A.Id]){Cout[A.Id]=D;File.push({D,A.Id});}
        for(const auto& B:Cibles)if(B.Id==A.Id && B.S>=A.S && B.S-A.S<Meilleur)
        {Meilleur=B.S-A.S;Debut=A;Fin=B;}
    }
    while(!File.empty())
    {
        auto [D,I]=File.top();File.pop();
        if(D>=Meilleur)break;
        if(D>Cout[I])continue;
        for(int K=Arcs[I].Premier;K<Arcs[I].Fin;++K)
        {
            int J=Liens[K];
            for(const auto& B:Cibles)if(B.Id==J && D+B.S<Meilleur)
            {Meilleur=D+B.S;Dernier=I;Fin=B;}
            const double N=D+Longueurs[J];
            if(N<Cout[J]){Cout[J]=N;Parent[J]=I;File.push({N,J});}
        }
    }
    if(Meilleur>=1.e20){Erreur=TEXT("Pas de liaison trouvée");return false;}
    TArray<int32> Chaine;
    for(int I=Dernier;I>=0;I=Parent[I])Chaine.Add(I);
    if(Chaine.Num())for(auto A:Sources)if(A.Id==Chaine.Last())Debut=A;
    Effacer();Rue=Arcs[Fin.Id].Nom;
    const auto Sens=Points[Fin.Segment]-Points[Fin.Segment-1];
    CapArrivee=FMath::Atan2(double(Sens.Y),double(Sens.X));
    Trajet.Add(Debut.Pied);
    auto Ajouter=[&](FVector P){if(FVector::DistSquared(Trajet.Last(),P)>.0025)Trajet.Add(P);};
    for(int I=Chaine.Num()-1;I>=0;--I)
    {
        auto& A=Arcs[Chaine[I]];
        for(int K=I==Chaine.Num()-1?Debut.Segment:A.Debut+1;K<A.Debut+A.Nombre;++K)Ajouter(FVector(Points[K]));
    }
    for(int K=Chaine.Num()?Arcs[Fin.Id].Debut+1:Debut.Segment;K<Fin.Segment;++K)Ajouter(FVector(Points[K]));
    Ajouter(Fin.Pied);
    if(Trajet.Num()==1)Trajet.Add(Fin.Pied);
    Restant.SetNumZeroed(Trajet.Num());
    for(int I=Trajet.Num()-2;I>=0;--I)Restant[I]=Restant[I+1]+FVector::Dist(Trajet[I],Trajet[I+1]);
    Distance=Restant[0];Prochain=0;
    UE_LOG(LogTemp,Display,TEXT("LYON_TRAJET | %.1f m, %d points"),Distance,Trajet.Num());
    return true;
}
void FGuidage::Suivre(FVector P,double Cap,double Heure)
{
    if(!Actif() || Heure<Prochain)return;
    if(Restant.Num()!=Trajet.Num()){Effacer();return;}
    Prochain=Heure+.15;
    double D=1.e20;
    int Meilleur=Index;
    for(int I=FMath::Max(0,Index-5);I<FMath::Min(Trajet.Num()-1,Index+30);++I)
    {
        FVector Q=FMath::ClosestPointOnSegment(P,Trajet[I],Trajet[I+1]);
        const double E=FVector::DistSquared(P,Q);
        if(E<D){D=E;Meilleur=I;Distance=Restant[I+1]+FVector::Dist(Q,Trajet[I+1]);}
    }
    Index=Meilleur;
    if(D>30.*30.)
    {
        const FVector2D But(Trajet.Last());
        Calculer(P,Cap,But);
        Prochain=Heure+2.;
    }
}
}
