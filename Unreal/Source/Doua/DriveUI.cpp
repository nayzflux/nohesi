#include "DriveUI.h"
#include "Drive.h"
#include "CanvasItem.h"
#include "HAL/PlatformApplicationMisc.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Misc/ConfigCacheIni.h"
#include "Styling/CoreStyle.h"

namespace
{
const FLinearColor Acid(FColor(211, 255, 57));
const FLinearColor Snow(FColor(250, 251, 247));
const FLinearColor MutedInk(FColor(182, 195, 214));
const FLinearColor Ink(FColor(17, 23, 38));
const FLinearColor Panel(FColor(12, 20, 38, 229));
const FLinearColor Scarlet(FColor(255, 85, 71));
const TCHAR* SettingsKey = TEXT("RhoneRush.LaDoua");

FString Chrono(float Seconds)
{
    const int32 Centiseconds = FMath::RoundToInt(Seconds * 100);
    return FString::Printf(TEXT("%02d:%02d.%02d"), Centiseconds / 6000, Centiseconds / 100 % 60, Centiseconds % 100);
}

FString Toggle(bool Enabled)
{
    return Enabled ? TEXT("OUI") : TEXT("NON");
}

FVector2D Unit(double Angle)
{
    return FVector2D(FMath::Cos(Angle), FMath::Sin(Angle));
}
}

// Layout uses a 1280 by 720 safe area. Font sizes are rasterized at native resolution.
struct FDriveText : FCanvasTextItem
{
    using FCanvasTextItem::FCanvasTextItem;
    using FCanvasTextItem::GetTextSize;
};

struct FDriveCanvas
{
    AHUD& Hud;
    UCanvas& Canvas;
    float Scale;
    float W;
    float H;

    FDriveCanvas(AHUD& Owner, UCanvas& Target)
        : Hud(Owner), Canvas(Target)
    {
        Scale = FMath::Max(.1f, FMath::Min(Canvas.SizeX / 1280.f, Canvas.SizeY / 720.f));
        W = Canvas.SizeX / Scale;
        H = Canvas.SizeY / Scale;
    }

    void Box(float X, float Y, float Width, float Height, FLinearColor Tint)
    {
        Hud.DrawRect(Tint, X * Scale, Y * Scale, Width * Scale, Height * Scale);
    }

    void Line(FVector2D A, FVector2D B, float Thickness, FLinearColor Tint)
    {
        Hud.DrawLine(A.X * Scale, A.Y * Scale, B.X * Scale, B.Y * Scale, Tint, Thickness * Scale);
    }

    void Text(const FString& Label, float X, float Y, float Size, FLinearColor Tint = Snow,
        float Align = 0, bool Bold = false, float Limit = 0)
    {
        const FName Style(Bold ? TEXT("BlackItalic") : TEXT("Bold"));
        const auto Font = FCoreStyle::GetDefaultFontStyle(Style, Size * Scale * .75f);
        FDriveText Item(FVector2D::ZeroVector, FText::FromString(Label), Font, Tint);
        // UE 5.8 reads the UFont cache type even with a custom Slate face.
        Item.Font = GEngine->GetLargeFont();
        const FVector2D Extent = Item.GetTextSize(1);
        if (Limit > 0 && Extent.X > Limit * Scale)
        {
            Item.Scale.X = Limit * Scale / Extent.X;
        }
        Item.Position = FVector2D(X * Scale - Align * Extent.X * Item.Scale.X, Y * Scale - Extent.Y * .5);
        Canvas.DrawItem(Item);
    }

    void Disc(FVector2D Center, float Radius, FLinearColor Color)
    {
        const int32 Count = Radius > 30 ? 80 : 16;
        TArray<FCanvasUVTri> Fan;
        Fan.Reserve(Count);
        for (int32 I = 0; I < Count; ++I)
        {
            FCanvasUVTri& T = Fan.AddDefaulted_GetRef();
            T.V0_Pos = Center * Scale;
            T.V1_Pos = (Center + Unit(2 * PI * I / Count) * Radius) * Scale;
            T.V2_Pos = (Center + Unit(2 * PI * (I + 1) / Count) * Radius) * Scale;
            T.V0_Color = T.V1_Color = T.V2_Color = Color;
        }
        Canvas.K2_DrawTriangle(nullptr, MoveTemp(Fan));
    }

    void Stripes(float X, float Y, float Height)
    {
        for (int32 I = 0; I < 3; ++I)
        {
            const float Start = X + I * Height * .32f;
            Line({Start, Y + Height * .5}, {Start + Height * .31, Y - Height * .5},
                Height * .19f, Acid.CopyWithNewOpacity(1 - I * .28f));
        }
    }
};

void FDriveUI::SyncSettings(ASportsCar& Car, bool Save)
{
    if (Car.Testing) return;
    auto Flag = [Save](const TCHAR* Name, bool& Value)
    {
        if (Save) GConfig->SetBool(SettingsKey, Name, Value, GGameUserSettingsIni);
        else GConfig->GetBool(SettingsKey, Name, Value, GGameUserSettingsIni);
    };
    auto Slider = [Save](const TCHAR* Name, float& Value, float Maximum)
    {
        if (Save)
        {
            GConfig->SetFloat(SettingsKey, Name, Value, GGameUserSettingsIni);
        }
        else
        {
            float Loaded = 0;
            if (GConfig->GetFloat(SettingsKey, Name, Loaded, GGameUserSettingsIni) && FMath::IsFinite(Loaded))
            {
                Value = FMath::Clamp(Loaded, 0.f, Maximum);
            }
        }
    };
    Slider(TEXT("Hour"), Car.TimeOfDay, 23.99f);
    Slider(TEXT("Rain"), Car.Rain, 1);
    Slider(TEXT("TrafficDensity"), Car.TrafficDensity, 2);
    Slider(TEXT("Volume"), Car.Volume, 1);
    Flag(TEXT("DayCycle"), Car.DayCycle);
    Flag(TEXT("Police"), Car.PoliceEnabled);
    Flag(TEXT("ABS"), Car.ABS);
    Flag(TEXT("TractionControl"), Car.TractionControl);
    Flag(TEXT("Countersteer"), Car.Countersteer);
    Flag(TEXT("Effects"), Car.Effects);
    Flag(TEXT("Telemetry"), Car.ShowTelemetry);
    Flag(TEXT("Minimap"), ShowMap);
    Flag(TEXT("Muted"), Car.Muted);
    if (Save)
    {
        GConfig->SetInt(SettingsKey, TEXT("View"), Car.View, GGameUserSettingsIni);
        GConfig->Flush(false, GGameUserSettingsIni);
    }
    else
    {
        GConfig->GetInt(SettingsKey, TEXT("View"), Car.View, GGameUserSettingsIni);
        Car.View = FMath::Clamp(Car.View, 0, 3);
        Car.TrafficEnabled = Car.TrafficDensity > 0;
    }
}

