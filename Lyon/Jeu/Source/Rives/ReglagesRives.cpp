#include "RivesMode.h"
#include "GameFramework/GameUserSettings.h"
#include "GameFramework/PlayerInput.h"
#include "GameFramework/PlayerController.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "UnrealClient.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Misc/ConfigCacheIni.h"

namespace
{
constexpr const TCHAR* Section=TEXT("Rives.Preferences");
struct FEntree { const TCHAR* Nom;int32 FPreferencesRives::* Champ;int32 Min,Max,Pas;bool Boucle; };
constexpr FEntree Reglages[]={
    {TEXT("Direction"),&FPreferencesRives::Direction,0,2,1,true},
    {TEXT("Zone"),&FPreferencesRives::Zone,3,28,1,false},
    {TEXT("Sensibilite"),&FPreferencesRives::Sensibilite,20,220,10,false},
    {TEXT("Inversion"),&FPreferencesRives::Inversion,0,1,1,true},
    {TEXT("RegardDirect"),&FPreferencesRives::RegardDirect,0,1,1,true},
    {TEXT("ChampSiege"),&FPreferencesRives::ChampSiege,65,112,1,false},
    {TEXT("Hauteur"),&FPreferencesRives::Hauteur,-9,10,1,false},
    {TEXT("Avance"),&FPreferencesRives::Avance,-14,13,1,false},
    {TEXT("Taille"),&FPreferencesRives::Taille,80,130,5,false},
    {TEXT("Rendu"),&FPreferencesRives::Rendu,0,2,1,true},
    {TEXT("Miroirs"),&FPreferencesRives::Miroirs,0,3,1,true},
    {TEXT("Disposition"),&FPreferencesRives::Disposition,0,3,1,true}
};
static_assert(UE_ARRAY_COUNT(Reglages)==int32(EOption::Ecran));
}
void FPreferencesRives::Charger()
{
    for(const auto& Ligne:Reglages)
    {
        int32 Lu;
        if(GConfig->GetInt(Section,Ligne.Nom,Lu,GGameUserSettingsIni))
            this->*Ligne.Champ=FMath::Clamp(Lu,Ligne.Min,Ligne.Max);
    }
}
void FPreferencesRives::Sauver()const
{
    for(const auto& Ligne:Reglages)GConfig->SetInt(Section,Ligne.Nom,this->*Ligne.Champ,GGameUserSettingsIni);
    GConfig->Flush(false,GGameUserSettingsIni);
}
void FPreferencesRives::Ajuster(EOption Option,int32 Delta)
{
    if(Option==EOption::Reinitialiser){*this=FPreferencesRives();return;}
    if(int32(Option)<0 || int32(Option)>=int32(EOption::Ecran))return;
    const auto& R=Reglages[int32(Option)];
    int32& V=this->*R.Champ;
    V+=Delta*R.Pas;
    if(R.Boucle && V>R.Max)V=R.Min;
    else if(R.Boucle && V<R.Min)V=R.Max;
    V=FMath::Clamp(V,R.Min,R.Max);
}
FString FPreferencesRives::Valeur(EOption Option) const
{
    switch(Option)
    {
    case EOption::Profil:return Direction==0?TEXT("Souple"):Direction==1?TEXT("Équilibrée"):TEXT("Vive");
    case EOption::Stick:return FString::Printf(TEXT("%d %%"),Zone);
    case EOption::Souris:return FString::Printf(TEXT("%d %%"),Sensibilite);
    case EOption::Inverser:return Inversion?TEXT("Inversé"):TEXT("Normal");
    case EOption::Regard:return RegardDirect?TEXT("Regard libre"):TEXT("Clic droit");
    case EOption::Champ:return FString::Printf(TEXT("%d°"),ChampSiege);
    case EOption::SiegeH:return FString::Printf(TEXT("%+d cm"),Hauteur);
    case EOption::SiegeX:return FString::Printf(TEXT("%+d cm"),Avance);
    case EOption::Taille:return FString::Printf(TEXT("%d %%"),Taille);
    case EOption::Miroirs:return Miroirs==0?TEXT("Désactivés"):Miroirs==1?TEXT("15 Hz"):Miroirs==2?TEXT("30 Hz"):TEXT("60 Hz");
    case EOption::Disposition:return Disposition==0?TEXT("Automatique"):Disposition==1?TEXT("Complets"):Disposition==2?TEXT("Compacts"):TEXT("Vitesse seule");
    case EOption::Rendu:return Rendu==0?TEXT("Fluidité"):Rendu==1?TEXT("Équilibré"):TEXT("Natif");
    default:return FString();
    }
}
void ARivesMode::ConfigurerEntrees()
{
    if(!Test && !Chauffe && !Capture && !Verification)
    {
        Pref.Charger();
        bool Fenetre=false;
        GConfig->GetBool(Section,TEXT("Fenetre"),Fenetre,GGameUserSettingsIni);
        if(GetWorld()->WorldType==EWorldType::Game && !FApp::IsUnattended() &&
           !FParse::Param(FCommandLine::Get(),TEXT("Windowed")) &&
           !FParse::Param(FCommandLine::Get(),TEXT("Fullscreen")) &&
           !FParse::Param(FCommandLine::Get(),TEXT("RenderOffscreen")))
        {
            AppliquerFenetre(Fenetre,false);
        }
    }
    FParse::Value(FCommandLine::Get(),TEXT("-LyonEchelle="),RenduForce);
    if(auto* In=Joueur->PlayerInput.Get())
    {
        // Les réglages hérités d'Unreal ne doivent pas doubler les raccourcis du jeu.
        In->DebugExecBindings.RemoveAll([](const FKeyBind& B){
            return B.Key==EKeys::F1 || B.Key==EKeys::F2 || B.Key==EKeys::F3 || B.Key==EKeys::F4 || B.Key==EKeys::F5
                || B.Key==EKeys::Semicolon || B.Key==EKeys::LeftShift || B.Key==EKeys::RightShift;
        });
        for(FKey K:{EKeys::MouseX,EKeys::MouseY,EKeys::Gamepad_LeftX,EKeys::Gamepad_LeftY,EKeys::Gamepad_RightX,EKeys::Gamepad_RightY,
                     EKeys::Gamepad_LeftTriggerAxis,EKeys::Gamepad_RightTriggerAxis})
        {
            FInputAxisProperties P;
            In->GetAxisProperties(K,P);
            P.DeadZone=0.f;P.Sensitivity=1.f;P.Exponent=1.f;P.bInvert=false;
            In->SetAxisProperties(K,P);
        }
        UE_LOG(LogTemp,Display,TEXT("LYON_COMMANDES | F1 affectée à l'aide, %d raccourcis moteur restants"),In->DebugExecBindings.Num());
    }
    ReglerAffichage(true);
}
bool ARivesMode::PleinEcran()const
{
    if(auto* Client=GetWorld()->GetGameViewport())
        if(Client->Viewport)return Client->Viewport->GetWindowMode()!=EWindowMode::Windowed;
    auto* GS=GEngine?GEngine->GetGameUserSettings():nullptr;
    return GS && GS->GetFullscreenMode()!=EWindowMode::Windowed;
}
void ARivesMode::AppliquerFenetre(bool Fenetre,bool Sauver)
{
    if(!GEngine || Capture || Test || Chauffe || Verification || GetWorld()->WorldType!=EWorldType::Game)return;
    auto* GS=GEngine->GetGameUserSettings();
    if(!GS)return;
    FIntPoint T=GS->GetDesktopResolution();
    if(T.X<640 || T.Y<480)return;
    if(Fenetre)
    {
        if(!Sauver && GS->GetFullscreenMode()==EWindowMode::Windowed)return;
        const double Ratio=FMath::Min(1.,FMath::Min(.88*T.X/1920.,.85*T.Y/1080.));
        T=FIntPoint(int32(1920*Ratio),int32(1080*Ratio));
    }
    const auto Mode=Fenetre?EWindowMode::Windowed:EWindowMode::WindowedFullscreen;
    GS->SetScreenResolution(T);
    GS->SetFullscreenMode(Mode);
    GS->ApplyResolutionSettings(false);
    GS->ConfirmVideoMode();
    if(Sauver)
    {
        GConfig->SetBool(Section,TEXT("Fenetre"),Fenetre,GGameUserSettingsIni);
        GS->SaveSettings();
    }
}
void ARivesMode::ReglerAffichage(bool Force)
{
    if(!Joueur || Test || !GEngine)return;
    FIntPoint Res(0,0);
    Joueur->GetViewportSize(Res.X,Res.Y);
    if(Res.X<64 || Res.Y<64 || (!Force && Res==Resolution))return;
    Resolution=Res;
    // La définition de la scène peut varier indépendamment des glyphes, tracés après TSR.
    const double Pixels=double(Res.X)*Res.Y;
    const int32 Equilibre=FMath::Clamp(int32(FMath::RoundToInt(100.*FMath::Sqrt(3276800./Pixels))),64,100);
    const int32 Fluide=FMath::Clamp(int32(FMath::RoundToInt(100.*FMath::Sqrt(1881600./Pixels))),52,82);
    Pourcentage=RenduForce?FMath::Clamp(RenduForce,45,150):Pref.Rendu==2?100:Pref.Rendu==0?Fluide:Equilibre;
    const int32 Historique=Pref.Rendu==0?100:Pixels<2800000.?200:Pixels<5000000.?155:125;
    if(GetWorld()->WorldType==EWorldType::Game)
    {
        auto Fixer=[](const TCHAR* Nom,int32 V){
            if(IConsoleVariable* Var=IConsoleManager::Get().FindConsoleVariable(Nom))Var->Set(V,ECVF_SetByCode);
        };
        Fixer(TEXT("r.ScreenPercentage"),Pourcentage);
        Fixer(TEXT("r.TSR.History.ScreenPercentage"),Historique);
    }
    UE_LOG(LogTemp,Display,TEXT("LYON_IMAGE | Affichage %dx%d, scène %d %%, historique TSR %d %%"),Res.X,Res.Y,Pourcentage,Historique);
}
