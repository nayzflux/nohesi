#include "PlanRives.h"
#include "FichierRives.h"
#include "Misc/FileHelper.h"
namespace Lyon
{
bool FPlan::Charger()
{
    TArray<uint8> Bloc;
    if(!FFileHelper::LoadFileToArray(Bloc,*Chemin(TEXT("plan.pln"))) || Bloc.Num()<16)return false;
    static_assert(sizeof(FSegment)==32 && sizeof(FEau)==24);
    const auto* H=reinterpret_cast<const uint32*>(Bloc.GetData());
    const bool V2=Bloc.Num()>=20 && !FMemory::Memcmp(Bloc.GetData(),"PLN2",4);
    const int64 Debut=V2?20:16,Bati=V2?H[4]:0;
    if((!V2 && FMemory::Memcmp(Bloc.GetData(),"PLN1",4)) || H[1]>3000000 || H[2]>500000 || Bati>500000 || H[3]>8000000 ||
        Debut+sizeof(FSegment)*int64(H[1])+sizeof(FEau)*(H[2]+Bati)+H[3]!=uint64(Bloc.Num()))return false;
    Rues.SetNumUninitialized(H[1]);Fleuves.SetNumUninitialized(H[2]+Bati);
    NombreEau=H[2];
    const uint8* It=Bloc.GetData()+Debut;
    FMemory::Memcpy(Rues.GetData(),It,Rues.Num()*sizeof(FSegment));It+=Rues.Num()*sizeof(FSegment);
    FMemory::Memcpy(Fleuves.GetData(),It,Fleuves.Num()*sizeof(FEau));It+=Fleuves.Num()*sizeof(FEau);
    FUTF8ToTCHAR Conversion(reinterpret_cast<const ANSICHAR*>(It),H[3]);
    FString(Conversion.Length(),Conversion.Get()).ParseIntoArray(Noms,TEXT("\n"),false);
    auto Ajouter=[this](FVector2D A,FVector2D B,FVector2D C,int32 I,bool Eau)
    {
        if(A.ContainsNaN()||B.ContainsNaN()||C.ContainsNaN())return;
        if(A.SizeSquared()>1.e10 || B.SizeSquared()>1.e10 || C.SizeSquared()>1.e10)return;
        auto Min=Cellule({FMath::Min3(A.X,B.X,C.X),FMath::Min3(A.Y,B.Y,C.Y)});
        auto Max=Cellule({FMath::Max3(A.X,B.X,C.X),FMath::Max3(A.Y,B.Y,C.Y)});
        if(Max.X-Min.X>64 || Max.Y-Min.Y>64)return;
        for(int32 X=Min.X;X<=Max.X;++X)for(int32 Y=Min.Y;Y<=Max.Y;++Y)
        {
            auto& T=Grille.FindOrAdd(FIntPoint(X,Y));
            (Eau?T.Fleuves:T.Rues).Add(I);
        }
    };
    for(int32 I=0;I<Rues.Num();++I)
    {
        auto& R=Rues[I];
        Ajouter({R.A.X,R.A.Y},{R.B.X,R.B.Y},{R.B.X,R.B.Y},I,false);
    }
    for(int32 I=0;I<Fleuves.Num();++I)
    {
        auto& T=Fleuves[I];
        Ajouter(FVector2D(T.A),FVector2D(T.B),FVector2D(T.C),I,true);
    }
    UE_LOG(LogTemp,Display,TEXT("LYON_PLAN | %d traits, %d noms, %d triangles d'eau et %d de bâti"),Rues.Num(),Noms.Num(),NombreEau,Fleuves.Num()-NombreEau);
    return true;
}
void FPlan::Chercher(FVector2D P,double Rayon,FZone& Zone)const
{
    auto Min=Cellule(P-FVector2D(Rayon,Rayon)),Max=Cellule(P+FVector2D(Rayon,Rayon));
    if(Min==Zone.Min && Max==Zone.Max)return;
    Zone.Min=Min;Zone.Max=Max;Zone.Vider();
    TSet<int32> A,B;
    for(int32 X=Min.X;X<=Max.X;++X)for(int32 Y=Min.Y;Y<=Max.Y;++Y)
        if(auto* T=Grille.Find(FIntPoint(X,Y)))
        {
            A.Append(T->Rues);
            B.Append(T->Fleuves);
        }
    Zone.Lignes=A.Array();Zone.Eau=B.Array();
    Zone.Lignes.Sort([&](int32 U,int32 V){return Rues[U].Style<Rues[V].Style;});
}
FString FPlan::Identifier(FVector P,double Cap,const FZone& Zone)const
{
    const FVector Sens(FMath::Cos(Cap),FMath::Sin(Cap),0.);
    double D=19.*19.;int32 Id=0;
    for(int32 I:Zone.Lignes)
    {
        const auto& R=Rues[I];
        if(!R.Nom || !Noms.IsValidIndex(R.Nom))continue;
        FVector A(R.A),B(R.B),V=B-A;
        const double K=FMath::Clamp(((P-A)|V)/FMath::Max(.001,V.SizeSquared()),0.,1.);
        const auto Delta=A+K*V-P;
        const double E=Delta.SizeSquared()+3.*Delta.Z*Delta.Z+35.*(1.-FMath::Abs(V.GetSafeNormal2D()|Sens));
        if(E<D){Id=R.Nom;D=E;}
    }
    return Id?Noms[Id]:FString();
}
}