void FDriveUI::Begin(ASportsCar& Car, bool Testing)
{
    SaveRecord = !Testing && !Car.Testing;
    if (SaveRecord)
    {
        GConfig->GetInt(SettingsKey, TEXT("Record"), Record, GGameUserSettingsIni);
        SyncSettings(Car, false);
    }
    Open(Car, Testing ? EPage::Driving : EPage::Welcome);
}


void FDriveUI::Open(ASportsCar& Car, EPage Next)
{
    if (Page == EPage::Welcome || Page == EPage::Pause)
    {
        Parent = Page;
    }
    else if (Page == EPage::Driving)
    {
        Parent = EPage::Driving;
    }
    Page = Next;
    Selected = 0;
    Click = false;
    Car.Paused = Next != EPage::Driving;
    if (auto* PC = Cast<APlayerController>(Car.GetController()))
    {
        PC->bShowMouseCursor = Car.Paused;
        if (Car.Paused)
        {
            FInputModeGameAndUI Mode;
            Mode.SetHideCursorDuringCapture(false);
            PC->SetInputMode(Mode);
        }
        else
        {
            PC->SetInputMode(FInputModeGameOnly());
        }
    }
}

TArray<FString> FDriveUI::Choices(const ASportsCar& Car) const
{
    switch (Page)
    {
    case EPage::Welcome:
        return {TEXT("Balade libre"), TEXT("Courses"), TEXT("Multijoueur"), TEXT("Plan du campus"), TEXT("Réglages"), TEXT("Commandes")};
    case EPage::Pause:
        return {TEXT("Reprendre"), TEXT("Courses"), TEXT("Multijoueur"), TEXT("Plan du campus"), TEXT("Réglages"), TEXT("Commandes"), TEXT("Retour au départ"), TEXT("Accueil")};
    case EPage::Races:
    {
        TArray<FString> List = Car.Navigation.RaceNames;
        if (InRace) List.Add(TEXT("Quitter la course"));
        List.Add(TEXT("Retour"));
        return List;
    }
    case EPage::Room:
        if (Car.Room.IsConnected())
        {
            return {TEXT("Rouler"), TEXT("Copier le code"), TEXT("Quitter le salon"), TEXT("Retour")};
        }
        return {TEXT("Créer un salon"), TEXT("Rejoindre"), TEXT("Coller le code"), TEXT("Retour")};
    case EPage::Setup:
        return {TEXT("Heure"), TEXT("Cycle jour / nuit"), TEXT("Pluie"), TEXT("Densité du trafic"),
            TEXT("Police et radars"), TEXT("Volume moteur"), TEXT("Conduite et affichage"), TEXT("Retour")};
    case EPage::Assists:
        return {TEXT("ABS"), TEXT("Antipatinage"), TEXT("Contre-braquage"), TEXT("Effets de vitesse"),
            TEXT("Caméra"), TEXT("Télémétrie"), TEXT("Mini-carte"), TEXT("Retour")};

    case EPage::Help:
        return {TEXT("Retour")};
    case EPage::Map:
        return {TEXT("Itinéraire"), TEXT("Se téléporter ici"), TEXT("Effacer"), TEXT("Retour")};
    default:
        return {};
    }
}

void FDriveUI::Activate(ASportsCar& Car, int32 Choice, int32 Direction)
{
    auto& Nav = Car.Navigation;
    auto Stop = [&]()
    {
        Nav.Stop();
        if (InRace) Car.TrafficEnabled = TrafficBeforeRace;
        InRace = false;
        Passes.Reset();
    };

    if (Page == EPage::Welcome || Page == EPage::Pause)
    {
        switch (Choice)
        {
        case 0: Open(Car, EPage::Driving); break;
        case 1: Open(Car, EPage::Races); break;
        case 2:
            RoomFeedback.Reset();
            Open(Car, EPage::Room);
            break;
        case 3: Open(Car, EPage::Map); break;
        case 4: Open(Car, EPage::Setup); break;
        case 5: Open(Car, EPage::Help); break;
        case 6:
        case 7:
            Stop();
            Car.ResetCar();
            Open(Car, Choice == 6 ? EPage::Driving : EPage::Welcome);
            break;
        }
    }
    else if (Page == EPage::Room)
    {
        if (Choice == 3)
        {
            Open(Car, Parent);
            return;
        }
        if (Car.Room.IsConnected())
        {
            if (Choice == 0) Open(Car, EPage::Driving);
            if (Choice == 1)
            {
                FPlatformApplicationMisc::ClipboardCopy(*Car.Room.Code);
                RoomFeedback = TEXT("Code copié");
            }
            if (Choice == 2)
            {
                Car.Room.End();
                RoomFeedback = TEXT("Salon quitté");
                Selected = 0;
            }
            return;
        }
        if (Choice == 2)
        {
            FString Pasted;
            FPlatformApplicationMisc::ClipboardPaste(Pasted);
            Invitation = Pasted.TrimStartAndEnd().ToUpper().Left(10);
            Selected = 1;
            return;
        }
        if (Choice == 1 && Invitation.Len() != 10)
        {
            RoomFeedback = TEXT("Le code doit contenir 10 caractères.");
            return;
        }
        FString Pilot;
        FParse::Value(FCommandLine::Get(), TEXT("PlayerName="), Pilot);
        Car.Room.Join(Choice == 0 ? FString(TEXT("CREATE")) : Invitation, Pilot);
        RoomFeedback.Reset();
    }
    else if (Page == EPage::Setup)
    {
        switch (Choice)
        {
        case 0:
            Car.TimeOfDay = FMath::Fmod(Car.TimeOfDay + Direction + 24.f, 24.f);
            break;
        case 1:
            Car.DayCycle = !Car.DayCycle;
            break;
        case 2:
            Car.Rain = FMath::Clamp(Car.Rain + Direction * .1f, 0.f, 1.f);
            break;
        case 3:
            if (InRace || Car.Room.IsConnected()) return;
            Car.TrafficDensity = FMath::Clamp(Car.TrafficDensity + Direction * .25f, 0.f, 2.f);
            Car.TrafficEnabled = Car.TrafficDensity > 0;
            break;
        case 4:
            if (InRace || Car.Room.IsConnected()) return;
            Car.PoliceEnabled = !Car.PoliceEnabled;
            break;
        case 5:
            Car.Muted = false;
            Car.Volume = FMath::Clamp(Car.Volume + Direction * .1f, 0.f, 1.f);
            break;
        case 6:
            Open(Car, EPage::Assists);
            return;
        default:
            Open(Car, Parent);
            return;
        }
        SyncSettings(Car, true);
    }
    else if (Page == EPage::Assists)
    {
        switch (Choice)
        {
        case 0:
            Car.ABS = !Car.ABS;
            break;
        case 1:
            Car.TractionControl = !Car.TractionControl;
            break;
        case 2:
            Car.Countersteer = !Car.Countersteer;
            break;
        case 3:
            Car.Effects = !Car.Effects;
            break;
        case 4:
            Car.View = (Car.View + Direction + 4) % 4;
            break;
        case 5:
            Car.ShowTelemetry = !Car.ShowTelemetry;
            break;
        case 6:
            ShowMap = !ShowMap;
            break;
        default:
            Open(Car, EPage::Setup);
            Selected = 6;
            return;
        }
        SyncSettings(Car, true);
    }

    else if (Page == EPage::Races)
    {
        if (Nav.RaceNames.IsValidIndex(Choice))
        {
            Stop();
            TrafficBeforeRace = Car.TrafficEnabled;
            InRace = true;
            Car.TrafficEnabled = false;
            Car.StartRace(Choice);
            Open(Car, EPage::Driving);
        }
        else if (InRace && Choice == Nav.RaceNames.Num())
        {
            Stop();
            Open(Car, EPage::Driving);
        }
        else Open(Car, Parent);
    }
    else if (Page == EPage::Map)
    {
        if (Choice == 3)
        {
            Open(Car, Parent);
            return;
        }
        if (Choice == 2)
        {
            Stop();
            HasPin = false;
            return;
        }
        if (!HasPin) return;
        Stop();
        const FTransform Destination = Nav.NearestRoad(Pin);
        if (Choice == 0) Nav.RouteTo(Car.GetActorLocation(), Destination.GetLocation());
        else Car.Relocate(Destination);
        Open(Car, EPage::Driving);
    }
    else Open(Car, Parent);
}

