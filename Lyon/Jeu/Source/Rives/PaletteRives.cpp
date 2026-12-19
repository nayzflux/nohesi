#include "PaletteRives.h"
#include "Materials/Material.h"
#include "Engine/Texture2D.h"
#include "Engine/StaticMesh.h"
#include "Components/StaticMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "GameFramework/Actor.h"

namespace Lyon
{
static UMaterialInterface* ParentMateriau(const FString& Nom)
{
    const FString Obj=FString::Printf(TEXT("/Game/Rives/%s.%s"),*Nom,*Nom);
    auto* M=LoadObject<UMaterialInterface>(nullptr,*Obj);
    if(!M) UE_LOG(LogTemp,Error,TEXT("LYON | Matériau absent %s"),*Nom);
    return M?M:UMaterial::GetDefaultMaterial(MD_Surface);
}
void FPalette::LireCatalogue()
{
    if(!FParse::Param(FCommandLine::Get(),TEXT("LyonNatif")) || FParse::Param(FCommandLine::Get(),TEXT("NoLyonNatif")))return;
    if(const auto D=Document(TEXT("natifs")))
    {
        for(const auto& Ligne:D->GetArrayField(TEXT("objets")))
        {
            auto O=Ligne->AsObject();
            if(O->GetBoolField(TEXT("foliage")))continue;
            const auto& Lods=O->GetArrayField(TEXT("lods"));
            if(Lods.Num()!=1 || Lods[0]->AsArray().Num()!=1)continue;
            const FString Cle=Lods[0]->AsArray()[0]->AsObject()->GetStringField(TEXT("f"));
            const FString Long=O->GetStringField(TEXT("asset"));
            if(!Long.StartsWith(TEXT("/Game/Rives/")))continue;
            Bibliotheque.Emplace(Cle,FObjet{Long+TEXT(".")+FPaths::GetCleanFilename(Long),Triplet(O->GetArrayField(TEXT("origin"))),O->GetBoolField(TEXT("nanite"))});
        }
    }
}
UMaterialInstanceDynamic* FPalette::Creer(const FLot& L,const FPaquet& P)
{
    bool Voiture=L.Couche==TEXT("auto") || L.Couche==TEXT("parc");
    const FString& S=L.Matiere;
    FString Nom=TEXT("M_Couleur");
    float Rough=.69f, M=0, E=0, Spec=.39f;
    FLinearColor Tint=FLinearColor::White;
    static const TSet<FString> Sols={TEXT("stone"),TEXT("concrete"),TEXT("asphalt"),TEXT("smoothroad"),TEXT("earth"),TEXT("grass"),
        TEXT("brick"),TEXT("paving"),TEXT("bark"),TEXT("planebark"),TEXT("wood"),TEXT("metal"),TEXT("roof"),TEXT("zinc")};
    if(!P.Mips.IsEmpty())Nom=TEXT("M_Atlas");
    else if(S==TEXT("water"))Nom=TEXT("M_Fleuve");
    else if(S==TEXT("leaf"))Nom=TEXT("M_Feuilles");
    else if(S==TEXT("fenetre"))Nom=TEXT("M_Fenetre");
    else if(S==TEXT("facade"))Nom=TEXT("M_Facade");
    else if(S==TEXT("vitre"))Nom=TEXT("M_Vitre");
    else if(S==TEXT("ardoise"))Nom=TEXT("MI_ardoise");
    else if(Sols.Contains(S))
    {
        Nom=TEXT("MI_")+S;
        if(S==TEXT("asphalt") && L.Couche!=TEXT("axes"))Nom=TEXT("MI_asphalt4k");
        if(S==TEXT("metal"))M=.65f;
        if(S==TEXT("zinc"))M=.96f;
    }
    else if(S==TEXT("glass") || S==TEXT("basin")){ Rough=.082f;Spec=.69f;M=.11f; }
    else if(S==TEXT("carpaint")){ Nom=TEXT("M_Carrosserie");M=.62f;Rough=.235f;Spec=.61f; }
    else if(S==TEXT("chrome")) {M=.81f;Rough=.256f;Spec=.52f;}
    else if(S==TEXT("blackmetal")) {M=.67f;Rough=.295f;}
    else if(S==TEXT("plastic")) {M=.04f;Rough=.44f;}
    else if(S==TEXT("rubber")) {Rough=.66f;Spec=.29f;}
    else if(S==TEXT("fabric")) {Rough=.53f;}
    else if(S==TEXT("light")) {Rough=.18f;E=Voiture?4.2f:1.6f;}
    else if(S.EndsWith(TEXT("light"))) {Rough=.21f;E=4.f;}
    else if(S==TEXT("screen")) {M=.10f;Rough=.24f;E=1.22f;}
    else if(S==TEXT("paint")) {Rough=.57f;Spec=.34f;}
    if(L.Couche==TEXT("pont") && S==TEXT("glass")){E=Nuit*58.f;Tint=FLinearColor(1.f,.72f,.55f);}
    if(S==TEXT("lampadaire")){E=Nuit*38.f;Tint=FLinearColor(1.f,.82f,.62f);}
    if(L.Couche==TEXT("photo")){E=.17f;Spec=.11f;Rough=.85f;}
    if(L.Couche==TEXT("terrain")) {Spec=.20f;Rough=.82f;}
    auto* Mat=UMaterialInstanceDynamic::Create(ParentMateriau(Nom),GetTransientPackage());
    if(!P.Mips.IsEmpty())
    {
        if(auto* T=P.Texture())Mat->SetTextureParameterValue(TEXT("Carte"),T);
    }
    if(Nom==TEXT("M_Vitre"))Mat->SetScalarParameterValue(TEXT("Opacity"),L.Couche==TEXT("auto")?.31f:.54f);
    if(Nom==TEXT("M_Carrosserie") || Nom==TEXT("M_Atlas") || Nom==TEXT("M_Couleur") || Nom.StartsWith(TEXT("MI_")))
    {
        Mat->SetVectorParameterValue(TEXT("Tint"),Tint);
        Mat->SetScalarParameterValue(TEXT("Metal"),M);
        if(!Nom.StartsWith(TEXT("MI_")))
        {
            Mat->SetScalarParameterValue(TEXT("Lit"),E);
            Mat->SetScalarParameterValue(TEXT("Rough"),Rough);
            Mat->SetScalarParameterValue(TEXT("Spec"),Spec);
        }
        if(!Voiture) Mat->SetScalarParameterValue(TEXT("Wet"),Eau);
    }
    if(S==TEXT("facade") || S==TEXT("fenetre"))Mat->SetScalarParameterValue(TEXT("Lit"),Nuit*2.f);
    return Mat;
}
UMaterialInstanceDynamic* FPalette::Surface(const FLot& L,const FPaquet& P)
{
    if(!P.Mips.IsEmpty())
    {
        const FString Id=L.Atlas.IsEmpty()?L.Fichier:L.Atlas;
        TWeakObjectPtr<UMaterialInstanceDynamic>& Ref=Atlas.FindOrAdd(Id);
        if(!Ref.IsValid())Ref=Creer(L,P);
        return Ref.Get();
    }
    FString Id=L.Couche+TEXT("/")+L.Matiere+TEXT("/")+L.Groupe;
    if(auto* Ptr=Permanents.Find(Id))return Ptr->Get();
    auto* M=Creer(L,P);
    Permanents.Emplace(Id,TStrongObjectPtr<UMaterialInstanceDynamic>(M));
    return M;
}
void FPalette::Ambiance(float Humidite,float Obscurite)
{
    Eau=Humidite;Nuit=Obscurite;
    for(auto& K:Permanents)
    {
        auto* M=K.Value.Get();
        if(K.Key.StartsWith(TEXT("pont/glass/")))M->SetScalarParameterValue(TEXT("Lit"),Nuit*58.f);
        if(K.Key.Contains(TEXT("/lampadaire/")))M->SetScalarParameterValue(TEXT("Lit"),Nuit*38.f);
        if(K.Key.Contains(TEXT("/facade/")) || K.Key.Contains(TEXT("/fenetre/")))
            M->SetScalarParameterValue(TEXT("Lit"),Nuit*2.f);
        if(!K.Key.StartsWith(TEXT("auto/")) && !K.Key.StartsWith(TEXT("parc/")))
            M->SetScalarParameterValue(TEXT("Wet"),Eau);
    }
    for(auto& K:Atlas)if(K.Value.IsValid())K.Value->SetScalarParameterValue(TEXT("Wet"),Eau);
}
void FPalette::Signal(float Temps,bool FeuxStop)
{
    for(auto& K:Permanents)
    {
        if(!K.Key.Contains(TEXT("light/")))continue;
        if(K.Key.StartsWith(TEXT("auto/redlight/")))K.Value->SetScalarParameterValue(TEXT("Lit"),FeuxStop?21.f:2.4f);
        if(!K.Key.StartsWith(TEXT("mobilier/")))continue;
        bool Axe=K.Key.Contains(TEXT("_axe")),Quai=K.Key.Contains(TEXT("_quai"));
        if(!Axe && !Quai)continue;
        float Phase=FMath::Fmod(Temps+(K.Key.Contains(TEXT("est_"))?18.f:0.f),80.f);
        bool Pieton=K.Key.EndsWith(TEXT("_pieton"));
        bool Vert=Axe?Phase<(Pieton?28.f:35.f):Phase>=40.f && Phase<(Pieton?68.f:75.f);
        bool Orange=!Pieton && (Axe?Phase>=35.f && Phase<38.f:Phase>=75.f && Phase<78.f);
        bool On=K.Key.Contains(TEXT("/redlight/"))?!Vert&&!Orange:(K.Key.Contains(TEXT("/amberlight/"))?Orange:Vert);
        K.Value->SetScalarParameterValue(TEXT("Lit"),On?17.f:0.f);
        K.Value->SetVectorParameterValue(TEXT("Tint"),On?FLinearColor::White:FLinearColor(.025f,.025f,.025f));
    }
}
UStaticMeshComponent* FPalette::Installer(AActor* Owner,const FLot& L,const FPaquet& P,USceneComponent* Parent,bool Mobile,FVector Pivot,const TArray<FTransform>* Instances)
{
    if(Instances && Instances->IsEmpty())return nullptr;
    auto* Mat=Surface(L,P);
    UStaticMesh* Mesh=nullptr;
    FVector Origine=FVector::ZeroVector;
    if(!Mobile && !Instances && !Bibliotheque.IsEmpty())
        if(const auto* Ob=Bibliotheque.Find(L.Fichier))
        {
            Mesh=LoadObject<UStaticMesh>(nullptr,*Ob->Chemin);
            if(Mesh)
            {
                Origine=Ob->Origine;
                ++Natifs;
                if(Ob->Nanite)++Nanites;
            }
        }
    if(!Mesh)Mesh=P.Maillage(Mat,Pivot);
    if(!Mesh)return nullptr;
    UStaticMeshComponent* C=nullptr;
    if(Instances) C=NewObject<UInstancedStaticMeshComponent>(Owner,NAME_None,RF_Transient);
    else C=NewObject<UStaticMeshComponent>(Owner,NAME_None,RF_Transient);
    C->SetupAttachment(Parent);
    C->SetMobility(Mobile?EComponentMobility::Movable:EComponentMobility::Static);
    C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    C->SetCanEverAffectNavigation(false);
    C->SetGenerateOverlapEvents(false);
    C->SetStaticMesh(Mesh);
    C->SetMaterial(0,Mat);
    if(!Origine.IsNearlyZero())C->SetRelativeLocation(Origine*100.);
    if(L.Matiere==TEXT("carpaint") || (L.Couche==TEXT("pont") && L.Role==TEXT("road")))
        UE_LOG(LogTemp,Display,TEXT("LYON | Affectation %s -> %s (%s), %s"),*L.Fichier,*GetNameSafe(C->GetMaterial(0)),*GetNameSafe(Mesh->GetMaterial(0)),*GetNameSafe(Mat->GetMaterial()));
    C->SetCastShadow(L.Couche!=TEXT("horizon") && L.Couche!=TEXT("terrain") && L.Role!=TEXT("decal") && L.Matiere!=TEXT("vitre") && L.Matiere!=TEXT("water") && L.Couche!=TEXT("photo"));
    if(Instances)
        CastChecked<UInstancedStaticMeshComponent>(C)->AddInstances(*Instances,false,false,false);
    C->RegisterComponent();
    return C;
}
}
