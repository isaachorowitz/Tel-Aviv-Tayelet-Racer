#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Effects.generated.h"

class UInstancedStaticMeshComponent;
enum class EBit : uint8 { Hummus, Crumb, Leaf, Plastic, Water, Spark, Confetti, Count };

/** Tyre smoke, dust, rubber marks and flying bits. Everything is instanced and capped, so a pile-up costs the same as a clean lap. */
UCLASS()
class TAYELETRACER_API ARaceEffects : public AActor
{
    GENERATED_BODY()
public:
    ARaceEffects();
    virtual void BeginPlay() override;
    void Clear();
    void Step(float Dt, const FVector& Eye);
    /** Positions in metres. */
    void Puff(const FVector& P, const FVector& V, float Size, float Life, const FLinearColor& Tone, float Strength);
    void Bits(EBit Kind, const FVector& P, const FVector& V, int32 Count, float Spread, float Size = 1.f, float Floor = -1e9f);
    void Skid(const FVector& A, const FVector& B, const FVector& Up, float Width, float Strength);
private:
    struct FPuff { FVector P, V; float Size, Age, Life, Strength, Turn; FLinearColor Tone; };
    struct FBit { FVector P, V; FQuat Q; FVector Spin; float Size, Age, Life, Floor; };
    static constexpr int32 MaxPuffs = 420, MaxSkids = 2600, MaxBits = 260;
    TArray<FPuff> Puffs; TArray<FBit> Flying[int32(EBit::Count)]; int32 NextSkid = 0; FRandomStream Dice{71};
    UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Smoke;
    UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Rubber;
    UPROPERTY() TArray<TObjectPtr<UInstancedStaticMeshComponent>> Chunks;
};