void FDriveUI::Tick(ASportsCar& Car)
{
    auto* PC = Cast<APlayerController>(Car.GetController());
    if (!PC) return;
    // A GameMode pawn can receive its controller after BeginPlay.
    if (Car.Paused && !PC->bShowMouseCursor) Open(Car, Page);
    auto Press = [&](FKey Key) { return PC->WasInputKeyJustPressed(Key); };
    const float Dt = Car.GetWorld()->GetDeltaSeconds();
    Click = Press(EKeys::LeftMouseButton);
    if (Page == EPage::Room)
    {
        if (Press(EKeys::Escape) || Press(EKeys::Gamepad_FaceButton_Right))
        {
            Open(Car, Parent);
            return;
        }
        if (Car.Room.Code.IsEmpty())
        {
            if (Press(EKeys::BackSpace) && !Invitation.IsEmpty()) Invitation.LeftChopInline(1);
            if (Press(EKeys::V) && (PC->IsInputKeyDown(EKeys::LeftControl) || PC->IsInputKeyDown(EKeys::RightControl)))
            {
                Activate(Car, 2);
                return;
            }
            const FString Letters = TEXT("ABCDEFGHJKLMNPQRSTUVWXYZ");
            for (const TCHAR Letter : Letters)
            {
                if (Invitation.Len() < 10 && Press(FKey(FName(*FString::Chr(Letter)))))
                {
                    Invitation.AppendChar(Letter);
                    RoomFeedback.Reset();
                    Selected = 1;
                }
            }
            const FKey Numbers[] = { EKeys::Two, EKeys::Three, EKeys::Four, EKeys::Five,
                EKeys::Six, EKeys::Seven, EKeys::Eight, EKeys::Nine };
            for (int32 I = 0; I < 8; ++I)
            {
                if (Invitation.Len() < 10 && Press(Numbers[I]))
                {
                    Invitation.AppendChar(TCHAR('2' + I));
                    RoomFeedback.Reset();
                    Selected = 1;
                }
            }
        }
    }
    else
    {
        if (Page == EPage::Driving && Press(EKeys::B))
        {
            Car.Aerial = !Car.Aerial;
            Car.FreeCamera = false;
        }
        if (Press(EKeys::M)) Car.Muted = !Car.Muted;
        if (Press(EKeys::C) || Press(EKeys::Gamepad_FaceButton_Top)) Car.View = (Car.View + 1) % 4;
        if (Press(EKeys::T) || Press(EKeys::Gamepad_Special_Left))
        {
            Open(Car, Page == EPage::Map ? Parent : EPage::Map);
            return;
        }
        if (Press(EKeys::P) || Press(EKeys::Escape) || Press(EKeys::Gamepad_Special_Right) || (Page != EPage::Driving && Press(EKeys::Gamepad_FaceButton_Right)))
        {
            if (Page == EPage::Welcome) Open(Car, EPage::Setup);
            else if (Page == EPage::Driving) Open(Car, EPage::Pause);
            else if (Page == EPage::Pause) Open(Car, EPage::Driving);
            else if (Page == EPage::Assists) Open(Car, EPage::Setup);
            else Open(Car, Parent);
            return;
        }
    }
    if (Page == EPage::Driving)
    {
        if (Press(EKeys::J)) Open(Car, EPage::Races);
        Hints -= Dt;
        UpdateScore(Car, Dt);
        return;
    }
    const int32 Count = Choices(Car).Num();
    if (Page == EPage::Map)
    {
        FVector Axis(PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftX),
            -PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftY), 0);
        Axis.X += int32(PC->IsInputKeyDown(EKeys::D)) - int32(PC->IsInputKeyDown(EKeys::Q));
        Axis.Y += int32(PC->IsInputKeyDown(EKeys::S)) - int32(PC->IsInputKeyDown(EKeys::Z));
        if (Axis.SizeSquared() > .1)
        {
            if (!HasPin) Pin = Car.GetActorLocation();
            HasPin = true;
            Pin += Axis * Dt * 48000;
            Pin.X = FMath::Clamp(Pin.X, -94000., 94000.);
            Pin.Y = FMath::Clamp(Pin.Y, -49000., 49000.);
        }
    }
    const bool Next = Press(EKeys::Down) || Press(EKeys::Gamepad_DPad_Down);
    const bool Previous = Press(EKeys::Up) || Press(EKeys::Gamepad_DPad_Up);
    const bool Right = Press(EKeys::Right) || Press(EKeys::Gamepad_DPad_Right);
    const bool Left = Press(EKeys::Left) || Press(EKeys::Gamepad_DPad_Left);
    if (Next || (Page == EPage::Map && Right)) Selected = (Selected + 1) % Count;
    if (Previous || (Page == EPage::Map && Left)) Selected = (Selected + Count - 1) % Count;
    if ((Page == EPage::Setup || Page == EPage::Assists) && (Left || Right)) Activate(Car, Selected, Right ? 1 : -1);
    else if (Press(EKeys::Enter) || Press(EKeys::Gamepad_FaceButton_Bottom)) Activate(Car, Selected);
}

