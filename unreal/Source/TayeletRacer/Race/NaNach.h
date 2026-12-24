#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Styling/SlateBrush.h"
#include "Net.h"
#include "NaNach.generated.h"

class ARaceMode; class AKart; class UInstancedStaticMeshComponent; class UStaticMeshComponent; class UAudioComponent; class UMaterialInstanceDynamic; class USoundAttenuation; class UTexture2D; class SNaNach;

/** Na Nach Nachma Nachman Me'uman: the van, the dancers, the notes on the course and the station on the kart's radio. */
UCLASS()
class TAYELETRACER_API ANaNach : public AActor
{
    GENERATED_BODY()
public:
    bool Talking() const;   // words are across the top of the screen
    ANaNach();
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Why) override;
    /** A race begins on the chosen course, or the menu is showing (bRace false). */
    void Set(ARaceMode* InMode, bool bRace);
    /** Every frame of a race, from the grid to the results. */
    void Step(float Dt);
    /** The next station on the player's radio. */
    void Radio();
    /** News from another player's game: an event of kind Other. Late is how long ago it happened, in seconds. */
    void Heard(const Race::FItemEvent& E, float Late);
    /** Seconds left of a kart going full Na Nach. */
    float Full(int32 KartIndex) const { return Left.IsValidIndex(KartIndex) ? Left[KartIndex] : 0.f; }
private:
    friend class SNaNach;
    enum ETold : uint8 { Began, Thrown, Landed };
    struct FNote { float Along = 0, Side = 0; int8 Word = -1; bool bGone = false; };
    struct FPaper { FVector P, V; FRotator Q, Spin; float Age = 0, Life = 1, Size = .3f; FName Print; FLinearColor Tint = FLinearColor::White; int32 To = -1; FVector From = FVector::ZeroVector; int32 By = -1; };
    struct FVan { FVector P; FRotator Q; float Along = 0; int32 Side = 1; bool bPlaying = false, bThrew = false; };
    bool bBalaganOn() const;
    void Dress();
    void Vans(float Dt);
    void Notes(float Dt);
    void Riders(float Dt);
    void Lift(AKart& K, const FVector& Up);
    void Papers(float Dt);
    void Sayings(float Dt);
    void Go(int32 I, float Late);
    void Tune(FName What);
    void Throw(int32 By, int32 To, const FVector& From, float Late);
    void Stick(int32 I);
    void Flyers(const FVector& P, const FVector& V, int32 Count);
    void Caption(const FString& Small, const FString& Big, float For);
    void Print(UInstancedStaticMeshComponent* C, int32 I, FName Name, const FTransform& T, const FLinearColor& Tint = FLinearColor::White, float Glow = 0);
    void Spray(FName Name, const FVector& P, const FVector& Out, float Width);
    FName Station() const;
    /** The words the crowd sings just now, when the song is on in the player's own kart. */
    const TCHAR* Singing() const;
    float Beat() const { return float((FPlatformTime::Seconds() - SongAt) * 140. / 60.); }

    UPROPERTY() TObjectPtr<ARaceMode> Mode;
    UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Paint;      // what stays where it was stuck
    UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Paper;      // what flies, turns or rides on a kart
    UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Tokens;
    UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> VanMesh;
    UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Posts;
    UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Stop;
    UPROPERTY() TArray<TObjectPtr<UInstancedStaticMeshComponent>> Crowd;   // one for each dance
    UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Hoppers;    // the two who jump onto a kart
    UPROPERTY() TArray<TObjectPtr<UAudioComponent>> Speakers;         // one for each van, and one for somebody else's kart
    UPROPERTY() TArray<TObjectPtr<UMaterialInstanceDynamic>> Steps;   // the dances' materials, then the hoppers'
    UPROPERTY() TObjectPtr<USoundAttenuation> Loud;
    UPROPERTY() TObjectPtr<UTexture2D> Sheet;
    TMap<FName, FVector4f> Rects; TSharedPtr<class FJsonObject> Layout;
    TArray<FVan> Parked; TArray<FNote> Spots; TArray<FPaper> Flying; TArray<float> Left, Worn;
    FVector TalkAt = FVector::ZeroVector; float Talk = -1, Span = -1; int32 Sentence = 0; bool bRacing = false, bTalked = false, bBridge = false, bDespair = false, bHome = false, bSimcha = false, bHint = false; TMap<USceneComponent*, FVector> Rest;
    uint8 Have = 0; float LastFor = 0, Dip = 0, DipFrom = 0, DipTo = 0; int32 Dial = 0, Theirs = -1; FName Playing; double SongAt = 0, VanAt = 0;
    FRandomStream Dice{613};
    // What the screen shows.
    TSharedPtr<SNaNach> Screen; float Label = 0, Said = 0, SaidFor = 1, Face = 0, Pop[5] = {}, Bang = 0; FString Small, Big;
};
