#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "CityBuilder.generated.h"

class UStaticMesh;
class USkeletalMesh;
class UAnimSequence;
class UPhysicsAsset;
class UStaticMeshComponent;

/** The editor takes compact, versioned triangles from the survey exporter.
 * No Python, editor module or generated source file is needed in the game. */
UCLASS()
class TAYELETRACER_API UCityBuilder : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable, Category="Racer|Authoring")
    static UPhysicsAsset* BuildChassis(const FString& PackagePath,const TArray<FVector>& Centers,
        const TArray<FVector>& Dimensions);
    UFUNCTION(BlueprintCallable, Category="Racer|Authoring")
    static USkeletalMesh* ImportActorSkin(const FString& PackagePath,const FString& SourceFile,
        const TArray<UMaterialInterface*>& Materials,USkeletalMesh* Reference);
    UFUNCTION(BlueprintCallable, Category="Racer|Authoring")
    static bool WriteReference(USkeletalMesh* Mesh);
    UFUNCTION(BlueprintCallable, Category="Racer|Authoring")
    static UAnimSequence* ImportAction(const FString& PackagePath,const FString& SourceFile,USkeletalMesh* Reference);
    /** Read the actual render fallback and Chaos triangles of an actor after loading its saved level. */
    UFUNCTION(BlueprintCallable, Category="Racer|Authoring")
    static bool InspectShell(UStaticMeshComponent* Component);
    UFUNCTION(BlueprintCallable, Category="Racer|Authoring")
    static int32 CountTriangles(UStaticMeshComponent* Component);
    UFUNCTION(BlueprintCallable, Category="Racer|Authoring")
    static bool InspectSurfaces(UStaticMeshComponent* Component, bool bLandmark);
    UFUNCTION(BlueprintCallable, Category="Racer|Authoring")
    static bool HasStreaming(UObject* WorldObject);
    UFUNCTION(BlueprintCallable, Category="Racer|Authoring")
    static float LightingFieldScale(UStaticMesh* Mesh);
    /** Only the recessed, nonphysical horizon meshes bypass the near streaming grid. */
    UFUNCTION(BlueprintCallable, Category="Racer|Authoring")
    static bool SetHorizon(AActor* Actor, bool bSet);
    UFUNCTION(BlueprintCallable, Category="Racer|Authoring")
    static UStaticMesh* ImportSurveyMesh(const FString& PackagePath, const FString& SourceFile,
        const TArray<UMaterialInterface*>& Materials, bool bPhysical, bool bNanite, float FieldScale=1.0f);
    /** While a batch is open, ImportSurveyMesh only prepares geometry. Closing it builds everything in parallel and
     * saves it. Returns the package paths that failed. */
    UFUNCTION(BlueprintCallable, Category="Racer|Authoring")
    static void OpenSurveyBatch();
    UFUNCTION(BlueprintCallable, Category="Racer|Authoring")
    static TArray<FString> CloseSurveyBatch();
};
