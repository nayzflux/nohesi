#pragma once

#include "CoreMinimal.h"

class AHUD;

class FDriveNavigation
{
public:
    void Build();
    void StartRace(int32 Index);
    void Stop();
    void RouteTo(FVector From, FVector To);
    void Tick(FVector Position, float Dt);
    FTransform Respawn() const;
    FTransform NearestRoad(FVector Target) const;
    void DrawGuidance(AHUD* Hud) const;

    TArray<FVector> Roads;
    TArray<FVector> Route;
    TArray<FVector> Checkpoints;
    TArray<FString> RaceNames;
    int32 RaceIndex = INDEX_NONE;
    int32 Checkpoint = 0;
    float Countdown = 0;
    float Elapsed = 0;
    float BestTime = 0;
    float DistanceMeters = 0;
    bool bFinished = false;
    bool bNewRecord = false;
    FString Instruction;

private:
    struct FNode
    {
        FVector Point;
        int32 Width;
        TArray<int32> Links;
    };

    TArray<FNode> Nodes;
    TArray<TArray<int32>> Tracks;
    TArray<int32> Path;
    TArray<int32> Gates;
    FVector Previous = FVector::ZeroVector;
    float Refresh = 0;

    int32 Closest(FVector Location) const;
    FVector Point(int32 Index) const;
    FVector Forward(int32 Index) const;
    void UpdateRoute(FVector Position);
    bool Crossed(FVector Position) const;
};