void FDriveUI::AdjustScore(int32 Delta)
{
    Score = FMath::Max(0, Score + Delta);
    if (Delta < 0)
    {
        Pending = 0;
        ComboTime = 0;
        Multiplier = 1;
    }
    if (Score <= Record) return;
    Record = Score;
    if (SaveRecord)
    {
        GConfig->SetInt(SettingsKey, TEXT("Record"), Record, GGameUserSettingsIni);
        GConfig->Flush(false, GGameUserSettingsIni);
    }
}


void FDriveUI::UpdateScore(ASportsCar& Car, float Dt)
{
    const bool Interrupted = Car.IsRewinding() || Car.Damage > LastDamage + .001f || InRace;
    LastDamage = Car.Damage;
    ComboTime -= Dt;
    if (Interrupted || ComboTime <= 0)
    {
        if (!Interrupted && Pending)
        {
            AdjustScore(Pending);
        }
        Pending = 0;
        Multiplier = 1;
    }

    if (Interrupted || !Car.TrafficEnabled || Car.Room.IsConnected())
    {
        Passes.Reset();
        return;
    }
    const auto& Vehicles = Car.Traffic.Cars;
    Passes.SetNum(Vehicles.Num());
    for (int32 I = 0; I < Vehicles.Num(); ++I)
    {
        const auto& Other = Vehicles[I];
        if (!Other.Actor.IsValid() || Other.Actor->IsHidden()) continue;
        FPass& Pass = Passes[I];
        const FVector Delta = Other.Actor->GetActorLocation() - Car.GetActorLocation();
        const FVector Forward = Car.GetActorForwardVector();
        const float Gap = FVector::DotProduct(Delta, Forward);
        const float Side = FVector::DotProduct(Delta, Car.GetActorRightVector());
        if (FMath::Abs(Gap) > 1200 || FMath::Abs(Side) > 650 ||
            FVector::DotProduct(Other.Actor->GetActorForwardVector(), Forward) < .75)
        {
            Pass = {};
            continue;
        }
        if (Pass.Gap > 0 && Gap <= 0 && Car.Speed * 100 > Other.Speed + 100)
        {
            Pass.Side = Side;
        }
        Pass.Gap = Gap;
        if (Gap >= -450 || Pass.Side == 0) continue;
        const bool Between = ComboTime > 3.45f && LastSide * Pass.Side < 0;
        const bool Close = FMath::Abs(Pass.Side) < 285;
        const int32 Points = Between ? 500 : Close ? 250 : 100;
        Message = Between ? TEXT("ENTRE DEUX") : Close ? TEXT("AU RAS") : TEXT("DÉPASSEMENT");
        Pending += Points * Multiplier;
        ComboTime = 4;
        Multiplier = FMath::Min(Multiplier + 1, 10);
        LastSide = Pass.Side;
        Pass.Side = 0;
    }
}


