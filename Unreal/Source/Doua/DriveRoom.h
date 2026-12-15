#pragma once

#include "CoreMinimal.h"
#include "CarModel.h"
#include "HttpFwd.h"

class AHUD;
class ASportsCar;
class FJsonObject;

// The game thread polls a single HTTP request. Leaving or changing rooms
// never schedules a callback into a destroyed pawn.
class FDriveRoom
{
public:
    void Begin(ASportsCar* Car);
    void Join(FString Invitation, FString Driver);
    void Tick(float Dt);
    void End();
    bool IsConnected() const;
    void DrawLabels(AHUD* Hud) const;

    FString Status;
    FString Code;

private:
    struct FPeer
    {
        TWeakObjectPtr<AActor> Actor;
        FCarModel Car;
        FString Name;
        FVector Target = FVector::ZeroVector;
        FRotator Rotation = FRotator::ZeroRotator;
        double Speed = 0;
        double Steer = 0;
        float Spin = 0;
        bool Braking = false;
    };

    TWeakObjectPtr<ASportsCar> Player;
    FString Server = TEXT("http://127.0.0.1:4180");
    FString Token;
    FHttpRequestPtr Pending;
    TMap<FString, FPeer> Peers;
    float UntilSync = 0;
    int32 Failures = 0;

    void Send(const FString& Action, const FString& Driver = FString());
    void Receive(const FHttpResponsePtr& Response);
    bool UpdatePeer(const FString& Id, const FJsonObject& Entry);
    void Fail(const FString& Message);
};

