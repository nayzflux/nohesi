#include "DriveMirror.h"

#include "Components/SceneCaptureComponent2D.h"
#include "Drive.h"
#include "Engine/TextureRenderTarget2D.h"
#include "GameFramework/HUD.h"
#include "GameFramework/PlayerController.h"
#include "Misc/App.h"

void FDriveMirror::Build(ASportsCar* Car)
{
    if (!Car || !FApp::CanEverRender() || Camera.IsValid())
    {
        return;
    }

    auto* Rear = NewObject<USceneCaptureComponent2D>(Car);
    Rear->SetupAttachment(Car->GetRootComponent());
    Rear->SetRelativeLocationAndRotation(FVector(-120, 0, 125), FRotator(-4, 180, 0));
    Rear->HiddenActors.Add(Car);
    Rear->FOVAngle = 91.f;
    Rear->MaxViewDistanceOverride = 14500.f;
    Rear->LODDistanceFactor = 2.8f;
    Rear->bCaptureEveryFrame = false;
    Rear->bCaptureOnMovement = false;
    Rear->bUseRayTracingIfEnabled = false;

    // Keep auto-exposure history between captures for day/night transitions.
    Rear->bAlwaysPersistRenderingState = true;
    Rear->CaptureSource = SCS_FinalColorLDR;
    Rear->PostProcessBlendWeight = 1.f;
    Rear->PostProcessSettings.bOverride_AutoExposureBias = true;
    Rear->PostProcessSettings.AutoExposureBias = -0.35f;
    Rear->ShowFlags.SetTemporalAA(false);
    Rear->ShowFlags.SetMotionBlur(false);
    Rear->ShowFlags.SetDepthOfField(false);
    Rear->ShowFlags.SetBloom(false);
    Rear->ShowFlags.SetScreenSpaceReflections(false);
    Rear->ShowFlags.SetLumenReflections(false);
    Rear->ShowFlags.SetLumenGlobalIllumination(false);
    Rear->ShowFlags.SetDynamicShadows(false);
    Rear->ShowFlags.SetContactShadows(false);
    Rear->ShowFlags.SetAmbientOcclusion(false);
    Rear->ShowFlags.SetVolumetricFog(false);
    Rear->ShowFlags.SetCloud(false);

    Rear->RegisterComponent();
    Rear->SetComponentTickEnabled(false);
    Camera = Rear;
}

void FDriveMirror::Tick(float Dt, bool Active)
{
    auto* Rear = Camera.Get();
    bVisible = Active && Rear;
    if (!bVisible)
    {
        UntilCapture = 0;
        return;
    }

    if (!Rear->TextureTarget)
    {
        auto* Target = NewObject<UTextureRenderTarget2D>(Rear);
        Target->RenderTargetFormat = RTF_RGBA8_SRGB;
        Target->bForceLinearGamma = false;
        Target->bAutoGenerateMips = false;
        Target->ClearColor = FLinearColor::Black;
        Target->InitAutoFormat(448, 120);
        Rear->TextureTarget = Target;
    }

    // Schedule at most one view per frame and drop missed frames after stalls.
    constexpr float Period = 1.f / 20.f;
    UntilCapture -= Dt;
    if (UntilCapture <= 0)
    {
        UntilCapture = FMath::Max(0.f, UntilCapture + Period);
        Rear->CaptureSceneDeferred();
    }
}

void FDriveMirror::Draw(AHUD* Hud) const
{
    const auto* Rear = Camera.Get();
    if (!bVisible || !Rear || !Rear->TextureTarget || !Hud)
    {
        return;
    }
    const auto* Driver = Cast<ASportsCar>(Hud->GetOwningPawn());
    const auto* Controller = Hud->GetOwningPlayerController();
    if (!Driver || !Controller || Driver->IsDrivePaused() || Driver->Aerial || Driver->FreeCamera)
    {
        return;
    }

    int32 Width = 0;
    int32 Height = 0;
    Controller->GetViewportSize(Width, Height);
    if (Width <= 0 || Height <= 0)
    {
        return;
    }

    // Match DriveUI's safe area. Leave the score, overtake bonus and race
    // countdown in the centre and reserve the right-hand status strip.
    const float Scale = FMath::Min(Width / 1280.f, Height / 720.f);
    const float X = Width - 333 * Scale;
    const float Y = (Driver->Room.Status.IsEmpty() ? 77 : 132) * Scale;
    const float W = 301 * Scale;
    const float H = 85 * Scale;
    const float Rim = 3 * Scale;
    Hud->DrawRect(FLinearColor(FColor(12, 20, 32)), X, Y, W, H);
    Hud->DrawRect(FLinearColor(FColor(86, 97, 108)), X, Y, W, Scale);

    // Flip the horizontal UVs so cars overtaking on the left stay on the left.
    Hud->DrawTexture(Rear->TextureTarget.Get(), X + Rim, Y + Rim, W - 2 * Rim, H - 2 * Rim,
        1, 0, -1, 1, FLinearColor::White, BLEND_Opaque);
}
