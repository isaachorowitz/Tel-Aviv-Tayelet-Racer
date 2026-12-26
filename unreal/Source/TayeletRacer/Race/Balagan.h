#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Field.h"
#include "Net.h"
#include "Balagan.generated.h"

class UStaticMeshComponent; class UInstancedStaticMeshComponent; class UStaticMesh; class ARaceMode; class AKart;

enum class EItem : uint8 { Hummus, Falafel, Matkot, Limonana, Krembo, Kafkaf, Schug, Chickpeas, Watermelon, Ticket, Scooter, Hookah, Smoke, Shoko, Arak,
    Bamba, Bourekas, Amba, Inspector, Pipe, Pigeons, Taxi, Count };
namespace Race { struct FItemText { const TCHAR* Name; const TCHAR* Hebrew; const TCHAR* What; const TCHAR* Icon; }; const FItemText& ItemText(int32 I); }

/**
 * The beach food fight: coolers and chickpeas to drive through and twenty-two things to do with what is inside.
 * Whoever owns a kart decides what happens to it, writes that down as an FItemEvent and tells the others. The same functions then show it here and there:
 * Spawn for something used, Land for a hit, Open for a cooler, Gather for chickpeas. Heard only has to pick the right one.
 */
UCLASS()
class TAYELETRACER_API ABalagan : public AActor
{
    GENERATED_BODY()
public:
    ABalagan();
    void Set(ARaceMode* InMode, bool bOn);
    void Step(float Dt);
    void Use(AKart& K);
    /** Whether a computer rival would use what it holds right now. */
    bool Wants(const AKart& K) const;
    bool On() const { return bOn; }
    /** Where on the road the cooler is that this empty-handed computer driver should go for, if there is one for it in the next row. */
    bool CoolerAhead(AKart& K, float& Side) const;
    /** Distance to the nearest mess on this side ahead, for the drivers' eyes. */
    bool SlickAhead(const AKart& K, float Reach, float& Side) const;
    TArray<float> Laughs;
    /** Something another player's game reported. Late is how long ago it happened, in seconds. */
    void Heard(const Race::FItemEvent& E, float Late);
    /** A number for something thrown that no other game in the race will use. */
    uint16 NewId();
    /** Decides what lies where on the course. The same number in every player's game, set before Set. */
    int32 Seed = 5;
    virtual void Destroyed() override;
private:
    using FEvent = Race::FItemEvent;
    /** What came of a hit: it worked, the krembo took it, or nothing happened. */
    enum EOutcome { Full, Popped, Shrugged };
    struct FBox { float Along, Side; FVector P; float Back = 0; TObjectPtr<UStaticMeshComponent> C; };
    struct FSlick { EItem Kind; uint16 Id; int32 Owner; float Along, Side, Life, Turn; FVector P; float Age = 0; UStaticMeshComponent* C = nullptr; };
    struct FShot { EItem Kind; uint16 Id; uint8 Part; int32 Owner, Target; float Along, Side, Speed, Drift, Life, Up = .45f, Age = 0, Wait = 0, Held = 0; FVector P = FVector::ZeroVector; UStaticMeshComponent* C = nullptr; };
    /** Flies through the air to one kart and always arrives. Its part number is that kart. */
    struct FLob { EItem Kind; uint16 Id; int32 Owner, Target; float Time, Age = 0; FVector From; UStaticMeshComponent* C = nullptr; };
    struct FTally { int32 Uses = 0, Hits = 0, Popped = 0, Shrugged = 0; };
    struct FHand
    {
        int32 Run = -1; uint8 Mask = 0; bool bTurbo = false, bSpun = false;
        float Since = 0, Combo = 0, Cough = 0, Wet = 0, Was = 0, Ate = 0;
        int32 Had = 0, Streak = 0, Spill = 0; float NextSpill = 0;
        float Crunch = 0, Clamp = 0, Flock = 0, Drag = 0;
        FVector From = FVector::ZeroVector; bool bFrom = false;   // where the kart was at the last picture
        Race::FCoolerPass Coolers;
    };

    const TArray<TObjectPtr<AKart>>& All() const;
    bool Own(const AKart& K) const;
    void Send(const FEvent& E);
    void Wash(AKart& K, float Late);
    void Spawn(const FEvent& E, float Late);
    void Contact(AKart& K, int32 By, EItem What, uint16 Id, uint8 Part);
    void Land(const FEvent& E, float Late);
    void Open(const FEvent& E, float Late);
    void Gather(const FEvent& E, float Late);
    void Flush(int32 I);
    /** Close pictures of the food fight for looking at, with -RaceFood. Not in the released game. */
    void Film(const TCHAR* What, const AKart& K, FVector From);
    void Pick(AKart& K, int32 I, float Dt);
    void Bear(AKart& K, int32 I, float Dt);
    bool Fly(FShot& S, float Dt);
    bool Carry(FLob& L, float Dt);
    void Spill(AKart& K, int32 I);
    void Draw(float Dt);
    void Report();
    void Compare(float Dt);
    static uint32 Key(uint16 Id, uint8 Part) { return uint32(Id) << 8 | Part; }
    void Retire(uint16 Id, uint8 Part);
    int32 Leader(int32 Not) const;

    UStaticMeshComponent* Take(EItem Kind); void Give(UStaticMeshComponent*& C);
    UStaticMeshComponent* Part(UStaticMesh* M);
    EItem Roll(const AKart& K);
    int32 Index(const AKart& K) const;
    TArray<FBox> Boxes; TArray<FSlick> Slicks; TArray<FShot> Shots; TArray<FLob> Lobs; TArray<FHand> Hands; Race::FField Field; TMap<uint16, float> Mine; TArray<uint32> Spent; int32 SpentAt = 0;
    ARaceMode* Mode = nullptr; bool bOn = false, bTold = false; float Clock = 0; FRandomStream Dice{5}; uint16 Made = 0;
    int32 QuietSteps = 0, QuietEvents = 0;
    FTally Tally[int32(EItem::Count)]; int32 Opened = 0, Kept = 0, Eaten = 0, Turbos = 0, Washed = 0, Sent = 0, SentPeak = 0; TArray<float> SentAt;
    UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Pool;
    UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Coolers;
    UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Poles;
    UPROPERTY() TArray<TObjectPtr<UStaticMesh>> Meshes;
    UPROPERTY() TObjectPtr<UStaticMesh> Cooler;
    UPROPERTY() TObjectPtr<UStaticMesh> Pole;
    UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Bubbles;
    UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Loose;
    UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Golden;

    // -RaceEcho: a second, silent food fight that only ever hears about this one, a little late, as another player's game would. It moves its own copies of the karts.
    struct FPost { FEvent E; float At, Due; };
    bool bEcho = false; TArray<FPost> Post; float StateAt = 0; TMap<uint32, float> Odd; int32 Heards = 0, Wrong = 0; float FarShot = 0, FarTime = 0;
    UPROPERTY() TObjectPtr<ABalagan> Echo;
    UPROPERTY() TArray<TObjectPtr<AKart>> Doubles;
};