void FDriveUI::DrawMap(ASportsCar& Car, FDriveCanvas& S, bool Full)
{
    const auto& Nav = Car.Navigation;
    const FVector2D Center = Full ? FVector2D(S.W / 2, S.H / 2 - 20) : FVector2D(132, S.H - 152);
    const FVector2D Origin = Full ? FVector2D::ZeroVector : FVector2D(Car.GetActorLocation());
    const float Zoom = Full ? .0051f : .0041f;
    const double Angle = Full ? 0. : -FMath::DegreesToRadians(Car.GetActorRotation().Yaw + 90.);
    const FVector2D East = Unit(Angle) * Zoom;
    const FVector2D South(-East.Y, East.X);
    const float Radius = 98;
    auto Project = [&](const FVector& Point)
    {
        return Center + East * (Point.X - Origin.X) + South * (Point.Y - Origin.Y);
    };
    if (Full)
    {
        S.Box(0, 0, S.W, S.H, Panel);
        S.Text(TEXT("PLAN DE LA DOUA"), Center.X - 485, Center.Y - 294, 34, Snow, 0, true);
        S.Text(TEXT("VILLEURBANNE     /     69"), Center.X + 485, Center.Y - 294, 14, Acid, 1);
        S.Box(Center.X - 485, Center.Y - 255, 970, 510, Ink);
        for (int32 I = -9; I <= 9; I++)
        {
            S.Box(Center.X + I * 51, Center.Y - 255, 1, 510, Snow.CopyWithNewOpacity(.045f));
        }
        for (int32 I = -5; I <= 5; I++)
        {
            S.Box(Center.X - 485, Center.Y + I * 51, 970, 1, Snow.CopyWithNewOpacity(.045f));
        }
        if (Click && FMath::Abs(Pointer.X - Center.X) <= 485 && FMath::Abs(Pointer.Y - Center.Y) <= 255)
        {
            HasPin = true;
            const FVector2D Target = (Pointer - Center) / Zoom;
            Pin = FVector(Target.X, Target.Y, 0);
            Click = false;
        }
    }
    else
    {
        S.Disc(Center, Radius + 3, MutedInk.CopyWithNewOpacity(.66f));
        S.Disc(Center, Radius, Panel);
    }
    auto Segment = [&](FVector2D A, FVector2D B, float Width, FLinearColor Color)
    {
        if (!Full)
        {
            const FVector2D Axis = B - A;
            const FVector2D Delta = Center - A;
            const double Length = Axis.Size();
            if (Length < .01) return;
            const FVector2D Direction = Axis / Length;
            const double Along = FVector2D::DotProduct(Delta, Direction);
            const double Side = FVector2D::CrossProduct(Delta, Direction);
            if (FMath::Abs(Side) >= Radius) return;
            const double Range = FMath::Sqrt(Radius * Radius - Side * Side);
            const double Start = FMath::Max(0., Along - Range);
            const double End = FMath::Min(Length, Along + Range);
            if (End <= Start) return;
            B = A + Direction * End;
            A += Direction * Start;
        }
        S.Line(A, B, Width, Color);
    };

    for (int32 I = 1; I < Nav.Roads.Num(); I += 2)
    {
        Segment(Project(Nav.Roads[I - 1]), Project(Nav.Roads[I]), Full ? 3.7f : 3.1f, FLinearColor(FColor(90, 110, 142)));
    }
    for (int32 I = 1; I < Nav.Route.Num(); I++)
    {
        Segment(Project(Nav.Route[I - 1]), Project(Nav.Route[I]), 5, Acid);
    }
    if (Car.TrafficEnabled && !Car.Room.IsConnected() && Nav.RaceIndex == INDEX_NONE)
    {
        for (const auto& Other : Car.Traffic.Cars)
        {
            if (!Other.Actor.IsValid() || Other.Actor->IsHidden()) continue;
            const FVector2D Pos = Project(Other.Actor->GetActorLocation());
            if (Full || (Pos - Center).Size() < Radius)
            {
                S.Box(Pos.X - 1.5f, Pos.Y - 1.5f, 3, 3, Snow);
            }
        }
    }
    if (Full)
    {
        // Survey anchors are metres in the web game's local coordinate system.
        auto Landmark = [&](double X, double Z, const TCHAR* Name)
        {
            const FVector2D Pos = Project(FVector((X - 3000) * 100, (Z + 2700) * 100, 0));
            S.Disc(Pos, 4, Acid);
            S.Text(Name, Pos.X, Pos.Y - 14, 14, Snow, .5);
        };
        Landmark(2257, -2503, TEXT("ENSSIB"));
        Landmark(2689, -2916, TEXT("CPE Lyon"));
        Landmark(2687, -2395, TEXT("Polytech"));
        Landmark(2843, -2708, TEXT("BU Sciences"));
        Landmark(3145, -2894, TEXT("Rotonde"));
        Landmark(3315, -2768, TEXT("INSA"));
        Landmark(3643, -3179, TEXT("CEI"));
    }
    if (Car.PoliceEnabled && Nav.RaceIndex == INDEX_NONE && !Car.Room.IsConnected())
    {
        for (const FVector& Camera : Car.Patrol.Cameras)
        {
            const FVector2D Pos = Project(Camera);
            if (!Full && (Pos - Center).Size() > Radius - 7) continue;
            S.Disc(Pos, 6, Snow);
            S.Disc(Pos, 5, Scarlet);
            S.Disc(Pos, 3, Snow);
        }
        if (Full)
        {
            S.Disc(Center + FVector2D(358, 235), 6, Scarlet);
            S.Disc(Center + FVector2D(358, 235), 3, Snow);
            S.Text(TEXT("Radar"), Center.X + 372, Center.Y + 235, 13);
        }
    }

    const auto Player = Project(Car.GetActorLocation());
    const auto Facing = Unit(Angle + FMath::DegreesToRadians(Car.GetActorRotation().Yaw));
    const FVector2D Right(-Facing.Y, Facing.X);
    S.Disc(Player, 12, Ink);
    for (int32 Side : {-1, 1})
    {
        S.Line(Player + Facing * 10, Player - Facing * 6 + Right * Side * 6, 4, Acid);
    }
    S.Line(Player + Facing * 8, Player - Facing * 4, 5, Acid);
    if (!Full)
    {
        const auto North = Center - South * (83 / Zoom);
        S.Disc(North, 10, Ink);
        S.Text(TEXT("N"), North.X, North.Y, 12, Snow, .5);
        S.Box(Center.X - 92, Center.Y + 108, 184, 28, Panel);
        S.Text(TEXT("LA DOUA    /    T"), Center.X, Center.Y + 122, 13, Snow, .5);
        return;
    }
    S.Text(TEXT("N"), Center.X + 460, Center.Y - 232, 15, Snow, .5);
    S.Box(Center.X - 465, Center.Y + 235, 51, 3, Snow);
    S.Text(TEXT("100 m"), Center.X - 403, Center.Y + 236, 12);
    if (HasPin)
    {
        const auto Point = Project(Pin);
        S.Disc(Point, 10, Snow);
        S.Disc(Point, 7, Scarlet);
    }
    const auto Labels = Choices(Car);
    for (int32 I = 0; I < Labels.Num(); I++)
    {
        const float X = Center.X - 485 + I * 245;
        const float Y = Center.Y + 270;
        const bool Hover = Pointer.X > X && Pointer.X < X + 235 && Pointer.Y > Y && Pointer.Y < Y + 45;
        if (Hover && (Click || Pointer != PreviousPointer)) Selected = I;
        const bool Enabled = HasPin || I >= 2;
        S.Box(X, Y, 235, 45, I == Selected ? Acid : Ink);
        S.Text(Labels[I], X + 117, Y + 22, 17, I == Selected ? Ink : Enabled ? Snow : MutedInk, .5, true);
        if (Hover && Click)
        {
            Activate(Car, I);
            return;
        }
    }
    S.Text(HasPin ? TEXT("Le point d'arrivée sera placé sur la route la plus proche.") :
        TEXT("Cliquez sur le plan ou utilisez ZQSD / stick gauche pour placer un repère."),
        Center.X, Center.Y + 342, 15, MutedInk, .5);
}

