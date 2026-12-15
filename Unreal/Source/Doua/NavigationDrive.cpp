#include "NavigationDrive.h"
#include "GameFramework/HUD.h"
#include "Algo/Reverse.h"
#include "Misc/ConfigCacheIni.h"
#include "Serialization/MemoryReader.h"

namespace
{
constexpr TCHAR Records[] = TEXT("LaDoua.Records");

FString RecordKey(int32 Race)
{
    return FString::Printf(TEXT("Course%d"), Race);
}
}

void FDriveNavigation::Build()
{
    TArray<uint8> Bytes;
    const FString File = FPaths::ProjectContentDir() / TEXT("City/Navigation.bin");
    if (!FFileHelper::LoadFileToArray(Bytes, *File)) return;
    FMemoryReader Reader(Bytes);
    auto Read = [&]()
    {
        int32 Value = 0;
        Reader << Value;
        return Value;
    };
    if (Read() != 0x3156414e) return;
    const int32 Count = Read();
    if (Count < 1 || Count > 50000) return;
    Nodes.SetNum(Count);
    for (FNode& Node : Nodes)
    {
        Node.Point.X = Read();
        Node.Point.Y = Read();
        Node.Point.Z = Read();
        Node.Width = Read();
        const int32 Links = Read();
        if (Links < 1 || Links > 64) return;
        for (int32 I = 0; I < Links; ++I)
        {
            const int32 Next = Read();
            if (!Nodes.IsValidIndex(Next)) return;
            Node.Links.Add(Next);
        }
    }

    for (int32 I = 0; I < Nodes.Num(); ++I)
    {
        for (int32 Next : Nodes[I].Links)
        {
            if (Next < I && Nodes[Next].Links.Contains(I)) continue;
            Roads.Add(Nodes[I].Point);
            Roads.Add(Nodes[Next].Point);
        }
    }
    const int32 Races = Read();
    if (Races != 3) return;
    for (int32 Race = 0; Race < Races; ++Race)
    {
        const int32 Size = Read();
        if (Size < 2 || Size > Count) return;
        auto& Track = Tracks.AddDefaulted_GetRef();
        for (int32 I = 0; I < Size; ++I)
        {
            const int32 Id = Read();
            if (Reader.IsError() || !Nodes.IsValidIndex(Id)) return;
            Track.Add(Id);
        }
    }
    RaceNames = {TEXT("Sprint Coubertin"), TEXT("Circuit de la Physique"), TEXT("Tour de La Doua")};
}

int32 FDriveNavigation::Closest(FVector Location) const
{
    int32 Index = INDEX_NONE;
    double Best = TNumericLimits<double>::Max();
    for (int32 I = 0; I < Nodes.Num(); ++I)
    {
        const double D = FVector::DistSquared2D(Location, Nodes[I].Point);
        if (D < Best)
        {
            Best = D;
            Index = I;
        }
    }
    return Index;
}

FVector FDriveNavigation::Point(int32 Index) const
{
    return Nodes[Path[Index]].Point;
}

FVector FDriveNavigation::Forward(int32 Index) const
{
    const FVector A = Point(FMath::Max(0, Index - 1));
    const FVector B = Point(FMath::Min(Path.Num() - 1, Index + 1));
    return (B - A).GetSafeNormal2D();
}

FTransform FDriveNavigation::NearestRoad(FVector Target) const
{
    const int32 Index = Closest(Target);
    if (Index == INDEX_NONE || Nodes[Index].Links.IsEmpty()) return Respawn();
    const FNode& Node = Nodes[Index];
    const FVector Ahead = Nodes[Node.Links[0]].Point;
    return FTransform((Ahead - Node.Point).Rotation(), Node.Point);
}

FTransform FDriveNavigation::Respawn() const
{
    if (RaceIndex == INDEX_NONE || bFinished)
    {
        return FTransform(FRotator(0, 72.55, 0), FVector(-6880, -2140, -48));
    }
    const int32 Index = Checkpoint == 0 ? 0 : Gates[Checkpoint - 1];
    return FTransform(Forward(Index).Rotation(), Point(Index));
}

void FDriveNavigation::Stop()
{
    RaceIndex = INDEX_NONE;
    Checkpoint = 0;
    Countdown = Elapsed = BestTime = DistanceMeters = Refresh = 0;
    bFinished = bNewRecord = false;
    Path.Reset();
    Route.Reset();
    Gates.Reset();
    Checkpoints.Reset();
    Instruction.Reset();
}

