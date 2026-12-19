#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "Dynamique.h"
#include "InterfaceRives.h"
#include "GuidageRives.h"
#include "RivesMode.generated.h"

class AConducteur;
namespace Lyon {class FMonde;}
UCLASS()
class ARivesMode : public AGameModeBase
{
    GENERATED_BODY()
public:
    ARivesMode();
    virtual void BeginPlay() override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void EndPlay(const EEndPlayReason::Type Raison) override;

    TSharedPtr<Lyon::FMonde> Ville;
    UPROPERTY() TObjectPtr<AConducteur> Pilote;
    Lyon::FConduite Voiture;
    TArray<FVector> Axe;
    int32 Vue=0;
    bool Interface=true, Capture=false, Test=false, Libre=false, Attente=true, Route=true;
    int32 Index=0;
    double Altitude=11.5,Progression=0,Parcouru=0,VitesseCible=0,Horloge=0;
    FVector Point=FVector::ZeroVector;
    FString Message;
    double FinMessage=0;
    FPreferencesRives Pref;
    Lyon::FGuidage GPS;
    EPanneau Panneau=EPanneau::Jeu;
    int32 Selection=0, PageAide=0;
    bool Manette=false,Auto=false,Retro=false,FreinMain=false;
    float GazAffiche=0,FreinAffiche=0,DirectionAffiche=0;
    double VitesseLibre=13.,Zoom=1.,Longueur=0, DebutPanneau=0;
    float Chargement=0,StickLu=0;
    TArray<FCibleRives> Cibles;
    FIntPoint Resolution=FIntPoint::ZeroValue;
    int32 Pourcentage=100;
    float Champ=72.f;
    FVector PositionLibre=FVector::ZeroVector;
    FRotator RotationLibre=FRotator::ZeroRotator;
    FRotator Regard=FRotator::ZeroRotator;
    FVector Halte(int32 N)const;
    int32 NombreChoix()const;
    bool PleinEcran()const;

private:
    UPROPERTY() TObjectPtr<APlayerController> Joueur;
    UPROPERTY() TObjectPtr<AActor> Prairies;
    TArray<double> Abscisses;
    FRotator VueSuivi=FRotator::ZeroRotator;
    FVector VecteurLibre=FVector::ZeroVector;
    FVector2D DernierCurseur=FVector2D(-1.,-1.);
    EPanneau Retour=EPanneau::Jeu;
    int32 ChoixParent=0,MaxAttente=1,BlocageSouris=0;
    double DernierRegard=0,RelanceMenu=0;
    bool Recentre=false,AttendreRelachement=false,MemoFocus=false;
    bool Chauffe=false,Premier=true,Verification=false;
    int32 ToucheMenu=0;
    uint8 VerrouEntrees=0;
    FVector2D CurseurEssai=FVector2D(-1.,-1.);
    int32 Compteur=0, Images=0, DureeCapture=42;
    double Pente=0, Devers=0, TempsReel=0, MaxDur=180;
    double Reprise=0,TempsSignal=0;
    FString Etiquette,Prefixe;
    TArray<TSharedPtr<class FJsonValue>> Plans;
    int32 Plan=0;
    void Prise();
    void Placer(double Distance);
    void Orienter(float Dt);
    void Commandes(float Dt);
    void Rouler(float Dt);
    void Mesurer();
    void Informer(const FString& Texte);
    int32 Proche(FVector P,int32 Depuis,int32 JusquA)const;
    void Photographier();
    void ChangerReference();
    void OuvrirMenu(EPanneau Page,bool Enfant=false);
    void FermerMenu();
    void Valider(int32 Sens=1);
    void AppliquerFenetre(bool Fenetre,bool Sauver);
    void ReglerAffichage(bool Force=false);
    void SuivrePointeur(float Dt);
    void ChangerVue(int32 I);
    void Survol(bool Destination=false);
    void Guider();
    void Teleporter(bool Rappel=false);
    bool PoserVoiture();
    FVector CibleSaut=FVector::ZeroVector,PointRappel=FVector::ZeroVector;
    double CapSaut=0,CapRappel=0;
    bool Transfert=false,DernierSaut=false,EchecSaut=false;
    void ChangerHeure(int32 I);
    void Demarrer(double Distance);
    void ConfigurerEntrees();
    void Sonde(float Dt);
    TSharedPtr<struct FEssaiRives> Essai;
    int32 RenduForce=0,SeuilPrise=0;
    double Balayage=0,Precedente=0;
    TArray<double> Intervalles;
};