void FDriveUI::DrawMenu(ASportsCar& Car, FDriveCanvas& S)
{
    const bool Home = Page == EPage::Welcome;
    const bool Setup = Page == EPage::Setup || Page == EPage::Assists;
    const bool Help = Page == EPage::Help;
    const float X = S.W * .054f;
    const float Width = Home ? 334 : 438;
    const float Middle = S.H * .5f;
    for (int32 I = 0; I < 128; ++I)
    {
        const float Fraction = float(I) / 128;
        const float Span = FMath::Max(S.W * .65f, X + Width + 245);
        const float Alpha = 1.f - FMath::SmoothStep(.18f, .98f, Fraction);
        S.Box(I * Span / 128, 0, Span / 128, S.H, Ink.CopyWithNewOpacity(.94f * Alpha));
        const float Shade = .57f * FMath::Square(1.f - Fraction);
        S.Box(0, I * S.H / 512, S.W, S.H / 512, Ink.CopyWithNewOpacity(Shade));
        S.Box(0, S.H - (I + 1) * S.H / 512, S.W, S.H / 512, Ink.CopyWithNewOpacity(Shade));
    }
    const FLinearColor Flag[] = { FLinearColor(FColor(70, 127, 255)), Snow, Scarlet };
    for (int32 I = 0; I < 3; ++I)
    {
        S.Line({X + I * 12, 49}, {X + 5 + I * 12, 34}, 10, Flag[I]);
    }
    S.Text(TEXT("LYON      /      VILLEURBANNE     •     LA DOUA"), X + 49, 42, 14);
    S.Text(TEXT("PORSCHE   911 GT3 RS"), S.W - X, S.H - 43, 22, Snow, 1, true);
    S.Text(TEXT("HAUT / BAS    Choisir       ENTRÉE    Valider       ÉCHAP    Retour"), X, S.H - 43, 14, MutedInk);

    const auto Labels = Choices(Car);
    const float Row = Setup ? 48.f : Home ? 51.f : 54.f;
    float Top = Middle - Labels.Num() * Row / 2 + 28;
    if (Home)
    {
        S.Text(TEXT("RHÔNE"), X, Middle - 209, 113, Snow, 0, true, 352);
        S.Text(TEXT("RUSH"), X, Middle - 123, 113, Acid, 0, true, 267);
        S.Stripes(X + 273, Middle - 124, 72);
        Top = Middle - 47;
    }
    else if (Page == EPage::Room)
    {
        Top = Middle - 46;
        S.Text(TEXT("MULTIJOUEUR"), X, Middle - 222, 46, Snow, 0, true);
        const bool Joined = Car.Room.IsConnected();
        S.Text(Joined ? TEXT("CODE DU SALON") : TEXT("SAISISSEZ VOTRE CODE D’INVITATION"), X, Middle - 170, 15, MutedInk);
        S.Box(X, Middle - 148, Width, 65, Panel);
        const FString Field = Joined ? Car.Room.Code : Invitation + FString::ChrN(10 - Invitation.Len(), '_');
        S.Text(Field, X + 20, Middle - 115, 32, Acid, 0, true);
        S.Text(RoomFeedback, X, Middle + 204, 17, MutedInk);
    }
    else if (Help)
    {
        S.Text(TEXT("COMMANDES"), X, Middle - 249, 47, Snow, 0, true);
        const FString Actions[] = {TEXT("Accélérer / freiner"), TEXT("Tourner"), TEXT("Frein à main"), TEXT("Caméra / cockpit"),
            TEXT("Regarder derrière"), TEXT("Rembobiner"), TEXT("Repartir"), TEXT("Plan / courses"), TEXT("Son moteur"),
            TEXT("Caméra libre / survol"), TEXT("Pause")};
        const FString Keys[] = {TEXT("Z / S     RT / LT"), TEXT("Q / D     Stick G"), TEXT("Espace"), TEXT("C / V     Y / triangle"),
            TEXT("X"), TEXT("F"), TEXT("R     X / carré"), TEXT("T / J"), TEXT("M"), TEXT("L / B"), TEXT("P     Start")};
        for (int32 I = 0; I < int32(UE_ARRAY_COUNT(Actions)); I++)
        {
            const float Y = Middle - 188 + I * 35;
            S.Text(Actions[I], X, Y, 17);
            S.Text(Keys[I], X + Width, Y, 17, Acid, 1);
            S.Box(X, Y + 17, Width, 1, Snow.CopyWithNewOpacity(.18f));
        }
        Top = Middle + 204;
    }
    else
    {
        const FString Title = Page == EPage::Assists ? TEXT("CONDUITE") : Setup ? TEXT("RÉGLAGES") : Page == EPage::Races ? TEXT("COURSES") : TEXT("PAUSE");
        S.Text(Title, X, Top - 58, 52, Snow, 0, true);
    }

    const TCHAR* Views[] = {TEXT("Proche"), TEXT("Éloignée"), TEXT("Capot"), TEXT("Cockpit")};
    const bool Locked = InRace || Car.Room.IsConnected();
    const FString Reason = InRace ? TEXT("Course") : TEXT("Salon");
    TArray<FString> Values;
    if (Page == EPage::Setup)
    {
        Values = {
            FString::Printf(TEXT("%02d h"), FMath::FloorToInt(Car.TimeOfDay)),
            Toggle(Car.DayCycle),
            FString::Printf(TEXT("%d %%"), FMath::RoundToInt(Car.Rain * 100)),
            Locked ? Reason : FString::Printf(TEXT("%d %%"), FMath::RoundToInt(Car.TrafficDensity * 100)),
            Locked ? Reason : Toggle(Car.PoliceEnabled),
            FString::Printf(TEXT("%d %%"), Car.Muted ? 0 : FMath::RoundToInt(Car.Volume * 100))
        };
    }
    else if (Page == EPage::Assists)
    {
        Values = {Toggle(Car.ABS), Toggle(Car.TractionControl), Toggle(Car.Countersteer),
            Toggle(Car.Effects), FString(Views[Car.View]), Toggle(Car.ShowTelemetry), Toggle(ShowMap)};
    }

    for (int32 I = 0; I < Labels.Num(); I++)
    {
        const float Y = Top + Row * I;
        const bool Hovered = Pointer.X >= X && Pointer.X < X + Width && Pointer.Y > Y && Pointer.Y < Y + Row;
        if (Hovered && (Click || Pointer != PreviousPointer)) Selected = I;
        const bool Active = Selected == I;
        const auto Color = Active ? Ink : Snow;
        const float Offset = Active ? 8.f : 0.f;
        S.Box(X + Offset, Y, Width, Row - 6, Active ? Acid : Panel);
        S.Text(Labels[I], X + Offset + 20, Y + Row * .5f - 3, Setup ? 19 : 23, Color, 0, true, Width - 75);
        if (Setup && Values.IsValidIndex(I))
        {
            const bool Adjustable = !(Page == EPage::Setup && Locked && (I == 3 || I == 4));
            if (Adjustable) S.Text(TEXT("<"), X + Width - 138, Y + 20, 20, Color, .5);
            S.Text(Values[I], X + Width - 80, Y + 20, 16, Color, .5);
            if (Adjustable) S.Text(TEXT(">"), X + Width - 22, Y + 20, 20, Color, .5);
        }
        else
        {
            const float Center = Y + Row * .5f - 3;
            const float End = X + Offset + Width - 22;
            S.Line({End - 19, Center}, {End, Center}, 2, Color);
            S.Line({End - 7, Center - 7}, {End, Center}, 2, Color);
            S.Line({End - 7, Center + 7}, {End, Center}, 2, Color);
        }
        if (Hovered && Click)
        {
            Activate(Car, I, Pointer.X < X + Width - 80 ? -1 : 1);
            return;
        }
    }
}

