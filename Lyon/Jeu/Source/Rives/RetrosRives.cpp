#include "Conducteur.h"
#include "FichierRives.h"
#include "Camera/CameraComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace
{
// Géométrie exportée avec la carrosserie. U pointe vers la gauche du véhicule,
// donc l'image prise vers l'arrière est retournée une seule fois.
struct FGlace
{
    FVector Centre,U,Haut;
    double L,H;
    bool Lire(const FJsonObject& Glaces,const TCHAR* Id)
    {
        const Lyon::FDocument* O=nullptr;
        if(!Glaces.TryGetObjectField(Id,O))return false;
        Centre=Lyon::Modele(Lyon::Triplet((*O)->GetArrayField(TEXT("centre"))));
        U=Lyon::Modele(Lyon::Triplet((*O)->GetArrayField(TEXT("u"))));
        Haut=Lyon::Modele(Lyon::Triplet((*O)->GetArrayField(TEXT("haut"))));
        L=(*O)->GetNumberField(TEXT("largeur"));H=(*O)->GetNumberField(TEXT("hauteur"));
        return L>.01 && H>.01;
    }
    void Projeter(Lyon::FSommet& V)const
    {
        auto P=FVector(V.Point())-Centre;
        V.U=FMath::Clamp(.5+(P|U)/L,.001,.999);
        V.V=FMath::Clamp(.5-(P|Haut)/H,.001,.999);
    }
};
}
bool AConducteur::ConstruireMiroirs(Lyon::FPaquet& P,const Lyon::FLot& L,USceneComponent* Parent)
{
    if(FParse::Param(FCommandLine::Get(),TEXT("NoLyonRetros")))return false;
    const auto Docs=Lyon::Document(TEXT("berline"));
    const Lyon::FDocument* G=nullptr;
    FGlace Glaces[3];
    if(!Docs || !Docs->TryGetObjectField(TEXT("mirrors"),G) ||
       !Glaces[0].Lire(**G,TEXT("centre")) || !Glaces[1].Lire(**G,TEXT("gauche")) || !Glaces[2].Lire(**G,TEXT("droite")))
    {
        UE_LOG(LogTemp,Warning,TEXT("LYON | Repères des glaces absents. Régénérer la voiture et assembler auto."));
        return false;
    }
    auto* Surface=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Rives/M_Retroviseur.M_Retroviseur"));
    if(!Surface)return false;
    TArray<uint32> Index[3],Sans;
    Sans.Reserve(P.NI);
    const auto* V=P.Sommets();
    // Les trois panneaux portent la couleur de matière 'mirror' de forme.py.
    // Les extraire du lot chromé évite de superposer deux plans à la même profondeur.
    for(int32 K=0;K<P.NI;K+=3)
    {
        const auto* I=P.Indices()+K;
        const auto& A=V[I[0]];
        const int M=L.Groupe==TEXT("cabin")?0:A.Y<0?1:2;
        bool OK=true;
        for(int J=0;J<3 && OK;++J)
        {
            const auto& T=V[I[J]];
            OK=T.R==111 && T.G==136 && T.B==152 && FVector::DistSquared(Glaces[M].Centre,FVector(T.Point()))<.017;
        }
        (OK?Index[M]:Sans).Append(I,3);
    }
    const bool Central=L.Groupe==TEXT("cabin");
    if((Central&&Index[0].IsEmpty())||(!Central&&(Index[1].IsEmpty()||Index[2].IsEmpty())))return false;
    for(int I=0;I<3;++I)
    {
        if(Index[I].IsEmpty())continue;
        Lyon::FPaquet Verre;
        TMap<uint32,uint32> Transfert;
        TArray<Lyon::FSommet> Sommets;
        for(auto& K:Index[I])
        {
            if(uint32* Existe=Transfert.Find(K))K=*Existe;
            else
            {
                auto T=V[K];
                Glaces[I].Projeter(T);
                const uint32 Remplace=Sommets.Add(T);
                Transfert.Add(K,Remplace);K=Remplace;
            }
        }
        Verre.NI=Index[I].Num();Verre.NV=Sommets.Num();
        Verre.Bloc.SetNumZeroed(16+Verre.NV*32+4*Verre.NI);
        auto* Debut=Verre.Bloc.GetData()+16;
        FMemory::Memcpy(Debut,Sommets.GetData(),Verre.NV*32);
        FMemory::Memcpy(Debut+Verre.NV*32,Index[I].GetData(),4*Verre.NI);

        auto* Texture=NewObject<UTextureRenderTarget2D>(this,NAME_None,RF_Transient);
        Texture->ClearColor=FLinearColor(.028f,.05f,.08f);
        Texture->AddressX=TA_Clamp;Texture->AddressY=TA_Clamp;
        Texture->Filter=TF_Bilinear;
        Texture->InitCustomFormat(I==0?896:512,252,PF_FloatRGBA,true);
        Texture->UpdateResourceImmediate(true);
        auto* Mat=UMaterialInstanceDynamic::Create(Surface,this);
        Mat->SetTextureParameterValue(TEXT("Arriere"),Texture);
        Mat->SetScalarParameterValue(TEXT("Gain"),I==0?.94f:.87f);
        ImagesRetro[I]=Mat;
        auto* Mesh=Verre.Maillage(Mat);
        if(!Mesh)return false;
        auto* C=NewObject<UStaticMeshComponent>(this,NAME_None,RF_Transient);
        C->SetupAttachment(Parent);
        C->SetMobility(EComponentMobility::Movable);C->SetStaticMesh(Mesh);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetGenerateOverlapEvents(false);C->SetCanEverAffectNavigation(false);C->SetCastShadow(false);
        C->RegisterComponent();
        Miroirs[I]=C;
        auto* R=NewObject<USceneCaptureComponent2D>(this,NAME_None,RF_Transient);
        R->SetupAttachment(Parent);
        R->SetRelativeLocation(Glaces[I].Centre*100.);
        R->SetRelativeRotation(FRotator(I==0?-2.8:-4.8,I==0?180.:I==1?-164.:164.,0.));
        R->TextureTarget=Texture;
        R->CaptureSource=SCS_SceneColorHDRNoAlpha;
        R->bCaptureEveryFrame=false;
        R->bCaptureOnMovement=false;
        R->bAlwaysPersistRenderingState=true;
        R->PostProcessSettings=Camera->PostProcessSettings;
        R->bUseRayTracingIfEnabled=false;
        R->FOVAngle=I==0?54.f:52.f;
        R->MaxViewDistanceOverride=52000.f;
        R->LODDistanceFactor=2.f;
        R->ShowFlags.SetMotionBlur(false);R->ShowFlags.SetBloom(false);
        R->ShowFlags.SetLumenReflections(false);
        R->ShowFlags.SetDynamicShadows(true);R->ShowFlags.SetAmbientOcclusion(false);
        R->ShowFlags.SetContactShadows(false);R->ShowFlags.SetScreenSpaceReflections(false);
        R->ShowFlags.SetAntiAliasing(false);
        R->HiddenActors.Add(this);
        R->RegisterComponent();
        PrisesRetro[I]=R;
        UE_LOG(LogTemp,Display,TEXT("LYON_RETRO | %d surface %d triangles, %dx%d"),I,Verre.NI/3,Texture->SizeX,Texture->SizeY);
    }
    FMemory::Memcpy(P.Bloc.GetData()+16+P.NV*32,Sans.GetData(),Sans.Num()*4);
    P.NI=Sans.Num();
    return true;
}
void AConducteur::Refleter(double Dt,int32 Qualite,bool Actif,bool Force)
{
    if(PrisesRetro.Num()!=3)return;
    TempsRetro+=Dt;
    const auto F=Camera->GetComponentTransform();
    const double T=FMath::Tan(FMath::DegreesToRadians(Camera->FieldOfView*.5));
    const double Periode=1./(Qualite==1?15.:Qualite==2?30.:60.);
    // Générer uniquement ce qui entre dans le champ et lisser le coût des vues latérales.
    for(int I=0;I<3;++I)
    {
        auto* R=PrisesRetro[I].Get();
        if(!R)continue;
        const auto P=F.InverseTransformPosition(R->GetComponentLocation());
        const bool Visible=Actif && Qualite && P.X>0 && FMath::Abs(P.Y)<T*P.X+15 && FMath::Abs(P.Z)<T*P.X+.1*100;
        if(!Visible)
        {
            // Le dernier reflet reste en place quand le jeu est en pause.
            DansChamp[I]=false;
            if(!Qualite && DernierRetro!=0)ImagesRetro[I]->SetScalarParameterValue(TEXT("Gain"),0.f);
            continue;
        }
        const bool Premiere=!DansChamp[I] || DernierRetro!=Qualite;
        if(Premiere)ImagesRetro[I]->SetScalarParameterValue(TEXT("Gain"),I==0?.94f:.87f);
        if(Force || Premiere || TempsRetro>=Derniers[I]-.0001)
        {
            R->bCameraCutThisFrame=Premiere || Force;
            R->PostProcessSettings=Camera->PostProcessSettings;
            R->CaptureSceneDeferred();
            // Maintenir la cadence sur une horloge absolue, y compris si le jeu tourne à 45 i/s.
            if(Premiere || Force || TempsRetro-Derniers[I]>Periode)
                Derniers[I]=TempsRetro+Periode*(I && Periode>Dt*1.52?.5:1.);
            else Derniers[I]+=Periode;
        }
        DansChamp[I]=true;
    }
    DernierRetro=Qualite;
}
