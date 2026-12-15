#include "DriveRoom.h"
#include "Drive.h"
#include "Components/SceneComponent.h"
#include "Engine/World.h"
#include "GameFramework/HUD.h"
#include "HttpModule.h"
#include "Interfaces/IHttpRequest.h"
#include "Interfaces/IHttpResponse.h"
#include "Serialization/JsonSerializer.h"

namespace
{
bool ValidInvitation(const FString& Value)
{
    if (Value.Len() != 10) return false;
    const FString Alphabet = TEXT("23456789ABCDEFGHJKLMNPQRSTUVWXYZ");
    for (TCHAR Letter : Value)
    {
        int32 Index;
        if (!Alphabet.FindChar(Letter, Index)) return false;
    }
    return true;
}

bool ValidOrigin(const FString& Origin)
{
    const bool Secure = Origin.StartsWith(TEXT("https://"));
    if (!Secure && !Origin.StartsWith(TEXT("http://"))) return false;
    const FString Address = Origin.Mid(Secure ? 8 : 7);
    if (Address.IsEmpty() || Address.Len() > 255) return false;
    for (TCHAR C : Address)
    {
        if (!FChar::IsAlnum(C) && C != '.' && C != '-' && C != ':') return false;
    }
    FString Host = Address;
    FString Port;
    if (Address.Split(TEXT(":"), &Host, &Port))
    {
        if (Port.IsEmpty() || Port.Len() > 5 || !Port.IsNumeric()) return false;
        if (FCString::Atoi(*Port) < 1 || FCString::Atoi(*Port) > 65535) return false;
    }
    return !Host.IsEmpty() && (Secure || Host == TEXT("127.0.0.1") || Host == TEXT("localhost"));
}

FString SafeName(FString Name)
{
    Name.TrimStartAndEndInline();
    if (Name.IsEmpty() || Name.Len() > 20) return TEXT("Pilote");
    for (TCHAR Letter : Name)
    {
        if (Letter < 32 || Letter == '<' || Letter == '>') return TEXT("Pilote");
    }
    return Name;
}

bool Number(const FJsonObject& Json, const TCHAR* Key, double& Result, double Min, double Max)
{
    return Json.TryGetNumberField(Key, Result) && FMath::IsFinite(Result) && Result >= Min && Result <= Max;
}
}

void FDriveRoom::Begin(ASportsCar* Car)
{
    Player = Car;
    FString Invitation;
    FString Driver;
    const TCHAR* Args = FCommandLine::Get();
    FParse::Value(Args, TEXT("RoomServer="), Server);
    Server.RemoveFromEnd(TEXT("/"));
    FParse::Value(Args, TEXT("PlayerName="), Driver);
    if (FParse::Value(Args, TEXT("Room="), Invitation))
    {
        Join(Invitation, Driver);
    }
}

void FDriveRoom::Join(FString Invitation, FString Driver)
{
    Invitation.TrimStartAndEndInline();
    Invitation.ToUpperInline();
    const bool Creating = Invitation == TEXT("CREATE");
    if (!ValidOrigin(Server) || !Player.IsValid())
    {
        Status = TEXT("Adresse de serveur incorrecte");
        return;
    }
    if (!Creating && !ValidInvitation(Invitation))
    {
        Status = TEXT("Code de salon invalide");
        return;
    }
    End();
    Status = TEXT("Connexion au salon…");
    if (!Creating) Code = Invitation;
    Send(Creating ? TEXT("create") : TEXT("join"), SafeName(Driver));
}

bool FDriveRoom::IsConnected() const
{
    return !Token.IsEmpty();
}

