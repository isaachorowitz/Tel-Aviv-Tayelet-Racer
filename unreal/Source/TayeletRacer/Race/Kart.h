#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "KartSim.h"
#include "Cabinet.h"
#include "Kart.generated.h"

class UPoseableMeshComponent; class UStaticMeshComponent; class UStaticMesh; class USkeletalMesh; class UMaterialInstanceDynamic;

namespace Race
{
    struct FRacer
    {
        const TCHAR* Id; const TCHAR* Name; const TCHAR* Hebrew; const TCHAR* Line;
        FLinearColor Paint, Trim; float Skill; float Height;
    };
    TArrayView<const FRacer> Racers();
}

/** The visible kart: chassis, four separate wheels, a turning wheel and a posed driver, all driven by the simulation. */
UCLASS()
class TAYELETRACER_API AKart : public AActor
{
    GENERATED_BODY()
public:
    AKart();
    void Dress(int32 RacerIndex, int32 Number);
    /** Independent visual choices, 0 stock and 1..3 collectible. Dress resets them. */
    void SetStyle(int32 Paint, int32 Outfit, int32 Plate);
    void Show(float Alpha, float Dt);
    FVector Eye() const;
    /** Seen from the driver's own eyes, the head is out of the picture. */
    void Behead(bool b);
    /** Top of the hair, hat or bare head, in centimetres. */
    FVector Crown() const;
    /** Where the driver's mouth is, in metres. */
    FVector Mouth() const;
    /** 0 drives, 1 celebrates, 2 sulks. */
    void Mood(int32 M) { if (M != Face) { Face = M; LastHelm = 99; } }
    float Dirty = 0, Squash = 0;
    bool bHeadless = false;

    Race::FKartSim Sim;
    Race::FKartInput Input;
    int32 Racer = 0, Number = 0;
    bool bPlayer = false;
    // Racing with other people: Who is the seat of the person driving it (-1 is a computer rival), the name they gave, and whether another game moves it.
    int32 Who = -1; FString Handle; bool bRemote = false;
    /** The name to show: the player's own, or the racer's. */
    FString Called() const { return Handle.IsEmpty() ? FString(Race::Racers()[Racer].Name) : Handle; }

    // Race bookkeeping, owned by the race mode.
    float Along = 0, Side = 0, Best = 0, Finish = 0, Wrong = 0, Stuck = 0, Ghost = 0, Off = 0, Bump = 0, LastBump = 0;
    int32 Rank = 0, Gate = 0, Resets = 0, Hits = 0;
    TArray<float> Splits;
    bool bDone = false;

    // Cosmetic attachments. No extra collision, input or replicated state.
    UPROPERTY() TArray<TObjectPtr<USceneComponent>> Accessories;
    float RouteLength=0;
    bool bSanctuary=false;
    bool IsLime() const { return Racer == 9; }
    float Smoke = 0, Arak = 0;

    // Balagan mode.
    int32 Item = -1; int32 Landed = 0, Taken = 0; float ItemRoll = 0, Shield = 0, Splat = 0, Drift = 0, Laugh = 0; int32 DriftSide = 0; float Schug = 0, Slowed = 0, Ride = 0; int32 Beans = 0; float Bare = 0, BareNow = 0, BareMost = 0;   // seconds of burning eyes, of a parking ticket, of the scooter driving by itself; chickpeas picked up
    float Haul = 0;   // extra top speed for a computer rival far behind the nearest person
    float Skate = 0, Mercy = 0, Sure = 0, Keen = 1;   // seconds of sliding on chickpeas, of being left alone after a hit, of sure feet after a slide; the skill to go back to

    // Brain.
    float Skill = 1, Phase = 0, Lane = 0, LaneWant = 0, Think = 0, UseIn = 0, Reversing = 0, KnockAt = -9, Idle = 0, Gained = 0; int32 Cooler = -1;   // the cooler it is driving for
    void Knock(float Now) { if (Now - KnockAt > .35f || Now < KnockAt) ++Hits; KnockAt = Now; }

    UPROPERTY() TObjectPtr<USceneComponent> Base;
    UPROPERTY() TObjectPtr<UStaticMeshComponent> Body;
    UPROPERTY() TObjectPtr<UStaticMeshComponent> Bumper;
    UPROPERTY() TObjectPtr<UStaticMeshComponent> Topper;
    UPROPERTY() TObjectPtr<UStaticMeshComponent> Helm;
    UPROPERTY() TObjectPtr<UStaticMeshComponent> Gunk;   // hummus worn on the head
    UPROPERTY() TObjectPtr<UStaticMeshComponent> Scoot;  // the rented scooter
    UPROPERTY() TObjectPtr<UStaticMeshComponent> Fine;   // the parking ticket
    UPROPERTY() TObjectPtr<UStaticMeshComponent> Tire[4];
    UPROPERTY() TObjectPtr<UPoseableMeshComponent> Driver;
    UPROPERTY() TArray<TObjectPtr<UMaterialInstanceDynamic>> Paints;
private:
    void RefreshStyle();
    int32 PaintChoice = 0, OutfitChoice = 0, PlateChoice = 0;
    float WheelRoll[4] = {};
    void Seat();
    void Steer(float Angle);
    FTransform Ref(FName Bone) const;
    FVector Lean = FVector::ZeroVector; float HelmAngle = 0, LastHelm = 99; FVector Hip = FVector::ZeroVector; float Look = 0, Tall = 0; int32 Face = 0; float Beat = 0; bool bRub = false, bRiding = false;
};