void FDriveNavigation::StartRace(int32 Index)
{
    if (!RaceNames.IsValidIndex(Index)) return;
    Stop();
    RaceIndex = Index;
    Path = Tracks[Index];
    Countdown = 3;
    Previous = Point(0);
    GConfig->GetFloat(Records, *RecordKey(Index), BestTime, GGameUserSettingsIni);

    // Keep gates clear of intersections. A short approach after the last
    // bend makes the physical plane unambiguous in either camera view.
    double SinceGate = 0;
    for (int32 I = 1; I < Path.Num(); ++I)
    {
        SinceGate += FVector::Distance(Point(I), Point(I - 1));
        if (I != Path.Num() - 1)
        {
            if (SinceGate < 10500 || Nodes[Path[I]].Links.Num() > 2) continue;
            if (FVector::Dist2D(Point(I), Point(Path.Num() - 1)) < 4200) continue;
            if (FVector::DotProduct(Forward(I), Forward(I - 1)) < .97) continue;
        }
        Gates.Add(I);
        Checkpoints.Add(Point(I));
        SinceGate = 0;
    }
    UpdateRoute(Previous);
}

void FDriveNavigation::RouteTo(FVector From, FVector To)
{
    Stop();
    if (Nodes.IsEmpty()) return;
    const int32 Start = Closest(From);
    const int32 End = Closest(To);
    struct FStep
    {
        double Cost;
        int32 Id;
        bool operator<(const FStep& Other) const { return Cost < Other.Cost; }
    };
    TArray<double> Cost;
    TArray<int32> Parent;
    TArray<FStep> Queue;
    Cost.Init(TNumericLimits<double>::Max(), Nodes.Num());
    Parent.Init(INDEX_NONE, Nodes.Num());
    Cost[Start] = 0;
    Queue.HeapPush(FStep{0, Start});
    while (!Queue.IsEmpty())
    {
        FStep Step;
        Queue.HeapPop(Step);
        if (Step.Id == End) break;
        if (Cost[Step.Id] < Step.Cost) continue;
        const FNode& Node = Nodes[Step.Id];
        for (int32 Next : Node.Links)
        {
            const double NewCost = Step.Cost + FVector::Distance(Node.Point, Nodes[Next].Point);
            if (NewCost >= Cost[Next]) continue;
            Cost[Next] = NewCost;
            Parent[Next] = Step.Id;
            Queue.HeapPush(FStep{NewCost, Next});
        }
    }

    if (End != Start && Parent[End] == INDEX_NONE) return;
    for (int32 I = End; I != INDEX_NONE; I = Parent[I]) Path.Add(I);
    Algo::Reverse(Path);
    Previous = From;
    UpdateRoute(From);
}

void FDriveNavigation::UpdateRoute(FVector Position)
{
    const int32 First = Checkpoint > 0 ? Gates[Checkpoint - 1] : 0;
    const int32 Last = Gates.IsValidIndex(Checkpoint) ? Gates[Checkpoint] : Path.Num() - 1;
    int32 Nearest = First;
    for (int32 I = First + 1; I <= Last; ++I)
    {
        if (FVector::DistSquared2D(Point(I), Position) < FVector::DistSquared2D(Point(Nearest), Position))
        {
            Nearest = I;
        }
    }
    Route.Reset();
    Route.Add(Position);
    double Distance = 0;
    for (int32 I = Nearest; I < Path.Num(); ++I)
    {
        if (I == Nearest && I < Last && FVector::DotProduct(Position - Point(I), Forward(I)) > 0) continue;
        Distance += FVector::Distance(Route.Last(), Point(I));
        Route.Add(Point(I));
    }
    DistanceMeters = Distance / 100.;
    Instruction = TEXT("Tout droit");
    if (DistanceMeters < 40) Instruction = TEXT("Arrivée");
    if (RaceIndex != INDEX_NONE && Nearest == Last && FVector::DotProduct(Position - Point(Last), Forward(Last)) > 0)
    {
        Instruction = TEXT("Porte manquée • Faites demi-tour");
        return;
    }
    double Ahead = 0;
    for (int32 I = Nearest + 1; I < Path.Num() - 1 && Ahead < 11000; ++I)
    {
        Ahead += FVector::Distance(Point(I), Point(I - 1));
        const FVector In = Forward(I - 1);
        const FVector Out = Forward(I + 1);
        if (FVector::DotProduct(In, Out) > .72) continue;
        const TCHAR* Turn = FVector::CrossProduct(In, Out).Z > 0 ? TEXT("À droite") : TEXT("À gauche");
        Instruction = FString::Printf(TEXT("%s dans %d m"), Turn, FMath::RoundToInt(Ahead / 100));
        break;
    }
}