void FDriveRoom::Send(const FString& Action, const FString& Driver)
{
    TSharedRef<FJsonObject> Body = MakeShared<FJsonObject>();
    Body->SetStringField(TEXT("action"), Action);
    if (!Code.IsEmpty()) Body->SetStringField(TEXT("room"), Code);
    if (!Token.IsEmpty()) Body->SetStringField(TEXT("token"), Token);
    if (!Driver.IsEmpty()) Body->SetStringField(TEXT("name"), Driver);
    if (Action == TEXT("create"))
    {
        Body->SetNumberField(TEXT("density"), 0);
        Body->SetBoolField(TEXT("collisions"), false);
    }
    if (Action == TEXT("sync"))
    {
        const auto* Car = Player.Get();
        const FVector P = Car->GetActorLocation();
        const FRotator R = Car->GetActorRotation();
        const double Sign = Car->CurrentGear() < 0 ? -1. : 1.;
        auto Pose = MakeShared<FJsonObject>();
        Pose->SetNumberField(TEXT("x"), P.X / 100 + 3000);
        Pose->SetNumberField(TEXT("z"), P.Y / 100 - 2700);
        Pose->SetNumberField(TEXT("y"), P.Z / 100 + 170);
        Pose->SetNumberField(TEXT("yaw"), FMath::DegreesToRadians(R.Yaw + 90.));
        Pose->SetNumberField(TEXT("pitch"), FMath::DegreesToRadians(R.Pitch));
        Pose->SetNumberField(TEXT("roll"), FMath::DegreesToRadians(-R.Roll));
        Pose->SetNumberField(TEXT("speed"), Car->IsDrivePaused() ? 0. : Car->SpeedKmh() * Sign / 3.6);
        Pose->SetNumberField(TEXT("steer"), Car->SteeringRadians());
        Pose->SetBoolField(TEXT("brake"), Car->BrakeLights());
        Body->SetObjectField(TEXT("pose"), Pose);
    }

    FString Payload;
    FJsonSerializer::Serialize(Body, TJsonWriterFactory<>::Create(&Payload));
    auto Request = FHttpModule::Get().CreateRequest();
    Request->SetURL(Server + TEXT("/api/race"));
    Request->SetVerb(TEXT("POST"));
    Request->SetHeader(TEXT("Origin"), Server);
    Request->SetHeader(TEXT("Content-Type"), TEXT("application/json"));
    Request->SetContentAsString(Payload);
    Request->SetTimeout(Action == TEXT("sync") ? 4.5f : 20.f);
    if (Action == TEXT("leave"))
    {
        Request->ProcessRequest();
        return;
    }
    Pending = Request;
    if (!Request->ProcessRequest()) Fail(TEXT("Serveur inaccessible"));
}

void FDriveRoom::End()
{
    if (Pending)
    {
        Pending->CancelRequest();
        Pending.Reset();
    }
    if (IsConnected()) Send(TEXT("leave"));
    for (auto& Pair : Peers)
    {
        if (Pair.Value.Actor.IsValid()) Pair.Value.Actor->Destroy();
    }
    Peers.Reset();
    Code.Reset();
    Token.Reset();
    Status.Reset();
    Failures = 0;
    UntilSync = 0;
}

void FDriveRoom::Fail(const FString& Message)
{
    End();
    Status = Message;
}

void FDriveRoom::Receive(const FHttpResponsePtr& Response)
{
    if (!Response || Response->GetResponseCode() >= 500)
    {
        if (IsConnected() && ++Failures < 3)
        {
            Status = TEXT("Connexion interrompue…");
            UntilSync = .5f;
            return;
        }
        Fail(TEXT("Serveur de salon indisponible"));
        return;
    }
    const int32 Result = Response->GetResponseCode();
    if (Result != 200)
    {
        if (Result == 404) Fail(TEXT("Salon introuvable"));
        else if (Result == 409) Fail(TEXT("Salon complet ou course en cours"));
        else if (Result == 403) Fail(TEXT("Session expirée ou serveur non autorisé"));
        else Fail(TEXT("Connexion au salon refusée"));
        return;
    }
    TSharedPtr<FJsonObject> State;
    const TArray<TSharedPtr<FJsonValue>>* Players = nullptr;
    FString Invitation;
    FString Identity;
    FString Secret;
    bool Collisions = false;
    if (Response->GetContent().Num() > 256 * 1024 ||
        !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Response->GetContentAsString()), State) ||
        !State || !State->TryGetArrayField(TEXT("players"), Players) ||
        Players->IsEmpty() || Players->Num() > 6 ||
        !State->TryGetStringField(TEXT("room"), Invitation) || !ValidInvitation(Invitation) ||
        (!Code.IsEmpty() && Invitation != Code) ||
        !State->TryGetStringField(TEXT("id"), Identity) || Identity.Len() != 20 ||
        !State->TryGetStringField(TEXT("token"), Secret) || Secret.Len() != 48 ||
        (!Token.IsEmpty() && Token != Secret) ||
        !State->TryGetBoolField(TEXT("collisions"), Collisions))
    {
        Fail(TEXT("Réponse de salon invalide"));
        return;
    }
    Code = Invitation;
    Token = Secret;
    Failures = 0;
    if (!State->HasTypedField<EJson::Null>(TEXT("track")) || Collisions)
    {
        Fail(TEXT("Choisissez une balade sans contacts"));
        return;
    }
    TSet<FString> Present;
    for (const auto& Value : *Players)
    {
        const TSharedPtr<FJsonObject>* Entry = nullptr;
        FString Id;
        if (!Value->TryGetObject(Entry) || !(*Entry)->TryGetStringField(TEXT("id"), Id)) continue;
        if (Id == Identity || Id.Len() != 20 || Present.Num() >= 5) continue;
        if (UpdatePeer(Id, **Entry)) Present.Add(Id);
    }
    for (auto It = Peers.CreateIterator(); It; ++It)
    {
        if (Present.Contains(It.Key())) continue;
        if (It.Value().Actor.IsValid()) It.Value().Actor->Destroy();
        It.RemoveCurrent();
    }
    Status = FString::Printf(TEXT("Salon %s · %d/6"), *Code, Players->Num());
}

