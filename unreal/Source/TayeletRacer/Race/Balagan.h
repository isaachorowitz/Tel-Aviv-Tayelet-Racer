#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Balagan.generated.h"

class UStaticMeshComponent; class UStaticMesh; class ARaceMode; class AKart;

enum class EItem : uint8 { Hummus, Falafel, Matkot, Limonana, Krembo, Kafkaf, Count };
namespace Race { struct FItemText { const TCHAR* Name; const TCHAR* Hebrew; const TCHAR* What; }; const FItemText& ItemText(int32 I); }

/** The beach food fight: coolers to drive through and six things to do with what is inside. */
UCLASS()
class TAYELETRACER_API ABalagan : public AActor
{
    GENERATED_BODY()
public:
    ABalagan();
    void Set(ARaceMode* InMode, bool bOn);
    void Step(float Dt);
    void Use(AKart& K);
    bool On() const { return bOn; }
    /** Distance to the nearest hummus on this side ahead, for the drivers' eyes. */
    bool SlickAhead(const AKart& K, float Reach, float& Side) const;
    TArray<float> Laughs;
private:
    struct FBox { float Along, Side; FVector P; float Back = 0; TObjectPtr<UStaticMeshComponent> C; };
    struct FSlick { float Along, Side; FVector P; float Life; int32 Owner; float Age = 0; UStaticMeshComponent* C; };
    struct FShot { EItem Kind; int32 Owner, Target; float Along, Side, Speed, Drift, Life, Up, Age = 0; FVector P; UStaticMeshComponent* C; };
    void Hit(AKart& K, int32 By, EItem What, const FVector& At);
    UStaticMeshComponent* Take(EItem Kind); void Give(UStaticMeshComponent*& C);
    EItem Roll(const AKart& K);
    int32 Index(const AKart& K) const;
    TArray<FBox> Boxes; TArray<FSlick> Slicks; TArray<FShot> Shots; ARaceMode* Mode = nullptr; bool bOn = false; float Clock = 0; FRandomStream Dice{5};
    UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Pool;
    UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Coolers;
    UPROPERTY() TArray<TObjectPtr<UStaticMesh>> Meshes;
    UPROPERTY() TObjectPtr<UStaticMesh> Cooler;
    UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Bubbles;
};
