#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RaceEnvironment.generated.h"

class UDirectionalLightComponent; class USkyLightComponent; class UExponentialHeightFogComponent; class UPostProcessComponent; class UStaticMeshComponent;
class UMaterialParameterCollectionInstance;

/** Sun, HDR sky, haze, exposure and the film grade. One actor so every course shares a single look. */
UCLASS()
class TAYELETRACER_API ARaceEnvironment : public AActor
{
    GENERATED_BODY()
public:
    ARaceEnvironment();
    void Set(bool bSunset);
    void Pulse(float Speed, float Hit);   // motion blur and fringe follow the race
    virtual void Tick(float Dt) override;
    UPROPERTY() TObjectPtr<UDirectionalLightComponent> Sun;
    UPROPERTY() TObjectPtr<USkyLightComponent> Sky;
    UPROPERTY() TObjectPtr<UExponentialHeightFogComponent> Haze;
    UPROPERTY() TObjectPtr<UPostProcessComponent> Grade;
    UPROPERTY() TObjectPtr<UStaticMeshComponent> Dome;
    UPROPERTY() TObjectPtr<UMaterialParameterCollectionInstance> Climate;
private:
    float Clock = 0;
};