// Same gate-plane and anti-teleport test as src/race.js, in centimetres.
bool FDriveNavigation::Crossed(FVector Position) const
{
    const int32 Gate = Gates[Checkpoint];
    const FVector Direction = Forward(Gate);
    const FVector Center = Point(Gate);
    const double Before = FVector::DotProduct(Previous - Center, Direction);
    const double After = FVector::DotProduct(Position - Center, Direction);
    if (Before >= 0 || After < 0 || FVector::Dist2D(Previous, Position) > 1500) return false;
    const FVector Hit = FMath::Lerp(Previous, Position, Before / (Before - After));
    return FMath::Abs(Hit.Z - Center.Z) < 225 && FVector::Dist2D(Hit, Center) <= Nodes[Path[Gate]].Width + 45;
}

void FDriveNavigation::Tick(FVector Position, float Dt)
{
    if (Path.IsEmpty() || bFinished) return;
    if (Countdown > 0)
    {
        Countdown = FMath::Max(0.f, Countdown - Dt);
        Previous = Position;
        return;
    }
    if (RaceIndex != INDEX_NONE)
    {
        Elapsed += Dt;
        if (Crossed(Position))
        {
            ++Checkpoint;
            Refresh = 0;
            if (Checkpoint == Gates.Num())
            {
                bFinished = true;
                bNewRecord = BestTime <= 0 || Elapsed < BestTime;
                if (bNewRecord)
                {
                    BestTime = Elapsed;
                    GConfig->SetFloat(Records, *RecordKey(RaceIndex), BestTime, GGameUserSettingsIni);
                    GConfig->Flush(false, GGameUserSettingsIni);
                }
                Route.Reset();
                Instruction = TEXT("Course terminée");
                DistanceMeters = 0;
                return;
            }
        }
    }
    else if (FVector::Dist2D(Position, Nodes[Path.Last()].Point) < 700)
    {
        Stop();
        Instruction = TEXT("Destination atteinte");
        return;
    }

    Previous = Position;
    Refresh -= Dt;
    if (Refresh <= 0)
    {
        UpdateRoute(Position);
        if (RaceIndex == INDEX_NONE && Route.Num() >= 2 && FVector::Dist2D(Position, Route[1]) > 2700)
        {
            RouteTo(Position, Nodes[Path.Last()].Point);
        }
        Refresh = .2f;
    }
}

void FDriveNavigation::DrawGuidance(AHUD* Hud) const
{
    if (!Hud || Route.Num() < 2) return;
    const FLinearColor Color = RaceIndex == INDEX_NONE
        ? FLinearColor(.07f, .8f, 1.f, .82f) : FLinearColor(.66f, 1.f, .04f, .86f);
    auto Line = [&](FVector A, FVector B, float Thickness)
    {
        const FVector From = Hud->Project(A);
        const FVector To = Hud->Project(B);
        if (From.Z > 0 && To.Z > 0) Hud->DrawLine(From.X, From.Y, To.X, To.Y, Color, Thickness);
    };

    double NextArrow = 850;
    for (int32 I = 1; I < Route.Num(); ++I)
    {
        const FVector Segment = Route[I] - Route[I - 1];
        const double Length = Segment.Size();
        if (Length < 1) continue;
        const FVector Front = Segment / Length;
        const FVector Side = FVector::CrossProduct(FVector::UpVector, Front);
        while (NextArrow <= Length)
        {
            const FVector Tip = Route[I - 1] + Front * NextArrow + FVector(0, 0, 18);
            if (FVector::Dist2D(Previous, Tip) > 6500) break;
            Line(Tip, Tip - Front * 95 + Side * 65, 3);
            Line(Tip, Tip - Front * 95 - Side * 65, 3);
            NextArrow += 790;
        }
        if (FVector::Dist2D(Previous, Route[I]) > 6500) break;
        NextArrow -= Length;
    }

    if (!Gates.IsValidIndex(Checkpoint)) return;
    const int32 Gate = Gates[Checkpoint];
    const FVector Center = Point(Gate);
    if (FVector::Dist2D(Previous, Center) > 15000) return;
    const FVector Wing = FVector::CrossProduct(FVector::UpVector, Forward(Gate)) * Nodes[Path[Gate]].Width;
    const FVector Top(0, 0, 410);
    Line(Center + Wing, Center + Wing + Top, 4);
    Line(Center - Wing, Center - Wing + Top, 4);
    Line(Center + Wing + Top, Center - Wing + Top, 4);
}