bool FDriveRoom::UpdatePeer(const FString& Id, const FJsonObject& Entry)
{
    const TSharedPtr<FJsonObject>* Object = nullptr;
    if (!Entry.TryGetObjectField(TEXT("pose"), Object)) return false;
    const FJsonObject& Pose = **Object;
    double X, Y, Z, Yaw, Pitch, Roll, Steer, Speed;
    if (!Number(Pose, TEXT("x"), X, 2050, 3950) ||
        !Number(Pose, TEXT("z"), Z, -3200, -2200) ||
        !Number(Pose, TEXT("y"), Y, 150, 230) ||
        !Number(Pose, TEXT("yaw"), Yaw, -1e6, 1e6) ||
        !Number(Pose, TEXT("pitch"), Pitch, -1e6, 1e6) ||
        !Number(Pose, TEXT("roll"), Roll, -1e6, 1e6) ||
        !Number(Pose, TEXT("steer"), Steer, -1.6, 1.6) ||
        !Number(Pose, TEXT("speed"), Speed, -250, 250)) return false;

    FPeer& Peer = Peers.FindOrAdd(Id);
    Peer.Target = FVector((X - 3000) * 100, (Z + 2700) * 100, (Y - 170) * 100);
    Peer.Rotation = FRotator(FMath::RadiansToDegrees(Pitch), FMath::RadiansToDegrees(Yaw) - 90,
        FMath::RadiansToDegrees(-Roll)).GetNormalized();
    Peer.Steer = Steer;
    Peer.Speed = Speed;
    Pose.TryGetBoolField(TEXT("brake"), Peer.Braking);
    if (!Peer.Actor.IsValid())
    {
        AActor* Ghost = Player->GetWorld()->SpawnActor<AActor>();
        if (!Ghost) return false;
        Peer.Actor = Ghost;
        auto* Root = NewObject<USceneComponent>(Ghost);
        Ghost->SetRootComponent(Root);
        Root->RegisterComponent();
        Ghost->SetActorLocationAndRotation(Peer.Target, Peer.Rotation);
        Ghost->SetActorEnableCollision(false);
        Peer.Car.Build(Ghost, Root);
        FString Name;
        Entry.TryGetStringField(TEXT("name"), Name);
        Peer.Name = SafeName(Name);
    }
    return true;
}

void FDriveRoom::Tick(float Dt)
{
    if (!Player.IsValid()) return;
    UntilSync -= Dt;
    if (Pending && EHttpRequestStatus::IsFinished(Pending->GetStatus()))
    {
        const auto Response = Pending->GetResponse();
        Pending.Reset();
        Receive(Response);
    }
    if (!IsConnected()) return;
    if (!Pending && UntilSync <= 0)
    {
        Send(TEXT("sync"));
        UntilSync = .065f;
    }

    for (auto& Pair : Peers)
    {
        auto& Peer = Pair.Value;
        AActor* Ghost = Peer.Actor.Get();
        if (!Ghost) continue;
        const FVector OldPosition = Ghost->GetActorLocation();
        const bool Jump = FVector::Dist(OldPosition, Peer.Target) > 1600;
        const FVector Position = Jump ? Peer.Target : FMath::VInterpTo(OldPosition, Peer.Target, Dt, 16);
        const FRotator Rotation = Jump ? Peer.Rotation : FMath::RInterpTo(Ghost->GetActorRotation(), Peer.Rotation, Dt, 16);
        Ghost->SetActorLocationAndRotation(Position, Rotation);
        Ghost->SetActorHiddenInGame(FVector::Dist(Position, Player->GetActorLocation()) < 285);
        Peer.Spin = FMath::Fmod(Peer.Spin + Peer.Speed * Dt / .35, 2. * PI);
        Peer.Car.Update(Peer.Steer, Peer.Spin, Peer.Braking);
    }
}

void FDriveRoom::DrawLabels(AHUD* Hud) const
{
    if (!Hud || !Player.IsValid()) return;
    for (const auto& Pair : Peers)
    {
        const FPeer& Peer = Pair.Value;
        if (!Peer.Actor.IsValid() || Peer.Actor->IsHidden()) continue;
        const FVector Position = Peer.Actor->GetActorLocation();
        if (FVector::Dist(Position, Player->GetActorLocation()) > 12000) continue;
        const FVector Screen = Hud->Project(Position + FVector(0, 0, 200));
        if (Screen.Z <= 0) continue;
        const float X = Screen.X - Peer.Name.Len() * 3.5f;
        Hud->DrawText(Peer.Name, FLinearColor::Black, X + 1, Screen.Y + 1);
        Hud->DrawText(Peer.Name, FLinearColor::White, X, Screen.Y);
    }
}

