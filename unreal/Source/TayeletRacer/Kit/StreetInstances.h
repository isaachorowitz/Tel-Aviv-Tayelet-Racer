#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "StreetInstances.generated.h"

class UInstancedStaticMeshComponent;

UCLASS()
class TAYELETRACER_API AStreetInstances : public AActor
{
    GENERATED_BODY()
public:
    AStreetInstances();

    UPROPERTY(VisibleAnywhere,BlueprintReadOnly,Category="Racer")
    TObjectPtr<UInstancedStaticMeshComponent> Pieces;

    UFUNCTION(BlueprintCallable,Category="Racer|Authoring")
    void Populate(UStaticMesh* Mesh,const TArray<FTransform>& Locations, bool bPhysical, int32 CullDistance);
};
