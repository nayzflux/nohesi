#pragma once
#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "PlanRives.h"
#include "TableauRives.generated.h"

class ARivesMode;
namespace Lyon {class FDessin;}
UCLASS()
class ATableauRives : public AHUD
{
    GENERATED_BODY()
public:
    virtual void DrawHUD() override;
private:
    UPROPERTY() TObjectPtr<UFont> Police;
    Lyon::FPlan Plan;
    Lyon::FPlan::FZone Proche,Grand,Quartier;
    FVector PointAdresse=FVector::ZeroVector;
    FString Adresse;
    double DateAdresse=-1.;
    bool Lu=false;
    void PlanVille(Lyon::FDessin& D,ARivesMode& M,float X,float Y,float L,float H,bool Detail);
    void Instruments(Lyon::FDessin& D,ARivesMode& M);
    void Apercu(Lyon::FDessin& D,ARivesMode& M,float X,float Y,float L,const TCHAR* Titre);
    void Panneau(Lyon::FDessin& D,ARivesMode& M);
    void Chargement(Lyon::FDessin& D,ARivesMode& M);
};
