#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Sound/SoundWaveProcedural.h"
#include "PaysageSonore.generated.h"

class UAudioComponent;
struct FSyntheseLyon;

/** Une source stéréo par véhicule piloté. Le mélangeur tire le PCM à son propre rythme. */
UCLASS(Transient)
class UOndeLyon final : public USoundWaveProcedural
{
    GENERATED_BODY()

public:
    explicit UOndeLyon(const FObjectInitializer& Initialiseur);
    virtual int32 OnGeneratePCMAudio(TArray<uint8>& OutAudio, int32 NumSamples) override;
    virtual Audio::EAudioMixerStreamDataFormat::Type GetGeneratedPCMDataFormat() const override;

private:
    friend class UPaysageSonore;
    TSharedPtr<FSyntheseLyon, ESPMode::ThreadSafe> Synthese;
};

/** Son du point d'écoute du joueur. Conduire est appelé sur le fil de jeu. */
UCLASS(ClassGroup=(Lyon), meta=(BlueprintSpawnableComponent))
class UPaysageSonore final : public UActorComponent
{
    GENERATED_BODY()

public:
    UPaysageSonore();
    void Conduire(float DeltaSeconds, float Rpm, float Charge, float Vitesse, int32 Rapport,
                  float Glisse, float Humide, float Fleuve, float Trafic,
                  bool Cockpit, bool Klaxon, bool Tunnel, float Impact);

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Raison) override;

private:
    UPROPERTY(Transient)
    TObjectPtr<UOndeLyon> Onde;

    UPROPERTY(Transient)
    TObjectPtr<UAudioComponent> Lecteur;
};