void FDriveUI::DrawInstruments(ASportsCar& Car, FDriveCanvas& S)
{
    const auto& Nav = Car.Navigation;
    const float Middle = S.W * .5f;
    const FVector2D Dial(S.W - 143, S.H - 146);
    S.Disc(Dial, 113, MutedInk.CopyWithNewOpacity(.58f));
    S.Disc(Dial, 111, Panel);
    const auto Gauge = [](float Level) { return Unit((.78 + Level * .16) * PI); };
    const float Level = FMath::Min(9.f, Car.EngineSpeed() / 1000.f);
    for (int32 I = 0; I <= 45; I++)
    {
        const float Value = I * .2f;
        const FVector2D Axis = Gauge(Value);
        const FLinearColor Color = I >= 40 ? Scarlet : Snow;
        const bool Major = I % 5 == 0;
        S.Line(Dial + Axis * 94, Dial + Axis * (Major ? 85 : 90), Major ? 2 : 1, Color);
        if (Major)
        {
            const FVector2D Pos = Dial + Axis * 75;
            S.Text(FString::FromInt(I / 5), Pos.X, Pos.Y, 12, Color, .5);
        }
        if (I == 45) continue;
        const auto Fill = I >= 40 ? Scarlet : Value < Level ? Acid : FLinearColor(FColor(73, 88, 110));
        S.Line(Dial + Axis * 101, Dial + Gauge(Value + .16f) * 101, 7, Fill);
    }
    const FVector2D Needle = Gauge(Level);
    S.Line(Dial + Needle * 92, Dial + Needle * 109, 3, Snow);
    const FString Gear = Car.CurrentGear() < 0 ? TEXT("R") : FString::FromInt(Car.CurrentGear());
    S.Text(Gear, Dial.X, Dial.Y - 35, 29, Acid, .5, true);
    S.Text(FString::FromInt(FMath::RoundToInt(Car.SpeedKmh())), Dial.X, Dial.Y + 9, 60, Snow, .5, true, 116);
    S.Text(TEXT("KM/H"), Dial.X, Dial.Y + 48, 13, MutedInk, .5);
    const float Damage = FMath::Clamp(Car.Damage, 0.f, 1.f);
    if (Damage > .01f)
    {
        S.Text(FString::Printf(TEXT("DÉGÂTS   %d %%"), FMath::RoundToInt(Damage * 100)), Dial.X, Dial.Y + 73, 13, Scarlet, .5);
    }

    for (int32 I = 0; I < 52; I++)
    {
        S.Box(0, I * 2, S.W, 2, Ink.CopyWithNewOpacity(.55f * (1 - I / 52.f)));
    }
    S.Stripes(34, 41, 22);
    S.Text(TEXT("RHÔNE"), 62, 40, 30, Snow, 0, true, 105);
    S.Text(TEXT("RUSH"), 167, 40, 30, Acid, 0, true, 88);
    S.Box(S.W - 333, 21, 301, 39, Panel);
    S.Box(S.W - 333, 21, 96, 39, Acid);
    S.Text(TEXT("J   Courses"), S.W - 285, 41, 14, Ink, .5);
    S.Text(TEXT("T   Plan      C   Vue      P   Pause"), S.W - 134, 41, 13, Snow, .5);
    S.Box(Middle - 146, 18, 292, 60, Panel);
    S.Box(Middle, 28, 1, 40, Snow.CopyWithNewOpacity(.22f));
    if (Nav.RaceIndex != INDEX_NONE)
    {
        S.Text(TEXT("CHRONO"), Middle - 73, 33, 12, Acid, .5);
        S.Text(Chrono(Nav.Elapsed), Middle - 73, 55, 23, Snow, .5, true);
        S.Text(TEXT("PORTES"), Middle + 73, 33, 12, Acid, .5);
        const FString Gates = FString::Printf(TEXT("%d / %d"), Nav.Checkpoint, Nav.Checkpoints.Num());
        S.Text(Gates, Middle + 73, 55, 23, Snow, .5, true);
        if (Nav.Countdown > 0)
        {
            S.Text(FString::FromInt(FMath::CeilToInt(Nav.Countdown)), Middle, 180, 90, Acid, .5, true);
        }
        if (Nav.bFinished)
        {
            S.Box(Middle - 250, 122, 500, 140, Panel);
            S.Text(Nav.bNewRecord ? TEXT("NOUVEAU RECORD") : TEXT("ARRIVÉE"), Middle, 154, 34, Acid, .5, true);
            S.Text(TEXT("Meilleur temps    ") + Chrono(Nav.BestTime), Middle, 198, 22, Snow, .5);
            S.Text(TEXT("J    Courses et retour en balade libre"), Middle, 237, 15, MutedInk, .5);
        }
    }
    else
    {
        S.Text(TEXT("SCORE"), Middle - 73, 33, 12, Acid, .5);
        S.Text(FString::FromInt(Score), Middle - 73, 55, 23, Snow, .5, true);
        S.Text(TEXT("RECORD"), Middle + 73, 33, 12, Acid, .5);
        S.Text(FString::FromInt(Record), Middle + 73, 55, 23, Snow, .5, true);
        if (Pending > 0)
        {
            S.Box(Middle - 118, 93, 236, 76, Panel);
            S.Text(Message, Middle, 113, 17, Snow, .5, true);
            S.Text(FString::Printf(TEXT("+ %d    x%d"), Pending, Multiplier), Middle, 143, 28, Acid, .5, true);
            S.Box(Middle - 118, 166, ComboTime * 59, 3, Acid);
        }
    }

    if (!Nav.Instruction.IsEmpty() && !Nav.bFinished)
    {
        S.Box(30, S.H - 323, 302, 58, Panel);
        S.Text(Nav.Instruction, 44, S.H - 304, 18, Snow, 0, true, 275);
        S.Text(FString::Printf(TEXT("%d m"), FMath::RoundToInt(Nav.DistanceMeters)), 44, S.H - 281, 15, Acid);
    }
    if (Car.IsRewinding())
    {
        S.Box(Middle - 150, S.H - 98, 300, 67, Panel);
        S.Text(TEXT("<<   FLASHBACK"), Middle, S.H - 75, 24, Acid, .5, true);
        S.Text(TEXT("RELÂCHER POUR REPRENDRE"), Middle, S.H - 48, 13, Snow, .5);
    }
    else if (Car.ShowTelemetry)
    {
        S.Box(Middle - 228, S.H - 76, 456, 43, Panel);
        const FString Forces = FString::Printf(TEXT("%d tr/min     Long.  %+.2f g     Lat.  %+.2f g"),
            FMath::RoundToInt(Car.EngineSpeed()), Car.Acceleration / 9.81f, Car.YawRate * Car.Speed / 9.81f);
        S.Text(Forces, Middle, S.H - 54, 17, Snow, .5);
    }
    else if (Hints > 0)
    {
        S.Box(Middle - 189, S.H - 69, 378, 39, Panel);
        S.Text(TEXT("Z   Accélérer       Q / D   Tourner       S   Freiner"), Middle, S.H - 50, 15, Snow, .5);
    }
}

