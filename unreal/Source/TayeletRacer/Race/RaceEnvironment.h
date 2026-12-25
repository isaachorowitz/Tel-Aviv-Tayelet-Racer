#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RaceEnvironment.generated.h"

class UDirectionalLightComponent; class USkyLightComponent; class UExponentialHeightFogComponent; class UPostProcessComponent; class UStaticMeshComponent;
class UMaterialParameterCollectionInstance; class ULevelStreamingDynamic;

/** Sun, HDR sky, haze, exposure and the film grade. One actor so every course shares a single look. */
UCLASS()
class TAYELETRACER_API ARaceEnvironment : public AActor
{
    GENERATED_BODY()
public:
    ARaceEnvironment();
    void Set(bool bSunset);
    void Pulse(float Speed, float Hit);   // motion blur and fringe follow the race
    /** The browser starts with what the menu shows, and the rest of the city comes in behind it (scripts/web/world.py). True once it is all here, and always in the Mac game. */
    bool Whole() const { return !bRest; }
    /** The same, from somebody who is waiting for it: it is then fetched at once. */
    bool Ready() { bWanted = true; return !bRest; }
    /** Stands still until all of it is. */
    void Finish();
    virtual void BeginPlay() override;
    virtual void Tick(float Dt) override;
    TArray<TWeakObjectPtr<USceneComponent>> PrayerRows;
    TWeakObjectPtr<USceneComponent> RooftopBanner;
    UPROPERTY() TObjectPtr<UDirectionalLightComponent> Sun;
    UPROPERTY() TObjectPtr<USkyLightComponent> Sky;
    UPROPERTY() TObjectPtr<UExponentialHeightFogComponent> Haze;
    UPROPERTY() TObjectPtr<UPostProcessComponent> Grade;
    UPROPERTY() TObjectPtr<UStaticMeshComponent> Dome;
    UPROPERTY() TObjectPtr<UMaterialParameterCollectionInstance> Climate;
private:
    void Bring(bool bNow = false);
    void Sort() const;
    UPROPERTY() TObjectPtr<ULevelStreamingDynamic> Rest;
    float Clock = 0, Asked = 0; bool bRest = false, bWanted = false;
};
