#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Effects.generated.h"

class UInstancedStaticMeshComponent;
enum class EBit : uint8 { Hummus, Crumb, Leaf, Plastic, Water, Spark, Confetti, Chickpea, Melon, Schug, Count };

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
    /** Positions in metres. Floor is the height of the ground and Slope how much it rises per metre along X and Y. */
    void Puff(const FVector& P, const FVector& V, float Size, float Life, const FLinearColor& Tone, float Strength, float Drag = 2.2f);
    void Bits(EBit Kind, const FVector& P, const FVector& V, int32 Count, float Spread, float Size = 1.f, float Floor = -1e9f, const FVector& Slope = FVector::ZeroVector);
    void Skid(const FVector& A, const FVector& B, const FVector& Up, float Width, float Strength);
private:
    struct FPuff { FVector P, V; float Size, Age, Life, Strength, Turn; FLinearColor Tone; float Drag; };
    struct FBit { FVector P, V; FQuat Q; FVector Spin; float Size, Age, Life, Floor; FVector Slope; };
    static constexpr int32 MaxPuffs = 420, MaxSkids = 2600, MaxBits = 260;
    TArray<FPuff> Puffs; TArray<FBit> Flying[int32(EBit::Count)]; int32 NextSkid = 0; FRandomStream Dice{71}; FVector Seen = FVector::ZeroVector;   // where the picture was last taken from
    UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Smoke;
    UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Rubber;
    UPROPERTY() TArray<TObjectPtr<UInstancedStaticMeshComponent>> Chunks;
};