// Screen-space streaks use a stable seed, so the drop paths are continuous
// and independent of the frame rate. Keep motion cues away from the car.
static void DrawAtmosphere(FDriveCanvas& S, float Elapsed, float Rain, float Kmh, bool Effects)
{
    const float Rush = Effects ? FMath::SmoothStep(85.f, 245.f, Kmh) : 0.f;
    if (Rain < .001f && Rush < .001f) return;
    FRandomStream Random(1069);
    auto Streak = [&](FVector2D Position, float Length, float Width, float Angle, float Opacity)
    {
        const FLinearColor Color(.82f, .9f, 1.f, Opacity);
        S.Canvas.K2_DrawTexture(nullptr, Position * S.Scale, FVector2D(Length, Width) * S.Scale,
            FVector2D::ZeroVector, FVector2D::UnitVector, Color, BLEND_Translucent, Angle, FVector2D::ZeroVector);
    };

    const float Pace = FMath::Clamp(Kmh / 220.f, 0.f, 1.f);
    const int32 Count = FMath::RoundToInt(125 * Rain);
    for (int32 I = 0; I < Count; ++I)
    {
        const float Depth = Random.FRandRange(.45f, 1.f);
        const float Phase = FMath::Frac(Random.FRand() + Elapsed * Depth * (1.7f + Pace));
        const float Y = Phase * (S.H + 45) - 42;
        const float Offset = Random.FRandRange(-.65f, .65f);
        const float Slope = -.16f + Offset * Pace * 1.15f;
        const float X = S.W * (.5f + Offset) + Slope * (Y - S.H * .45f);
        const float Angle = FMath::RadiansToDegrees(FMath::Atan2(1.f, Slope));
        Streak({X, Y}, Depth * (17 + Pace * 23), 1.1f, Angle, .21f * Depth * Rain);
    }

    if (Rush <= 0) return;
    for (int32 I = 0; I < 26; ++I)
    {
        const float Phase = FMath::Frac(Random.FRand() + Elapsed * Random.FRandRange(1.7f, 3.2f));
        const float Side = I % 2 == 0 ? 1.f : -1.f;
        const float Offset = Random.FRandRange(-.45f, .45f);
        const FVector2D Delta(Side * S.W * .5f, Offset * S.H);
        const FVector2D Point = FVector2D(S.W * .5, S.H * .45) + Delta * (.65f + .4f * Phase);
        const float Angle = FMath::RadiansToDegrees(FMath::Atan2(Delta.Y, Delta.X));
        Streak(Point, 40 + 75 * Rush, 1.4f, Angle, .095f * Rush * FMath::Sin(PI * Phase));
    }
}

void FDriveUI::Draw(ASportsCar& Car, AHUD& Hud, UCanvas& Canvas)
{
    FDriveCanvas S(Hud, Canvas);
    if (Page == EPage::Driving)
    {
        DrawAtmosphere(S, Car.GetWorld()->GetTimeSeconds(), Car.Rain, Car.SpeedKmh(), Car.Effects);
        Car.Room.DrawLabels(&Hud);
        Car.Navigation.DrawGuidance(&Hud);
        if (Car.FreeCamera || Car.Aerial)
        {
            S.Box(S.W / 2 - 160, S.H - 68, 320, 38, Panel);
            S.Text(Car.FreeCamera ? TEXT("L   Revenir à la voiture") : TEXT("B   Quitter le survol"),
                S.W / 2, S.H - 49, 17, Snow, .5);
        }
        else
        {
            if (ShowMap) DrawMap(Car, S, false);
            if (Car.View == 3) Car.Mirror.Draw(&Hud);
            DrawInstruments(Car, S);
            if (Car.PoliceEnabled && !Car.Room.IsConnected() && Car.Navigation.RaceIndex == INDEX_NONE)
            {
                Car.Patrol.Draw(&Hud);
            }
        }
    }
    else
    {
        PreviousPointer = Pointer;
        float MouseX = -1;
        float MouseY = -1;
        auto* PC = Cast<APlayerController>(Car.GetController());
        if (PC && PC->GetMousePosition(MouseX, MouseY))
        {
            Pointer = FVector2D(MouseX, MouseY) / S.Scale;
        }
        if (Page == EPage::Map) DrawMap(Car, S, true);
        else DrawMenu(Car, S);
    }
    if (!Car.Room.Status.IsEmpty() && Page != EPage::Map)
    {
        S.Box(S.W - 395, 77, 363, 42, Panel);
        S.Text(Car.Room.Status, S.W - 48, 98, 16, Acid, 1, false, 332);
    }
    Click = false;
}

void ADriveHUD::DrawHUD()
{
    Super::DrawHUD();
    auto* Driver = Cast<ASportsCar>(GetOwningPawn());
    if (Driver && Canvas)
    {
        Driver->UI.Draw(*Driver, *this, *Canvas);
    }
}
