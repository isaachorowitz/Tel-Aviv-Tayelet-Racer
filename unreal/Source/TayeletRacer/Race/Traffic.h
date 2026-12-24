#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Traffic.generated.h"

class UInstancedStaticMeshComponent;

/** The northbound lane of the seafront road, which stays open while the race is on the boardwalk. */
UCLASS()
class ARaceTraffic : public AActor
{
    GENERATED_BODY()
public:
    ARaceTraffic();
    void Load();
    void Show(bool b);
    virtual void Tick(float Dt) override;
private:
    struct FCar { int32 Kind, Slot; float At; };
    void Fill();
    FTransform Spot(float At) const;
    UPROPERTY() TArray<TObjectPtr<UInstancedStaticMeshComponent>> Kinds;
    TArray<TArray<FTransform>> Moves, Was; TArray<FCar> Cars; TArray<FVector> Path; TArray<float> Along; float Clock = 0; bool bWaiting = false;
};
