#pragma once

#include "CoreMinimal.h"

class AHUD;
class ASportsCar;
class UCanvas;
struct FDriveCanvas;

class FDriveUI
{
public:
    void Begin(ASportsCar& Car, bool Testing);
    void AdjustScore(int32 Delta);
    void Tick(ASportsCar& Car);
    void Draw(ASportsCar& Car, AHUD& Hud, UCanvas& Canvas);

private:
    enum class EPage { Welcome, Driving, Pause, Races, Map, Setup, Assists, Help, Room };
    EPage Page = EPage::Welcome;
    EPage Parent = EPage::Welcome;
    int32 Selected = 0;
    bool HasPin = false;
    FVector Pin = FVector::ZeroVector;
    bool ShowMap = true;
    bool TrafficBeforeRace = true;
    bool InRace = false;
    bool Click = false;
    FVector2D Pointer = FVector2D(-1, -1);
    FVector2D PreviousPointer = FVector2D(-1, -1);
    float Hints = 6;
    float LastDamage = 0;
    bool SaveRecord = false;
    int32 Score = 0;
    int32 Record = 0;
    int32 Pending = 0;
    int32 Multiplier = 1;
    float ComboTime = 0;
    float LastSide = 0;
    FString Message;
    FString Invitation;
    FString RoomFeedback;

    struct FPass
    {
        float Gap = 0;
        float Side = 0;
    };
    TArray<FPass> Passes;

    void Open(ASportsCar& Car, EPage Next);
    void Activate(ASportsCar& Car, int32 Choice, int32 Direction = 1);
    void SyncSettings(ASportsCar& Car, bool Save);
    void UpdateScore(ASportsCar& Car, float Dt);
    TArray<FString> Choices(const ASportsCar& Car) const;
    void DrawMenu(ASportsCar& Car, FDriveCanvas& Screen);
    void DrawMap(ASportsCar& Car, FDriveCanvas& Screen, bool Full);
    void DrawInstruments(ASportsCar& Car, FDriveCanvas& Screen);
};
