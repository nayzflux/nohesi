#pragma once

#include "CoreMinimal.h"

class AHUD;
class ASportsCar;
class USceneCaptureComponent2D;

class FDriveMirror
{
public:
    void Build(ASportsCar* Car);
    void Tick(float Dt, bool Active);
    void Draw(AHUD* Hud) const;

private:
    TWeakObjectPtr<USceneCaptureComponent2D> Camera;
    float UntilCapture = 0;
    bool bVisible = false;
};
