#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "Course.h"
#include "Kart.h"
#include "Net.h"
#include "Hands.h"
#include "RacePassport.h"
#include "Festival.h"
#include "RaceMode.generated.h"

class ACameraActor; class UCameraComponent; class ARaceEnvironment; class ARaceEffects; class ABalagan; class ANaNach; class ARaceSound; class ARaceTraffic; class SRaceHud;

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
    /** Somebody has come into the race that is on and has this kart from now on. */
    void Seat(int32 KartIndex, const Race::FGridSlot& X);
    float Skill(int32 Racer) const;
    const Race::FCourse& Course() const { return Courses[Setup.Course]; }
    AKart* Player() const { return Karts.IsValidIndex(PlayerAt) ? Karts[PlayerAt].Get() : nullptr; }
    float Clock() const { return RaceClock; }
    bool Paused() const { return bPaused; }
    /** For people whose computer gets hot or loud: 30 frames a second and a lighter picture. Remembered. */
    bool Cool() const { return bCool; }
    void SetCool(bool b);
    void Pause(bool b);
    /** A beat of slow motion after a good hit. */
    void Drama(float Seconds, int32 KartIndex);
    void Sound(FName What, const FVector& P, float Volume);
    void Voice(AKart& K, const TCHAR* Kind);
    /** Menu preview of the chosen racer, course and hour. */
    void Preview(const FRaceSetup& S);
    void Restart() { if (!Net->Online()) Begin(Setup); }
    float Gap(int32 KartIndex) const;
    /** Racing with other people. Always there; Net->Online() says whether it is in use. */
    TUniquePtr<Race::FNet> Net;
    /** Whether this game decides what happens to this kart. */
    bool Mine(const AKart& K) const { return !Net || Net->Mine(K); }
    /** Tells the other games. Does nothing when racing alone. */
    void Tell(const Race::FItemEvent& E) { if (Net) Net->Tell(E); }
    void Say(const FString& Big, const FString& Small, float For, FLinearColor C = FLinearColor::White);

    TArray<Race::FCourse> Courses; Race::FSurfaceMap Surface;
    Race::FPassport Passport;
    Race::FFestival Tourney;
    FString ClubToken, ClubShare, ClubStatus, ClubRun, ClubOffice, ClubChallenge;
    int32 ClubCourse=-1, ClubRacer=0, ClubXP=0;
    bool bClubItems=false, bClubBusy=false, bClubStarted=false;
    TArray<Race::FTracePoint> ClubLine;
    void InitClub();
    void LinkClub();
    void OpenChallenge();
    void LoadChallenge(const FString& Id);
    void ClubStart();
    void ClubFinish(AKart& K);
    void ShareTime();
    bool bTestCup=false, bTestReplay=false;
    void BeginCup();
    void AdvanceCup();
    void FestivalStep(float Dt);
    void FestivalFinish(AKart& Kart);
    void Replay();
    void WatchReplay(float Dt);
    void DrawProps();
    void BuildBoards();
    void UpdateBoards();
    TArray<TWeakObjectPtr<class UProceduralMeshComponent>> Boards;
    void ClearProps();
    UPROPERTY() TArray<TObjectPtr<AActor>> Props;
    UPROPERTY() TObjectPtr<AKart> PaceKart;
    UPROPERTY() TArray<TObjectPtr<AKart>> Commuters;
    Race::FBypass Bypass;
    float Pads[2]{};   // the lips of the two jump ramps, 0 when there are none
    /** How far a jump ramp or the raised lane stands above the road here. */
    float Rise(float Along, float Side) const;
    void Climb(AKart& K, int32 I, float Dt);
    void Launch(AKart& K, int32 I, float Was);
    void DrawRamp(float Lip);
    int32 TouchMask = 0;
    bool bTouch = false, bRecordEligible = false;
    FRaceSetup Setup; TOptional<FRaceSetup> Soon;   // a race asked for before the whole city was here: it starts by itself
    /** Where on the 1920 by 1080 page the menu leaves room for the car: its middle, and its size. The page sets it. */
    FVector CarSpot = FVector(1528, 408, 1);
    EPhase Phase = EPhase::Menu; EView View = EView::Chase;
    UPROPERTY() TArray<TObjectPtr<AKart>> Karts;
    UPROPERTY() TObjectPtr<ARaceEnvironment> World3D;
    UPROPERTY() TObjectPtr<ACameraActor> Camera;
    UPROPERTY() TObjectPtr<ARaceEffects> Effects;
    UPROPERTY() TObjectPtr<ABalagan> Balagan;
    UPROPERTY() TObjectPtr<ANaNach> NaNach;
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
    /** The kart the camera follows after this player's own finish, while others are still racing. -1 for none. */
    int32 Watching = -1;
    /** The next picture starts afresh instead of gliding there. */
    bool bCut = true;
    /** A line of test results. */
    void Note(const FString& Line) const;

protected:
    void Simulate(float Dt);
    void Physics(float Dt);
    void Think(AKart& K, float Dt);
    void Fence(AKart& K);
    void Contacts(float Dt);
    void Standings();
    void Film(float Dt);
    void Showroom(const AKart& K);
    void ReadPad(float Dt);
    void Play(const FString& File);
    void Harness(float Dt);
#if WITH_EDITOR
    bool Reel(); bool RidePictures();
    float ReelFrom=0;
    int32 ReelCamera=0;
    void FilmReel(AKart& K, float Dt);
#endif
    bool Turn(float Dt);
    void Marks(AKart& K, float Dt);
    void ShowCourse();
    void Swing(AKart& K, float Dt);
    void Views();
    void Tour();
    void Stage();
    void Home(AKart& K);
    void Watch();
    FVector Ground(const FVector& P, FVector* Normal = nullptr) const;
    void Quality(int32 To);
    void Pace();
    void Rest();
    int32 Tier = 0; float Heavy = 0; bool bFixedTier = false, bCool = false;
    float Pile = 0; Race::FHands Hands; bool bPaused = false, bStaged = false;
    FVector CamAt = FVector::ZeroVector; FRotator CamTo = FRotator::ZeroRotator; float CamFov = 80;
    float Slow = 0; int32 SlowAt = -1, Counted = 9; TMap<const AKart*, TStaticArray<FVector, 4>> Rubber; float Menu = 0;

    // Test harness.
    bool bAuto = false, bViews = false, bTour = false; int32 TourAt = 0; double TourSince = 0; FString Folder; TArray<TPair<FString, FTransform>> Shots; int32 Shot = 0, Wait = 0;
    int32 Across = 0; float Tuck = 0;
    TArray<float> Passed, Crossed; float NextShot = 0, ShotGap = 0, Report = 0, Fall = 0; TArray<float> FrameMs, GpuMs; double Scale = 0; double Began = 0; int32 Loops = 0, Soft = 0;
};
