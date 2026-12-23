#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "Course.h"
#include "Kart.h"
#include "RaceMode.generated.h"

class ACameraActor; class UCameraComponent; class ARaceEnvironment; class ARaceEffects; class ABalagan; class ARaceSound; class ARaceTraffic; class SRaceHud;

UENUM() enum class EPhase : uint8 { Menu, Grid, Count, Race, Done };
UENUM() enum class EView : uint8 { Chase, Far, Seat, Orbit };

struct FRaceSetup { int32 Course = 0; int32 Racer = 0; bool bBalagan = true; int32 Field = 8; int32 Level = 1; bool bSunset = false; };

UCLASS()
class TAYELETRACER_API ARaceMode : public AGameModeBase
{
    GENERATED_BODY()
public:
    ARaceMode();
    virtual void StartPlay() override;
    virtual void Tick(float Dt) override;

    void Begin(const FRaceSetup& S);
    void ToMenu();
    void Recover(AKart& K, const TCHAR* Why);
    const Race::FCourse& Course() const { return Courses[Setup.Course]; }
    AKart* Player() const { return Karts.IsValidIndex(PlayerAt) ? Karts[PlayerAt].Get() : nullptr; }
    float Clock() const { return RaceClock; }
    bool Paused() const { return bPaused; }
    void Pause(bool b);
    /** A beat of slow motion after a good hit. */
    void Drama(float Seconds, int32 KartIndex);
    void Sound(FName What, const FVector& P, float Volume);
    void Voice(AKart& K, const TCHAR* Kind);
    /** Menu preview of the chosen racer, course and hour. */
    void Preview(const FRaceSetup& S);
    void Restart() { Begin(Setup); }
    float Gap(int32 KartIndex) const;
    void Say(const FString& Big, const FString& Small, float For, FLinearColor C = FLinearColor::White);

    TArray<Race::FCourse> Courses; Race::FSurfaceMap Surface;
    FRaceSetup Setup;
    EPhase Phase = EPhase::Menu; EView View = EView::Chase;
    UPROPERTY() TArray<TObjectPtr<AKart>> Karts;
    UPROPERTY() TObjectPtr<ARaceEnvironment> World3D;
    UPROPERTY() TObjectPtr<ACameraActor> Camera;
    UPROPERTY() TObjectPtr<ARaceEffects> Effects;
    UPROPERTY() TObjectPtr<ABalagan> Balagan;
    UPROPERTY() TObjectPtr<ARaceSound> Audio;
    UPROPERTY() TObjectPtr<ARaceTraffic> Traffic;
    TSharedPtr<SRaceHud> Hud;
    bool bTall = false;   // framing the upright picture card
    FString Album;   // where the picture card is saved, when not the Pictures folder
    virtual void EndPlay(const EEndPlayReason::Type Why) override;
    int32 PlayerAt = 0, Gates = 8;
    float RaceClock = 0, PhaseTime = 0, Shake = 0;
    FString CallBig, CallSmall; float CallLeft = 0; FLinearColor CallColor;
    TArray<int32> Order;

protected:
    void Simulate(float Dt);
    void Physics(float Dt);
    void Think(AKart& K, float Dt);
    void Fence(AKart& K);
    void Contacts(float Dt);
    void Standings();
    void Film(float Dt);
    void ReadPad(float Dt);
    void Play(const FString& File);
    void Harness(float Dt);
    void Marks(AKart& K, float Dt);
    void ShowCourse();
    void Swing(AKart& K, float Dt);
    void Views();
    void Tour();
    void Stage();
    FVector Ground(const FVector& P, FVector* Normal = nullptr) const;
    void Quality(int32 To);
    void Pace();
    void Note(const FString& Line) const;
    int32 Tier = 0; float Heavy = 0; bool bFixedTier = false;
    float Pile = 0, KeySteer = 0; bool bPaused = false, bStaged = false;
    FVector CamAt = FVector::ZeroVector; FRotator CamTo = FRotator::ZeroRotator; float CamFov = 80; bool bCut = true;
    float Slow = 0; int32 SlowAt = -1, Counted = 9; TMap<const AKart*, TStaticArray<FVector, 4>> Rubber; float Menu = 0;

    // Test harness.
    bool bAuto = false, bViews = false, bTour = false; int32 TourAt = 0; double TourSince = 0; FString Folder; TArray<TPair<FString, FTransform>> Shots; int32 Shot = 0, Wait = 0;
    int32 Across = 0; float Tuck = 0;
    TArray<float> Passed; float NextShot = 0, ShotGap = 0, Report = 0, Fall = 0; TArray<float> FrameMs, GpuMs; double Scale = 0; double Began = 0; int32 Loops = 0, Soft = 0;
};
