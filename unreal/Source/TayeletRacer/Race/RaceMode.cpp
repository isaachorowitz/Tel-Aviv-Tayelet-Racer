#include "RaceMode.h"
#include "Touch.h"
#include "Page.h"
#include "Uman.h"
#include "CityWorld.h"
#include "RenderTimer.h"
#include "RenderCore.h"
#include "AudioMixerBlueprintLibrary.h"
#include "RaceEnvironment.h"
#include "Balagan.h"
#include "Cabinet.h"
#include "Counter.h"
#include "Effects.h"
#include "NaNach.h"
#include "RaceHud.h"
#include "RaceSound.h"
#include "Traffic.h"
#include "EngineUtils.h"
#include "Engine/GameViewportClient.h"
#include "Widgets/SWeakWidget.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/SpectatorPawn.h"
#include "HAL/FileManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "UnrealClient.h"
#include "DynamicResolutionState.h"
#include "Scalability.h"
#include "Engine/Engine.h"
#include "HAL/IConsoleManager.h"
#if PLATFORM_MAC
#include "Mac/MacSystemIncludes.h"
// macOS slows an app it thinks is idle. A race is not idle.
static void StayAwake(bool bOn)
{
    static id Token = nil;
    if (bOn && !Token) Token = [[[NSProcessInfo processInfo] beginActivityWithOptions:(NSActivityUserInitiated | NSActivityLatencyCritical) reason:@"Racing"] retain];
    if (!bOn && Token) { [[NSProcessInfo processInfo] endActivity:Token]; [Token release]; Token = nil; }
}
#else
static void StayAwake(bool) {}
#endif
#include "RHI.h"

using namespace Race;
static constexpr ECollisionChannel TrackChannel = ECC_GameTraceChannel1;

ARaceMode::ARaceMode()
{
    PrimaryActorTick.bCanEverTick = true; PrimaryActorTick.bTickEvenWhenPaused = true;
    DefaultPawnClass = nullptr; Net = MakeUnique<FNet>(*this);
}
void ARaceMode::StartPlay()
{
    Super::StartPlay(); Passport.Load(); StayAwake(true); GAreScreenMessagesEnabled = false;
    if (!LoadCourses(Courses, Surface)) UE_LOG(LogTemp, Error, TEXT("RACE courses or surface data missing"));
    auto* W = GetWorld();
    World3D = W->SpawnActor<ARaceEnvironment>(); Effects = W->SpawnActor<ARaceEffects>(); Balagan = W->SpawnActor<ABalagan>(); Audio = W->SpawnActor<ARaceSound>(); NaNach = W->SpawnActor<ANaNach>(); Traffic = W->SpawnActor<ARaceTraffic>(); Traffic->Load();
    Camera = W->SpawnActor<ACameraActor>(); Camera->GetCameraComponent()->bConstrainAspectRatio = false; Camera->GetCameraComponent()->PostProcessBlendWeight = 0;
    if (auto* P = W->GetFirstPlayerController()) { P->SetViewTarget(Camera); P->bShowMouseCursor = true; P->SetInputMode(FInputModeGameAndUI().SetHideCursorDuringCapture(false)); }
    // Nobody drives with the mouse, so a click never takes hold of it. The input mode above asks for that, and the browser would then lock and hide the pointer, on the menus too.
    if (auto* V = W->GetGameViewport()) { V->SetMouseCaptureMode(EMouseCaptureMode::NoCapture); V->SetMouseLockMode(EMouseLockMode::DoNotLock); }
    Page::Azerty();   // the browser needs a moment to answer, so it is asked before anybody looks
    if (W->GetGameViewport() && !FParse::Param(FCommandLine::Get(), TEXT("RaceNoHud"))) { SAssignNew(Hud, SRaceHud).Mode(this); W->GetGameViewport()->AddViewportWidgetContent(SNew(SWeakWidget).PossiblyNullContent(Hud), 10); }
    const TCHAR* Line = FCommandLine::Get(); FString Name;
    FParse::Value(Line, TEXT("RaceOut="), Folder); if (Folder.IsEmpty()) Folder = FPaths::ProjectSavedDir() / TEXT("Race");
    bAuto = FParse::Value(Line, TEXT("RaceAuto="), Name); bViews = FParse::Value(Line, TEXT("RaceViews="), Name);
    FParse::Value(Line, TEXT("RaceShotGap="), ShotGap); FParse::Value(Line, TEXT("RaceLoops="), Loops);
    FRaceSetup S; S.bSunset = FParse::Param(Line, TEXT("RaceSunset")); FParse::Value(Line, TEXT("RaceField="), S.Field); FParse::Value(Line, TEXT("RaceRacer="), S.Racer); S.bBalagan = !FParse::Param(Line, TEXT("RacePure")); FParse::Value(Line, TEXT("RaceLevel="), S.Level);
    if (S.Racer<0 || S.Racer>=Racers().Num()) S.Racer=0;
    bTour = FParse::Param(Line, TEXT("RaceTour")); if (bTour && !FParse::Param(Line, TEXT("RacePictures"))) Album = Folder;
    if (bViews) if (auto* D = IConsoleManager::Get().FindConsoleVariable(TEXT("r.DynamicRes.OperationMode"))) D->Set(0, ECVF_SetByCommandline);
    // Keeps the whole mix of a silent run (use with -NonRealtimeAudio) as a sound file next to the pictures.
    if (FParse::Param(Line, TEXT("RaceTape"))) UAudioMixerBlueprintLibrary::StartRecordingOutput(this, 300.f);
    FString To; const bool bTest = bAuto || bViews || FParse::Param(Line, TEXT("RaceWatch")) || FParse::Param(Line, TEXT("NoCount")) || FCString::Stristr(Line, TEXT("RaceDrive=")), bLocal = FParse::Value(Line, TEXT("CountTo="), To);
    Counter::Start(bLocal || (!bTest && !WITH_EDITOR), bLocal ? To : FString(TEXT("https://tayelet.ziplyne.agency/api/beat")));
    bFixedTier = FParse::Value(Line, TEXT("RaceTier="), Tier); if (!bFixedTier) { FString Was; if (FFileHelper::LoadFileToString(Was, *(FPaths::ProjectSavedDir() / TEXT("quality.txt")))) Tier = FCString::Atoi(*Was); }
    bCool = FParse::Param(Line, TEXT("RaceCool")) || (!bFixedTier && FPaths::FileExists(FPaths::ProjectSavedDir() / TEXT("cool.txt"))); Quality(Tier);
    // -RaceDrive=<course> goes straight to the start with a person, or whoever sends the keys, at the wheel.
    const bool bDrive = !bAuto && !bViews && FParse::Value(Line, TEXT("RaceDrive="), Name);
    if (bAuto || bViews || bDrive)
    {
        for (int32 I = 0; I < Courses.Num(); ++I) if (Courses[I].Id == Name) S.Course = I;
#if WITH_EDITOR
        if (bAuto && FParse::Param(Line,TEXT("RaceTestCup"))) {
            Passport={}; Setup=S; bTestCup=true;
            BeginCup(); return;
        }
#endif
        if (FString Room; bTour || FParse::Value(Line, TEXT("RaceRoom="), Room)) { Setup = S; ToMenu(); } else Begin(S);
    }
    else { ToMenu(); InitClub(); }
}
void ARaceMode::EndPlay(const EEndPlayReason::Type Why)
{
    if (FParse::Param(FCommandLine::Get(), TEXT("RaceTape"))) UAudioMixerBlueprintLibrary::StopRecordingOutputToAnyPath(this, EAudioRecordingExportType::WavFile, TEXT("mix"), Folder);
    if (Hud) { Hud->Forget(); if (auto* V = GetWorld()->GetGameViewport()) V->RemoveAllViewportWidgets(); Hud.Reset(); }
    StayAwake(false); Super::EndPlay(Why);
}
void ARaceMode::Note(const FString& Line) const
{
    // Test results go to a file too, because the released game keeps no log.
    UE_LOG(LogTemp, Display, TEXT("%s"), *Line); if (bAuto || bTour) FFileHelper::SaveStringToFile(Line + TEXT("\n"), *(Folder / TEXT("result.txt")), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM, &IFileManager::Get(), FILEWRITE_Append);
}
void ARaceMode::Quality(int32 To)
{
    // 0 is the full picture. A smaller graphics chip gets lighter light, shadows and effects, and a smaller output.
    Tier = FMath::Clamp(To, 0, 2); const int32 Look = FMath::Max(Tier, int32(bCool)); if (Look || Across) { Scalability::FQualityLevels Q; Q.SetFromSingleQualityLevel(3 - Look); Q.ResolutionQuality = 0; Q.TextureQuality = Q.ViewDistanceQuality = 3; Scalability::SetQualityLevels(Q); }
#if PLATFORM_WASM
    // A browser cannot time the graphics chip, so there is no dynamic resolution: each step down draws fewer pixels instead.
    if (auto* V = IConsoleManager::Get().FindConsoleVariable(TEXT("r.ScreenPercentage"))) V->Set(Look == 0 ? 100.f : Look == 1 ? 78.f : 60.f, ECVF_SetByCode);
    // Fewer pixels do not help a slow processor, so the lighter settings also draw less in the distance.
    if (auto* V = IConsoleManager::Get().FindConsoleVariable(TEXT("r.ViewDistanceScale"))) V->Set(Look == 0 ? .6f : Look == 1 ? .48f : .36f, ECVF_SetByCode);
#else
    if (auto* V = IConsoleManager::Get().FindConsoleVariable(TEXT("r.DynamicRes.MinScreenPercentage"))) V->Set(Look ? 42.f : 48.f, ECVF_SetByCode);
    // Keep distant streets from consuming the low tier's draw budget.
    if (auto* V = IConsoleManager::Get().FindConsoleVariable(TEXT("r.ViewDistanceScale")))
    {
        static const float Full = V->GetFloat();
        V->Set(Full * (Look == 2 ? .60f : Look == 1 ? .82f : 1.f), ECVF_SetByCode);
    }
#endif
    Across = 0; Heavy = 0; Note(FString::Printf(TEXT("RACE_TIER %d"), Tier));
}
void ARaceMode::SetCool(bool b)
{
    const FString File = FPaths::ProjectSavedDir() / TEXT("cool.txt"); if (b) FFileHelper::SaveStringToFile(TEXT("1"), *File); else IFileManager::Get().Delete(*File);
    const bool bWas = bCool; bCool = b; if (bWas && !b) Across = 1; Quality(Tier);   // coming back from Cool restores the full picture
}
void ARaceMode::Rest()
{
    // More frames than this only make the computer hot: a fast screen would take 120 and more, and nothing is being driven in the menu, a pause or the results.
    float Fps = bCool ? 30.f : 60.f;
#if PLATFORM_WASM
    if (World3D->Whole() && (Phase == EPhase::Menu || bPaused || bStaged || (Phase == EPhase::Done && PhaseTime > 2.35f))) Fps = 30;
    static float Asked = -1; static const bool bAsked = FParse::Value(FCommandLine::Get(), TEXT("RaceFps="), Asked); if (bAsked) Fps = Asked;
#endif
    static float Was = -1; if (Fps != Was) if (auto* V = IConsoleManager::Get().FindConsoleVariable(TEXT("t.MaxFPS"))) { Was = Fps; V->Set(Fps, ECVF_SetByCode); }
}
void ARaceMode::Pace()
{
    // Dynamic resolution takes the first load. When the game still runs well under its limit (42 of 60) for several seconds of racing, it steps down once and remembers.
    if (bFixedTier || bAuto || Phase != EPhase::Race || bPaused || Slow > 0 || RaceClock < 4 || Tier > 1) { return; }
    const float D = FMath::Min(float(FApp::GetDeltaTime()), .1f); Heavy = FMath::Max(0.f, Heavy + (D > (bCool ? 1 / 22.f : 1 / 42.f) ? D : -D));
    if (Heavy > 4) { Quality(Tier + 1); FFileHelper::SaveStringToFile(FString::FromInt(Tier), *(FPaths::ProjectSavedDir() / TEXT("quality.txt"))); }
}
void ARaceMode::ToMenu() { if (Net->Online()) Net->Leave(); Preview(Setup); }
void ARaceMode::Preview(const FRaceSetup& S)
{
    ClearProps(); Tourney.Round=-1;
    Soon.Reset();
    for (auto& K : Karts) if (K) K->Destroy();
    Karts.Reset(); Order.Reset(); Rubber.Reset(); Setup = S; bStaged = false; if (Phase != EPhase::Menu) PhaseTime = 0; Phase = EPhase::Menu; bPaused = false; View = EView::Chase; bCut = true; Watching = -1; World3D->Set(S.bSunset); Slow = 0; UGameplayStatics::SetGlobalTimeDilation(this, 1);
    ShowCourse(); Balagan->Set(this, false); NaNach->Set(this, false); Effects->Clear();
    auto* K = GetWorld()->SpawnActor<AKart>(); Karts.Add(K); K->Dress(S.Racer, 1); K->SetStyle(Passport.Paint,Passport.Outfit,Passport.Plate); K->bPlayer = true; PlayerAt = 0; Order.Add(0);
    const FSpot X = Course().At(Menu > 0 ? Menu : 1700.f); K->Sim.Place(Ground(X.P), FMath::Atan2(X.Dir.Y, X.Dir.X)); K->Along = 1700; K->Show(1, .016f);
    Audio->Set(this); Audio->Music(TEXT("Music_Menu"));
}
void ARaceMode::Stage()
{
    // The results behind the table: the player on open ground by the sea, whoever else made the first three behind them.
    bStaged = bCut = true; Watching = -1; AKart* Me = Player(); const float At = Menu > 0 ? Menu : 1700.f; 
    auto Put = [&](AKart& K, float A, float Off) { const FSpot X = Course().At(A); K.Sim.Place(Ground(X.P + X.Right * Off), FMath::Atan2(X.Dir.Y, X.Dir.X)); K.Along = A; K.Ghost = 0; K.Splat = 0; K.Dirty = 0; Rubber.Remove(&K); };
    Put(*Me, At, 0); Me->Mood(Me->Rank <= 3 ? 1 : Me->Rank > 5 ? 2 : 0); if (Setup.bBalagan && Me->Rank > 5) Me->Dirty = 9999;
    // The winner, or the runner up, celebrates in the open space on the sea side. Everyone else is off the picture.
    for (int32 I = 0, N = 0; I < Order.Num(); ++I) if (auto& K = *Karts[Order[I]]; &K != Me) { if (N++ == 0 && K.bDone) { Put(K, At - 4.6f, -2.9f); K.Mood(1); } else Put(K, FMath::Min(At + 60.f + N * 5.f, Course().Length - 5.f), 0); }
    const FSpot X = Course().At(At); for (float D : {-2.6f, 2.6f}) Effects->Bits(EBit::Confetti, X.P + X.Right * D + X.Dir * .8 + FVector(0, 0, 3.2), FVector::ZeroVector, 110, 4.5f);
}
void ARaceMode::ShowCourse()
{
    Uman::Show(*World3D, Course().Id == TEXT("uman"));
    CityWorld::Show(*World3D,Course());
    const FName Mine(*(TEXT("Only_") + Course().Id)); Traffic->Show(Course().Id == TEXT("boardwalk"));
    for (TActorIterator<AActor> A(GetWorld()); A; ++A) for (const FName& T : A->Tags) if (T.ToString().StartsWith(TEXT("Only_"))) { A->SetActorHiddenInGame(T != Mine); break; }
}
void ARaceMode::Drama(float Seconds, int32 At) { if ((bAuto && Loops < 0) || Net->Online()) return; Slow = Seconds; SlowAt = At; UGameplayStatics::SetGlobalTimeDilation(this, .32f); }
void ARaceMode::Sound(FName What, const FVector& P, float Volume) { Audio->Play(What, P, Volume, FMath::FRandRange(.94f, 1.07f)); }
void ARaceMode::Voice(AKart& K, const TCHAR* Kind) { Audio->Voice(K, Kind); }
float ARaceMode::Gap(int32 I) const
{
    // Seconds since the first kart went past this point.
    if (!Karts.IsValidIndex(I) || !Order.Num()) return 0; const AKart &K = *Karts[I], &L = *Karts[Order[0]]; if (K.bDone) return K.Finish - L.Finish;
    const int32 At = int32(K.Along / 4.f); return Passed.IsValidIndex(At) && Passed[At] >= 0 ? FMath::Max(0.f, RaceClock - Passed[At]) : 0.f;
}
float ARaceMode::Skill(int32 Racer) const { return Racers()[Racer].Skill * (Setup.Level == 0 ? .86f : Setup.Level == 1 ? .945f : 1.f); }
void ARaceMode::Seat(int32 I, const FGridSlot& X)
{
    if (!Karts.IsValidIndex(I) || I == PlayerAt) return; AKart& K = *Karts[I]; K.Who = X.Seat; K.Handle = X.Name;
    if (K.Racer != X.Racer) { K.Dress(X.Racer, I + 1); K.Skill = K.Keen = Skill(X.Racer); K.Show(1, .016f); }
    K.SetStyle(X.Style%4,(X.Style/4)%4,X.Style/16);
    if (Hud && Phase <= EPhase::Race) Hud->Joined(K);
}
void ARaceMode::Begin(const FRaceSetup& S)
{
    // In the browser the second half of the city may still be on its way. With other people the clock is running already, so there the game stands still for it.
    if (!World3D->Ready()) { if (Net->Online()) World3D->Finish(); else { Soon = S; return; } }
    Soon.Reset();
    for (auto& K : Karts) if (K) K->Destroy();
    ClearProps(); Tourney.Reset(); ClubStatus.Reset(); ClubRun.Reset(); ClubShare.Reset(); bClubStarted=false;
    Karts.Reset(); Setup = S; Setup.Field = FMath::Clamp(S.Field, 1, MaxSeats); World3D->Set(S.bSunset);
    const FCourse& C = Course(); PlayerAt = Setup.Field - 1;
    if (Setup.Field > 4) PlayerAt = Setup.Field - 3;       // start in the pack, with someone to pass and someone to hold off
    // With other people the room has drawn up the grid.
    const TArray<FGridSlot>* Grid = Net->State() == EOnline::Racing ? &Net->Grid() : nullptr;
    if (Grid) { Setup.Field = Grid->Num(); PlayerAt = FMath::Max(0, Grid->IndexOfByPredicate([this](const FGridSlot& X) { return X.Seat == Net->Room().You; })); }
    Passed.Init(-1.f, int32(C.Length / 4.f) + 2); Crossed.Init(-1.f, Setup.Field);
    // -RaceFrom=<metres> puts the grid further along, for short tests.
    // One racer more than there are places, so somebody else stays home each time.
    TArray<int32> Others; for (int32 R = 0; R < Racers().Num(); ++R)
        if (FCString::Strcmp(Racers()[R].Id,Racers()[S.Racer].Id)!=0) Others.Add(R);
    if (!bAuto && Tourney.Round<0) for (int32 J=Others.Num()-1; J>0; --J) Others.Swap(J,FMath::RandRange(0,J));
#if WITH_EDITOR
    // For a film: -RaceCabinet puts the politicians in the race together.
    if (bAuto && FParse::Param(FCommandLine::Get(), TEXT("RaceCabinet"))) Others.StableSort([](int32 A, int32 B) { return Cabinet::Has(A) && !Cabinet::Has(B); });
#endif
    int32 Next = 0; float From = 0; FParse::Value(FCommandLine::Get(), TEXT("RaceFrom="), From);
#if WITH_EDITOR
    if (ReelFrom>0) From=ReelFrom;
#endif
    for (int32 I = 0; I < Setup.Field; ++I)
    {
        auto* K = GetWorld()->SpawnActor<AKart>(); Karts.Add(K);
        if (Grid) { const FGridSlot& X = (*Grid)[I]; K->Dress(X.Racer, I + 1); K->Who = X.Seat; K->Handle = X.Name; K->bPlayer = I == PlayerAt; }
        else if (I == PlayerAt) { K->Dress(S.Racer, 1); K->bPlayer = true; }
        else K->Dress(Others[Next++], I + 2);
        if (Grid) { const int32 Style = (*Grid)[I].Style; K->SetStyle(Style%4,(Style/4)%4,Style/16); }
        else if (K->bPlayer) K->SetStyle(Passport.Paint,Passport.Outfit,Passport.Plate);
        const float At = 8.f + From + (Setup.Field - 1 - I) * 3.1f, Side = I & 1 ? 1.35f : -1.35f;
        const FSpot X = C.At(At); FVector P = X.P + X.Right * Side; P = Ground(P);
        K->Sim.Place(P, FMath::Atan2(X.Dir.Y, X.Dir.X)); K->RouteLength=C.Length; K->Along = K->Best = At; K->Side = Side; K->Phase = I * 1.7f;
        K->Skill = Skill(K->Racer);
        K->Sim.T.Assist = K->bPlayer ? .55f : .75f; K->Show(1, .016f);
    }
    bRecordEligible = (!bAuto || bTestCup) && !bViews && !Net->Online() && From==0; bStaged = false; Phase = EPhase::Grid; PhaseTime = RaceClock = Pile = 0; Hands = {}; bPaused = false; bCut = true; Watching = -1; View = EView::Chase; Fall = 0; FrameMs.Reset(); GpuMs.Reset(); Scale = 0;
    Standings(); ShowCourse(); Effects->Clear(); DrawProps(); if (!Grid && !bAuto && !FParse::Value(FCommandLine::Get(), TEXT("RaceSeed="), Balagan->Seed)) Balagan->Seed = FMath::RandRange(1, 1 << 20); Balagan->Set(this, Setup.bBalagan); NaNach->Set(this, true); Rubber.Reset(); Slow = 0; Counted = 9; UGameplayStatics::SetGlobalTimeDilation(this, 1);
    Audio->Set(this); Audio->Music(Setup.bBalagan ? TEXT("Music_Balagan") : TEXT("Music_Pure"));
    UE_LOG(LogTemp, Display, TEXT("RACE_BEGIN %s field=%d length=%.0f"), *C.Id, Setup.Field, C.Length);
}
void ARaceMode::Say(const FString& Big, const FString& Small, float For, FLinearColor C) { CallBig = Big; CallSmall = Small; CallLeft = For; CallColor = C; }
void ARaceMode::Pause(bool b) { if (Phase == EPhase::Race || Phase == EPhase::Count || Phase == EPhase::Grid) { bPaused = b; UGameplayStatics::SetGlobalTimeDilation(this, b || Slow <= 0 ? 1.f : .32f); } }

FVector ARaceMode::Ground(const FVector& P, FVector* N) const
{
    FHitResult H; FCollisionQueryParams Q(TEXT("Ground"), true);
    if (GetWorld()->LineTraceSingleByObjectType(H, (P + FVector(0, 0, 1.6)) * 100., (P - FVector(0, 0, 4)) * 100., FCollisionObjectQueryParams(TrackChannel), Q)) { if (N) *N = H.ImpactNormal; return H.ImpactPoint / 100.; }
    if (N) *N = FVector::UpVector; return P;
}
void ARaceMode::Recover(AKart& K, const TCHAR* Why)
{
    const FCourse& C = Course(); float Back = FMath::Max(K.Along - 1.f, 4.f);
    for (float Lip : Pads) if (Lip > 0 && Back > Lip - FRamp::Long - 2 && Back < Lip + 1) Back = Lip - FRamp::Long - 8;   // in front of a ramp, never inside one
    const FSpot X = C.At(Back);
    float Closest = 99; for (const auto& O : Karts) if (O != &K) Closest = FMath::Min(Closest, float(FVector::Dist(O->Sim.Pose.P, K.Sim.Pose.P)));
    const FVector Nose = K.Sim.Pose.Q.GetForwardVector(); const FSpot Now = C.At(K.Along);
    UE_LOG(LogTemp, Display, TEXT("RACE_RECOVER %s at %.0f: %s (side %.1f of %.1f, nose %.0f deg, nearest kart %.1f m, hand %d, spin %.1f)"), Racers()[K.Racer].Id, K.Along, Why, K.Side, Now.Half, FMath::RadiansToDegrees(FMath::Atan2(FVector::DotProduct(Nose, Now.Right), FVector::DotProduct(Nose, Now.Dir))), Closest, int32(K.Input.Hand), K.Sim.SpinOut);
    // Pick the emptiest side so that nobody is dropped onto another kart.
    float Side = 0, Far = -1;
    for (float T : {0.f, -1.8f, 1.8f}) { if (Bypass.Inside(Back, T)) continue; float Near = 99; for (const auto& O : Karts) if (O != &K) Near = FMath::Min(Near, float(FVector::Dist(O->Sim.Pose.P, X.P + X.Right * T))); if (Near > Far + .5f) { Far = Near; Side = T; } }
    K.Sim.Place(Ground(X.P + X.Right * Side), FMath::Atan2(X.Dir.Y, X.Dir.X)); K.Sim.V = X.Dir * 5.;
    Tourney.Drivers[Karts.IndexOfByKey(&K)].bLane=false;
    K.Stuck = K.Wrong = K.Off = K.Idle = 0; K.Gained = K.Along; K.Ghost = 2.2f; ++K.Resets;
    if (K.bPlayer) bCut = true;
}
void ARaceMode::Physics(float Dt)
{
    const FCourse& C = Course(); auto* W = GetWorld(); static const FCollisionQueryParams Q(TEXT("Kart"), true); const FCollisionObjectQueryParams Obj(TrackChannel);
    for (int32 At = 0; At < Karts.Num(); ++At)
    {
        AKart& K = *Karts[At]; auto& S = K.Sim; FContact Hit[4]; Climb(K, At, Dt);
        const auto& Ramps = Tourney.Drivers[At]; const FSpot Here = C.At(K.Along);
        auto Over = [&](float Along) { float H = Ramps.bLane ? Bypass.Height(Along) : 0; for (int32 J = 0; J < 2; ++J) if (Ramps.bPad[J]) H = FMath::Max(H, FRamp::Height(Along - Pads[J])); return H; };
        for (int32 I = 0; I < 4; ++I)
        {
            const FVector M = S.Pose.P + S.Pose.Q.RotateVector(S.Mount(I) + FVector(0, 0, .10)), Up = S.Pose.Q.GetUpVector();
            FHitResult H;
            if (Setup.Course < 4 && W->LineTraceSingleByObjectType(H, (M + Up * .32) * 100., (M - Up * .85) * 100., Obj, Q) && !H.bStartPenetrating)
            { Hit[I].bHit = true; Hit[I].Point = H.ImpactPoint / 100.; Hit[I].Normal = H.ImpactNormal; if (Hit[I].Normal.Z < 0) Hit[I].Normal *= -1; if (Hit[I].Normal.Z < .5) { Hit[I].Normal = FVector::UpVector; } }
            else
            {
                const FSpot X = C.At(K.Along); const FVector Up2 = FVector::CrossProduct(X.Dir, X.Right).GetSafeNormal() * (FVector::CrossProduct(X.Dir, X.Right).Z < 0 ? -1. : 1.);
                const FVector G = M - Up2 * FVector::DotProduct(M - X.P, Up2); const double Down = FVector::DotProduct(M - G, Up) - Over(K.Along + float(FVector::DotProduct(M - X.P, X.Dir)));
                if (Down < .85 && Down > -.6) { Hit[I].bHit = true; Hit[I].Point = G; Hit[I].Normal = Up2; if (Setup.Course < 4) ++Soft; }
            }
            if (Hit[I].bHit)
            {
                // A ramp is road that stands higher and leans back, so the wheels climb it like any hill.
                const float Along = K.Along + float(FVector::DotProduct(M - Here.P, Here.Dir)), Up1 = Over(Along);
                if (Up1 > 0) { Hit[I].Point.Z += Up1; Hit[I].Normal = (Hit[I].Normal - Here.Dir * ((Up1 - Over(Along - .1f)) * 10.f)).GetSafeNormal(); }
            }
            Hit[I].Surface = C.Street(K.Along) ? ESurface::Asphalt : ESurface::Paving;
            if (S.SpinOut > 0) Hit[I].Surface = ESurface::Slick;
        }
        const FVector From = S.Pose.P;
        FKartInput In = K.Input; if (Phase < EPhase::Race) { In.Brake = 0; In.Hand = true; In.Throttle = 0; In.Steer = 0; }
        S.Step(Dt * .5f, In, Hit); S.Step(Dt * .5f, In, Hit); S.Last.P = From;
        float Side; const float Was = K.Along; K.Along = C.Along(S.Pose.P, K.Along, 26.f, Side); K.Side = Side; Launch(K, At, Was);
        Fence(K);
        if (K.bRemote && !S.Pose.P.ContainsNaN() && S.Pose.Q.IsNormalized()) { Net->Follow(K, At, RaceClock - Pile, Dt); continue; }
        if (S.Pose.P.ContainsNaN() || !S.Pose.Q.IsNormalized()) { S.Pose.P = C.At(K.Along).P; Recover(K, TEXT("bad state")); }
        else if (S.Pose.P.Z < C.At(K.Along).P.Z - 2.2) { ++Fall; Recover(K, TEXT("below the course")); }
    }
    Contacts(Dt);
}
float ARaceMode::Rise(float Along, float Side) const
{
    float H = Bypass.Inside(Along, Side) ? Bypass.Height(Along) : 0; for (float Lip : Pads) if (Lip > 0) H = FMath::Max(H, FRamp::Height(Along - Lip)); return H;
}
void ARaceMode::Climb(AKart& K, int32 I, float Dt)
{
    // Which ramps are under this kart. They hold it at any speed, and only a kart that came from the wrong end passes a jump ramp.
    auto& B = Tourney.Drivers[I];
    for (int32 J = 0; J < 2; ++J) if (Pads[J] <= 0 || K.Along > Pads[J] + 1.2f) B.bPad[J] = false; else if (K.Along < Pads[J] - FRamp::Long - 1.2f) B.bPad[J] = true;
    if (Bypass.Start <= 0 || K.Along <= Bypass.Start || K.Along >= Bypass.End) { B.bLane = false; return; }
    auto& S = K.Sim; const FSpot X = Course().At(K.Along); const float Off = K.Side - Bypass.Center;
    const float Step = Bypass.Height(K.Along) - float(S.Pose.P.Z - X.P.Z - S.T.Centre);   // from the wheels up to the deck
    if (FMath::Abs(Off) >= Bypass.Wide) B.bLane = false; else if (Step < .35f) B.bLane = true;
    const float Deep = Bypass.Wide + .62f - FMath::Abs(Off); if (B.bLane || K.bRemote || Step < .35f || Deep <= 0) return;
    // Beside the deck its edge is a wall. It moves a kart out smoothly, because the deck grows out of the road next to it.
    const FVector N = X.Right * FMath::Sign(Off); S.Pose.P += N * FMath::Min(Deep, 5.f * Dt); const double Into = FVector::DotProduct(S.V, N); if (Into >= 0) return;
    S.Impulse(-N * Into * 1.1 * S.T.Mass, S.Pose.P, 0); if (-Into > 1.2) { K.Bump = FMath::Max(K.Bump, float(-Into)); K.Knock(RaceClock); }
}
void ARaceMode::Launch(AKart& K, int32 I, float Was)
{
    // Over the lip. The ramp itself throws the kart, and this keeps every jump high enough to see and short enough to land.
    auto& B = Tourney.Drivers[I]; auto& S = K.Sim; if (K.bRemote) return;
    for (int32 J = 0; J < 2; ++J)
    {
        if (!B.bPad[J] || Was >= Pads[J] || K.Along < Pads[J] || B.bJump) continue;
        const FSpot X = Course().At(Pads[J]); if (S.Pose.P.Z - X.P.Z > S.T.Centre + FRamp::High + .3) continue;   // flying over it already
        const double V = FVector::DotProduct(S.V, X.Dir), Hill = V * X.Dir.Z / FMath::Max(X.Dir.Size2D(), .1);
        if (V < 5) continue;
        if (Course().Id == TEXT("jerusalem") && !J) S.V.Z = FMath::Clamp(S.V.Z, 4.8, 5.6);
        else S.V.Z = Hill + FMath::Clamp(S.V.Z - Hill, FMath::Min(2.8, V * .2), 3.4);
        const FVector Up = S.Pose.Q.GetUpVector(); S.W = Up * FVector::DotProduct(S.W, Up);   // level in the air, so it lands on its wheels
        B.bJump = true; B.Air = B.High = 0; B.bTrick = false;
    }
}
void ARaceMode::Fence(AKart& K)
{
    // The barrier line. It is solved from the course itself, so no speed or angle can put a kart through it.
    const FCourse& C = Course(); auto& S = K.Sim; const FSpot X = C.At(K.Along); float Deep = 0; FVector At = S.Pose.P; float Sign = 0;
    for (const FVector& L : {FVector(.80, .60, 0), FVector(.80, -.60, 0), FVector(-.68, .64, 0), FVector(-.68, -.64, 0)})
    {
        const FVector P = S.Pose.P + S.Pose.Q.RotateVector(L); const float D = float(FVector::DotProduct(P - X.P, X.Right));
        if (FMath::Abs(D) - X.Half > Deep) { Deep = FMath::Abs(D) - X.Half; At = P; Sign = FMath::Sign(D); }
    }
    if (Deep <= 0) return;
    const FVector N = X.Right * -Sign; S.Pose.P += N * Deep; const FVector VP = S.V + FVector::CrossProduct(S.W, At - S.Pose.P); const double Into = FVector::DotProduct(VP, N);
    if (Into >= 0) return;
    const FVector T = (S.V - N * FVector::DotProduct(S.V, N)); 
    S.Impulse(-N * Into * 1.18 * S.T.Mass * .80 - T.GetSafeNormal() * FMath::Min(T.Size() * .5, -Into * .16) * S.T.Mass, At, .16f);
    if (-Into > 1.2) { K.Bump = FMath::Max(K.Bump, float(-Into)); K.Knock(RaceClock); }
}
void ARaceMode::Contacts(float Dt)
{
    for (int32 A = 0; A < Karts.Num(); ++A) for (int32 B = A + 1; B < Karts.Num(); ++B)
    {
        AKart &K = *Karts[A], &O = *Karts[B]; if ((K.bRemote && O.bRemote) || K.Ghost > 0 || O.Ghost > 0 || FVector::DistSquared(K.Sim.Pose.P, O.Sim.Pose.P) > 7.) continue;
        for (double U : {.48, -.38}) for (double V : {.48, -.38})
        {
            const FVector P = K.Sim.Pose.P + K.Sim.Pose.Q.GetForwardVector() * U, Q = O.Sim.Pose.P + O.Sim.Pose.Q.GetForwardVector() * V; FVector D = P - Q; D.Z *= .3; const double L = D.Size();
            if (L > 1.22 || L < 1e-3) continue;
            FVector N = D / L; N.Z = 0; N = N.GetSafeNormal(); const double Deep = 1.22 - L;
            // Preserve a millimetre of separation tolerance so rubbing karts do not chatter.
            const FVector Push = N * FMath::Max(0., Deep - .001) * .48;
            K.Sim.Pose.P += Push; O.Sim.Pose.P -= Push;
            const FVector Rel = K.Sim.V - O.Sim.V; const double Into = FVector::DotProduct(Rel, N); if (Into >= 0) continue;
            const FVector J = -N * Into * 1.10 * K.Sim.T.Mass * .5; const FVector At = (P + Q) * .5;
            K.Sim.Impulse(J, At, .22f); O.Sim.Impulse(-J, At, .22f);
            if (-Into > 1.) { K.Bump = FMath::Max(K.Bump, float(-Into)); O.Bump = FMath::Max(O.Bump, float(-Into)); K.Knock(RaceClock); O.Knock(RaceClock); }
        }
    }
}
void ARaceMode::Think(AKart& K, float Dt)
{
    const FCourse& C = Course(); auto& S = K.Sim; const float V = FMath::Max(0.f, S.Forward());
    K.Phase += Dt;
    // Choose a lane: the ideal line, unless a slower kart is on it.
    float Want = 0, Cap = 99, Low = -9, High = 9; const FSpot Here = C.At(K.Along);
    for (const auto& O : Karts)
    {
        if (O == &K || O->Ghost > 0) continue;
        const float Gap = O->Along - K.Along, Close = V - O->Sim.Forward();
        // Someone alongside owns that strip of track.
        if (FMath::Abs(Gap) < 2.1f) { if (O->Side > K.Side) High = FMath::Min(High, O->Side - 1.5f); else Low = FMath::Max(Low, O->Side + 1.5f); }
        if (Gap < .4f || Gap > 3.f + FMath::Max(Close, 0.f) * 1.8f + V * .22f) continue;
        const FSpot There = C.At(O->Along); const float Mine = There.Line + K.Lane, Gap2 = O->Side - Mine;
        if (FMath::Abs(Gap2) > 1.55f) continue;
        const float Room = There.Half - 1.f, R = Room - O->Side, L = Room + O->Side;
        const float Pass = (R > L ? O->Side + 1.75f : O->Side - 1.75f);
        Want = FMath::Clamp(Pass, -Room, Room) - There.Line;
        if (FMath::Abs(O->Side - K.Side) < 1.25f) Cap = FMath::Min(Cap, O->Sim.Forward() + (Gap - 2.35f) * 1.35f);
    }
    // A solo-lane rival looks for clean air earlier, without overruling
    // collision avoidance or applying any steering to a human player.
    if (K.Racer==Cabinet::Solo && Want==0 && Here.Half>3 && Low<High) {
        for (const auto& Other:Karts) if (Other!=&K && FMath::Abs(Other->Along-K.Along)<12 &&
            FMath::Abs(Other->Side-Here.Line)<1.6f) {
            const float Outside=FMath::Min(Here.Half-1.25f,2.4f);
            Want=(Other->Side>0 ? -Outside : Outside)-Here.Line;
            break;
        }
    }
    // The raised lane is solid: whoever is on it stays on it, and everyone else keeps beside it.
    if (Bypass.Start > 0 && K.Along > Bypass.Start - 26 && K.Along < Bypass.End)
    {
        const float Out = Bypass.Wide + .95f;
        if (Tourney.Drivers[Karts.IndexOfByKey(&K)].bLane) { Low = FMath::Max(Low, Bypass.Center - Bypass.Wide + .6f); High = FMath::Min(High, Bypass.Center + Bypass.Wide - .6f); }
        else if (K.Side > Bypass.Center || Bypass.Center - Out < -Here.Half + .7f) Low = FMath::Max(Low, Bypass.Center + Out);
        else High = FMath::Min(High, Bypass.Center - Out);
    }
    // Empty hands: go for a cooler, which also keeps those who want one from all ending up in the same lane.
    float Side; const bool Fetch = Setup.bBalagan && Balagan->CoolerAhead(K, Side); if (Fetch) Want = Side - C.At(FMath::Min(K.Along + 3.6f + V * .40f, C.Length - .1f)).Line;
    if (float Mess; Setup.bBalagan && Balagan->SlickAhead(K, 9.f + V * .9f, Mess) && FMath::Frac(K.Phase * .13f + K.Racer * .37f) < K.Skill * .80f) { const FSpot There = C.At(K.Along + 10); if (FMath::Abs(Mess - There.Line - Want) < 1.5f) { const float Room = There.Half - .9f, Dodge = Mess > 0 ? Mess - 1.8f : Mess + 1.8f; Want = FMath::Clamp(Dodge, -Room, Room) - There.Line; } }
    const float Slide = (Fetch ? 5.f : 2.6f) * Dt; K.Lane += FMath::Clamp(Want - K.Lane, -Slide, Slide);   // the lane is measured from the good line, which itself crosses the road before a bend
    const float Look = 3.6f + V * .40f; const FSpot X = C.At(FMath::Min(K.Along + Look, C.Length - .1f));
    const float Drift = .22f * FMath::Sin(K.Phase * .37f) * (1.02f - K.Skill) * 9.f, Room = X.Half - .85f;
    const float To = Low > High ? (Low + High) * .5f : FMath::Clamp(X.Line + K.Lane + Drift, Low, High);
    FVector Aim = X.P + X.Right * FMath::Clamp(To, -Room, Room); if (K.Along + Look >= C.Length) Aim += X.Dir * Look;
    const FVector L = S.Pose.Q.UnrotateVector(Aim - S.Pose.P); const float D2 = FMath::Max(float(L.X * L.X + L.Y * L.Y), 1.f);
    const float Angle = FMath::Atan(2.f * (S.T.Front + S.T.Rear) * float(L.Y) / D2);
    const float Reach = S.T.Lock / (1.f + FMath::Square(V / 15.5f) * 1.35f) + .016f;
    const float Beta = V > 4 ? S.SlipAngle() : 0;
    K.Input.Steer = FMath::Clamp((Angle * 1.25f + Beta * .35f) / Reach, -1.f, 1.f);
    // Facing the wrong way: turn round on full lock at walking pace.
    const bool Behind = L.X < .5f * FMath::Abs(L.Y); if (Behind) K.Input.Steer = L.Y > 0 ? 1.f : -1.f;
    float Top = 99; for (float A = 0; A < 3; A += 1) Top = FMath::Min(Top, C.At(FMath::Min(K.Along + 1.5f + V * .10f * A, C.Length - .1f)).Speed);
    // The pack stays close to the player, but nobody is ever slowed on a corner they can take.
    float Band = 1.f; const AKart* P = Player();
    if (Net->Online()) { P = nullptr; for (const auto& O : Karts) if (O->Who >= 0 && !O->bDone && (!P || FMath::Abs(O->Along - K.Along) < FMath::Abs(P->Along - K.Along))) P = O; }
    if (P && P != &K && !P->bDone) Band = 1.f + FMath::Clamp((P->Along - K.Along) / 900.f, -.055f, .05f);
    // People can earn boosts by sliding and rivals cannot, so on the straights the ones left behind find some extra speed.
    K.Haul = P && P != &K && !P->bDone ? FMath::Clamp((P->Along - K.Along - 10.f) / 250.f, 0.f, 1.f) * (Setup.Level == 0 ? 0.f : Setup.Level == 1 ? .06f : .09f) : 0.f;
    Top *= K.Skill * Band * (Top < 29.f ? 1.f - .035f * FMath::Min(FMath::Abs(K.Side - Here.Line), 2.5f) : 1.f); Top = FMath::Min(Top, FMath::Max(Cap, 2.5f)); const float Over = V - Top;
    K.Input.Throttle = Over > .4f ? 0.f : FMath::Clamp(.55f - Over * .8f, 0.f, 1.f); K.Input.Brake = Over > 1.2f ? FMath::Clamp(Over * .22f, 0.f, 1.f) : 0.f;
    if (Behind) { K.Input.Throttle = V < 2.6f ? 1.f : V < 4.5f ? .6f : 0.f; K.Input.Brake = V > 7.f ? .6f : 0.f; }
    K.Input.Hand = false;
    // Nose against a barrier: back out with the wheel turned the other way, as anyone would.
    // It then gets a fair go forward before it may back out again.
    const float Was = K.Reversing; K.Reversing = FMath::Max(-1.4f, K.Reversing - Dt); if (Was > 0 && K.Reversing <= 0) K.Stuck = 0;
    if (K.Stuck > .55f && K.Reversing <= -1.15f && Phase >= EPhase::Race) { K.Reversing = 1.15f + .9f * FMath::Min(FMath::Abs(Angle), 1.2f); K.Stuck = 0; }
    if (K.Reversing > .25f) { K.Input.Throttle = 0; K.Input.Brake = 1; K.Input.Steer = L.Y > 0 ? -1.f : 1.f; }
    if (K.bDone) { K.Input.Throttle = 0; K.Input.Brake = V > 3.f ? .55f : 0.f; K.Input.Hand = V <= 3.f; }
}
void ARaceMode::Simulate(float Dt)
{
    Pile = FMath::Min(Pile + Dt, .1f); constexpr float Tick = 1.f / 120.f;
    for (int32 I = 0; I < Karts.Num(); ++I) { AKart& K = *Karts[I]; if (K.bRemote ? !Net->Fresh(I) : !K.bPlayer || bAuto || K.bDone || K.Ride > 0) Think(K, Dt); }
    // The easy slides belong to a person in Balagan. Simulation, and everybody the computer drives, keep the real kart.
    for (const auto& K : Karts) K->Sim.T.bArcade = Setup.bBalagan && K->bPlayer && !bAuto && !K->bRemote && !K->bDone && K->Ride <= 0;
    while (Pile >= Tick) { Pile -= Tick; Physics(Tick); }
    if (Phase >= EPhase::Race) Balagan->Step(Dt);
    for (auto& KP : Karts)
    {
        AKart& K = *KP; K.Ghost = FMath::Max(0.f, K.Ghost - Dt); K.bSanctuary=Quiet(Course(),K.Along); K.Show(Pile / Tick, Dt); if (!bViews) { Marks(K, Dt); Swing(K, Dt); }
        if (K.bPlayer && K.bDone && Phase == EPhase::Race) Home(K);   // the host drove it over the line
        if (Phase < EPhase::Race || K.bDone) { K.Bump = 0; continue; }
        const FCourse& C = Course(); const FSpot X = C.At(K.Along); const float Speed = float(K.Sim.V.Size());
        K.Best = FMath::Max(K.Best, K.Along);
        if (K.Item < 0 && K.ItemRoll <= 0) { K.Bare += Dt; K.BareNow += Dt; K.BareMost = FMath::Max(K.BareMost, K.BareNow); } else K.BareNow = 0;
        for (int32 At = int32(K.Along / 4.f); At >= 0 && At < Passed.Num() && Passed[At] < 0; --At) Passed[At] = RaceClock;
        // When it went over the line, also for a kart somebody else has the say about: if that comes back to this game, that was its time.
        float& Line = Crossed[Karts.IndexOfByKey(&K)]; if (K.Along < C.Length - 26.f) Line = -1; else if (Line < 0) Line = RaceClock;
        if (!K.bRemote)
        {
        const float Toward = float(FVector::DotProduct(K.Sim.Pose.Q.GetForwardVector(), X.Dir)), Going = float(FVector::DotProduct(K.Sim.V, X.Dir));
        K.Wrong = Toward < -.35f && Going < -1.5f ? K.Wrong + Dt : FMath::Max(0.f, K.Wrong - Dt * 3);
        const bool Trying = !K.bPlayer || bAuto || K.Input.Throttle > .3f || K.Sim.Pose.Q.GetUpVector().Z < .4;
        K.Stuck = Speed < 1.3f && Trying ? K.Stuck + Dt : FMath::Max(0.f, K.Stuck - Dt * 2);
        const bool Over = K.Sim.Pose.Q.GetUpVector().Z < .35;
        // A rival that rocks back and forth without getting anywhere is put back too.
        if (K.Along > K.Gained + 4) { K.Gained = K.Along; K.Idle = 0; } else if (!K.bPlayer || bAuto) K.Idle += Dt;
        if (K.Stuck > (Over ? 1.2f : K.bPlayer ? 3.5f : 2.2f)) Recover(K, Over ? TEXT("overturned") : TEXT("stuck"));
        else if (K.Idle > 7 && Going < 2.5f) Recover(K, TEXT("no headway"));
        else if (K.Wrong > (K.bPlayer ? 6.f : 4.f)) Recover(K, TEXT("wrong way"));
        while (K.Gate < Gates && K.Along >= C.Length * float(K.Gate + 1) / float(Gates + 1)) { K.Splits.Add(RaceClock); ++K.Gate; }
        if (K.Along >= C.Length - 26.f)
        {
            K.bDone = true; K.Finish = Line;
            UE_LOG(LogTemp, Display, TEXT("RACE_FINISH %s %.2f resets=%d hits=%d"), Racers()[K.Racer].Id, K.Finish, K.Resets, K.Hits);
            if (Net->Online()) Net->Finished(Karts.IndexOfByKey(&K), K.Finish, K.Landed);
            if (K.bPlayer) Home(K);
        }
        }
        if (K.Bump > 1.6f) Sound(TEXT("Bump"), K.Sim.Pose.P, FMath::Min(.25f + K.Bump * .11f, 1.f));
        if (K.bPlayer && K.Bump > 1.5f) Shake = FMath::Max(Shake, FMath::Min(K.Bump * .09f, 1.f));
        K.LastBump = K.Bump; K.Bump = 0;
    }
}
void ARaceMode::Home(AKart& K)
{
    bPaused = false;
    Phase = EPhase::Done; Counter::Event(TEXT("finish")); PhaseTime = 0; Standings(); K.Mood(K.Rank <= 3 ? 1 : 0); Audio->Flat(TEXT("Finish"), .9f); Audio->Music(TEXT("Music_Finish")); if (K.Rank <= 3) Voice(K, TEXT("Win"));
    if (bRecordEligible && K.Finish > 0)
    {
        FestivalFinish(K); ClubFinish(K);
        if (!bTestCup) Passport.Save();
    }
    const FSpot X = Course().At(K.Along); for (float D : {-3.f, 3.f}) Effects->Bits(EBit::Confetti, X.P + X.Right * D + FVector(0, 0, 3.4), X.Dir * 6, 120, 6.5f);
}
void ARaceMode::Marks(AKart& K, float Dt)
{
    // Rubber on the ground, smoke from a sliding tyre, dust from paving, sparks from a hard hit.
    auto& S = K.Sim; auto* Old = Rubber.Find(&K); const bool Near = FVector::DistSquared(S.Pose.P, CamAt) < 90. * 90.;
    TStaticArray<FVector, 4> Now; const FVector Up = S.Pose.Q.GetUpVector(); const float V = float(S.V.Size());
    for (int32 I = 0; I < 4; ++I)
    {
        const auto& W = S.Wheel[I]; const float R = I < 2 ? S.T.RadiusF : S.T.RadiusR; Now[I] = FVector::ZeroVector; const FVector Hub = S.Pose.P + S.Pose.Q.RotateVector(S.Mount(I) + FVector(0, 0, W.Drop)), Foot = Hub - Up * R;
        if (!W.bGround || !Near || V < 2.5f) continue;
        const float Slip = FMath::Sqrt(W.Slip * W.Slip + W.Side * W.Side), Hot = FMath::Clamp((Slip - 1.05f) * .9f, 0.f, 1.f);
        if (Hot > .06f)
        {
            Now[I] = Foot; if (Old && !(*Old)[I].IsZero()) { if (FVector::DistSquared((*Old)[I], Foot) > .2 * .2) Effects->Skid((*Old)[I], Foot, Up, I < 2 ? .115f : .175f, Hot * .75f); else Now[I] = (*Old)[I]; }
            if (I > 1 && FMath::FRand() < Dt * (18.f + 34.f * Hot)) Effects->Puff(Foot + FVector(0, 0, .06), S.V * .22, .30f, 1.1f, S.SpinOut > 0 ? FLinearColor(.75f, .62f, .40f) : FLinearColor(.78f, .78f, .80f), .16f + .30f * Hot);
        }
        else if (I > 1 && W.Surface == ESurface::Paving && V > 14 && FMath::FRand() < Dt * 5.f) Effects->Puff(Foot + FVector(0, 0, .04), S.V * .12, .22f, .8f, FLinearColor(.72f, .64f, .52f), .10f);
    }
    Rubber.Add(&K, Now);
    if (Near && S.Boost > 0) { const FVector B = S.Pose.P - S.Pose.Q.GetForwardVector() * .95; if (FMath::FRand() < Dt * 60) Effects->Puff(B, S.V * .45, .20f, .45f, FLinearColor(.35f, .95f, .28f), .55f); if (FMath::FRand() < Dt * 24) Effects->Bits(EBit::Leaf, B, S.V * .4, 1, 1.6f); }
    // What a held slide has earned so far shows at the back wheels: mint, then gold, then red.
    if (float Part; Near && S.SlideDir != 0 && K.Drift > .1f)
    {
        const int32 Has = FHands::Stage(K.Drift, Part); static const FLinearColor Tones[] = {{.80f, .80f, .82f}, {.16f, .85f, .62f}, {1.f, .68f, .08f}, {1.f, .16f, .06f}};
        for (int32 I = 2; I < 4; ++I) if (S.Wheel[I].bGround)
        {
            const FVector Foot = S.Pose.P + S.Pose.Q.RotateVector(S.Mount(I) + FVector(0, 0, S.Wheel[I].Drop)) - Up * S.T.RadiusR;
            if (FMath::FRand() < Dt * (22.f + 14.f * Has)) Effects->Puff(Foot + FVector(0, 0, .08), S.V * .35, .16f + .05f * Has, .4f + .08f * Has, Tones[Has], .30f + .17f * Has);
            if (Has > 0 && FMath::FRand() < Dt * 16.f * Has) Effects->Bits(EBit::Spark, Foot + Up * .05, S.V * .5 + Up * 1.5, 1 + Has, 2.2f);
        }
    }
    if (Near && K.Bump > 3.f) Effects->Bits(EBit::Spark, S.Pose.P + S.Pose.Q.GetRightVector() * (K.Side > 0 ? .6 : -.6) - Up * .1, S.V * .6, 12, 5.f);
}
void ARaceMode::Swing(AKart& K, float Dt)
{
    K.Splat = FMath::Max(0.f, K.Splat - Dt * .34f);
    if (!Setup.bBalagan || (Phase != EPhase::Race && Net->State() != EOnline::Racing) || Phase < EPhase::Race || K.bDone || K.bRemote) return;
    if (K.bPlayer && !bAuto)
    {
        float Part; const int32 Had = FHands::Stage(K.Drift, Part); const float Won = FHands::Release(K.Drift, K.Sim, K.Bump, Dt); const int32 Has = FHands::Stage(K.Drift, Part);
        if (Has > Had) Audio->Flat(TEXT("Tick"), .55f, .8f + .25f * Has);
        if (Won > 0) { K.Sim.Boost = FMath::Max(K.Sim.Boost, Won); Audio->Flat(TEXT("Boost"), .3f + .12f * Had, 1.4f - .12f * Had); }
    }
    if ((!K.bPlayer || bAuto) && K.Item >= 0 && K.ItemRoll <= 0)
    {
        K.UseIn -= Dt; if (K.UseIn > 0) return;
        if (Balagan->Wants(K) || K.UseIn < -9) Balagan->Use(K);   // after nine seconds of waiting for the right moment, any moment will do
    }
}
void ARaceMode::Standings()
{
    if (bStaged) return;   // the picture behind the results moves the karts about
    Order.Reset(); for (int32 I = 0; I < Karts.Num(); ++I) Order.Add(I);
    Order.Sort([&](int32 A, int32 B) {
        const AKart &K = *Karts[A], &O = *Karts[B];
        if (K.bDone != O.bDone) return K.bDone;
        if (K.bDone) return K.Finish == O.Finish ? A < B : K.Finish < O.Finish;
        return Net->State() == EOnline::Results ? A < B : K.Along > O.Along;
    });
    for (int32 I = 0; I < Order.Num(); ++I) Karts[Order[I]]->Rank = I + 1;
}
void ARaceMode::Play(const FString& File)
{
    // -RaceKeys=<file> presses keys and pad controls from a list, one per line: seconds after the line before, seconds held, key name, amount.
    // "go" waits for the start of a race and "quit" closes the game.
    struct FHeld { FKey Key; float Left; }; static TArray<FString> Lines; static TArray<FHeld> Held; static int32 Next = -1; static float Since = 0;
    auto* PC = GetWorld()->GetFirstPlayerController(); if (!PC) return;
    if (Next < 0) { FFileHelper::LoadFileToStringArray(Lines, *File); Next = 0; }
    const float Dt = FApp::GetDeltaTime(); auto* View3 = GetWorld()->GetGameViewport()->Viewport;
    auto Send = [&](const FKey& Key, float Value, bool bDown)
    {
        if (Key.IsAnalog()) PC->InputKey(FInputKeyEventArgs(View3, FInputDeviceId::CreateFromInternalId(0), Key, Value, Dt, 1, FPlatformTime::Cycles64()));
        else PC->InputKey(FInputKeyEventArgs(View3, FInputDeviceId::CreateFromInternalId(0), Key, bDown ? IE_Pressed : IE_Released, bDown ? 1.f : 0.f, false, FPlatformTime::Cycles64()));
    };
    for (int32 I = Held.Num() - 1; I >= 0; --I) if ((Held[I].Left -= Dt) <= 0) { Send(Held[I].Key, 0, false); Held.RemoveAt(I); }
    Since += Dt;
    while (Next < Lines.Num())
    {
        TArray<FString> Part; Lines[Next].ParseIntoArrayWS(Part);
        if (Part.Num() && Part[0] == TEXT("go")) { if (Phase != EPhase::Race || RaceClock > 1.f || bPaused) return; }
        else if (Part.Num() && Part[0] == TEXT("quit")) { FPlatformMisc::RequestExit(false); ++Next; return; }
        else if (Part.Num() > 2) { if (Since < FCString::Atof(*Part[0])) return; const FKey Key(*Part[2]); Send(Key, Part.Num() > 3 ? FCString::Atof(*Part[3]) : 1.f, true); Held.Add({Key, FCString::Atof(*Part[1])}); }
        UE_LOG(LogTemp, Display, TEXT("RACE_KEY %s"), *Lines[Next]); ++Next; Since = 0;
    }
}
void ARaceMode::ReadPad(float Dt)
{
    auto* PC = GetWorld()->GetFirstPlayerController(); AKart* K = Player(); if (!PC || !K || bAuto || K->bRemote) return;
    if (bPaused) { K->Input = {}; return; }   // with other people the race goes on behind the card
    auto Down = [PC](std::initializer_list<FKey> Keys) { for (const FKey& X : Keys) if (PC->IsInputKeyDown(X)) return true; return false; };
    auto Hit = [PC](std::initializer_list<FKey> Keys) { for (const FKey& X : Keys) if (PC->WasInputKeyJustPressed(X)) return true; return false; };
    // Z and Q sit in the places of W and A on a French keyboard.
    FFingers F; F.Keys = (Down({EKeys::D, EKeys::Right, EKeys::Gamepad_DPad_Right}) ? 1.f : 0.f) - (Down({EKeys::A, EKeys::Q, EKeys::Left, EKeys::Gamepad_DPad_Left}) ? 1.f : 0.f); F.Stick = PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftX);
    F.Gas = FMath::Max(Down({EKeys::W, EKeys::Z, EKeys::Up}) ? 1.f : 0.f, PC->GetInputAnalogKeyState(EKeys::Gamepad_RightTriggerAxis));
    F.Stop = FMath::Max(Down({EKeys::S, EKeys::Down}) ? 1.f : 0.f, PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftTriggerAxis));
    F.bSlide = Down({EKeys::SpaceBar, EKeys::Gamepad_FaceButton_Right});
    if (TouchMask & (Touch::Left | Touch::Right)) F.Keys = float(!!(TouchMask & Touch::Right)) - float(!!(TouchMask & Touch::Left));
    if (TouchMask & Touch::Gas) F.Gas = 1;
    if (TouchMask & Touch::Brake) F.Stop = 1;
    if (TouchMask & Touch::Slide) F.bSlide = true;
    if (Phase==EPhase::Count && F.Gas>.4f && !Tourney.bHeld) Tourney.ReadyAt=PhaseTime;
    Tourney.bHeld=F.Gas>.4f;
    K->Input = Hands.Read(F, K->Sim, Dt);
    { const FSpot Now = Course().At(K->Along); const FVector& Go = K->Sim.V; K->Input.Road = Go.Size2D() > 2 ? float(FMath::Atan2(Go.X * Now.Dir.Y - Go.Y * Now.Dir.X, Go.X * Now.Dir.X + Go.Y * Now.Dir.Y)) : 0.f; }
    if (Hit({EKeys::C, EKeys::Gamepad_RightThumbstick})) { View = View == EView::Chase ? EView::Far : View == EView::Far ? EView::Seat : EView::Chase; bCut = true; }
    if (((TouchMask & Touch::Recover) || Hit({EKeys::R, EKeys::Gamepad_FaceButton_Top})) && Phase == EPhase::Race) Recover(*K, TEXT("player asked"));
    if (((TouchMask & Touch::Item) || Hit({EKeys::E, EKeys::LeftShift, EKeys::RightShift, EKeys::Gamepad_LeftShoulder, EKeys::Gamepad_FaceButton_Left})) && Phase == EPhase::Race) Balagan->Use(*K);
    if (Hit({EKeys::N, EKeys::Gamepad_DPad_Up})) NaNach->Radio();
    if (Hit({EKeys::H, EKeys::Gamepad_LeftThumbstick})) { Sound(TEXT("Horn"), K->Sim.Pose.P, .8f); FItemEvent E; E.Kind = FItemEvent::Horn; E.Kart = uint8(PlayerAt); Tell(E); }
}
void ARaceMode::Showroom(const AKart& K)
{
    // The whole car has to fit beside the text, whatever its size. The menu says where on the page it has left room, the results
    // leave it from 880 to the right edge. The view keeps its height, so only a window
    // narrower than the page needs a wider lens: Page is by how much.
    int32 W = 1920, H = 1080; if (auto* PC = GetWorld()->GetFirstPlayerController()) PC->GetViewportSize(W, H);
    const double Page = H > 0 ? FMath::Min(1., W * 1080. / (1920. * H)) : 1.;
    const double Middle = bStaged ? 1360 : CarSpot.X + (K.Racer == Cabinet::Solo ? -30 : 0);
    const double Metre = bStaged ? 312 : (K.Racer == 14 ? 192 : K.Racer >= 9 ? 205 : 248) * CarSpot.Z, Away = bStaged ? 5.0 : 6.6;   // page units; the minibus is the tallest
    const double Down = bStaged ? 0 : (540 - CarSpot.Y) / Metre;   // a car above the middle of the page is one seen from lower down
    const double Half = 960. / (Metre * Page), Across2 = (Middle - 960.) / Metre;
    const FTransform T = K.GetActorTransform(); const FVector P = T.GetLocation() / 100.;
    const double A = FMath::DegreesToRadians(T.Rotator().Yaw + 26. + (bStaged ? 4. : 5.) * FMath::Sin(PhaseTime * .3f));
    const FVector D(FMath::Cos(A), FMath::Sin(A), 0), Right(-D.Y, D.X, 0);
    CamAt = P + D * Away + Right * Across2 + FVector(0, 0, (bStaged ? 1.55 : 1.75) - Down);
    const FVector Look = P + Right * Across2 + FVector(0, 0, (bStaged ? .80 : K.Racer == 14 ? 1.0 : K.Racer >= 9 ? .85 : .50) - Down);
    Camera->SetActorLocationAndRotation(CamAt * 100., (Look - CamAt).Rotation());
    Camera->GetCameraComponent()->SetFieldOfView(FMath::RadiansToDegrees(2. * FMath::Atan(Half / Away)));
}
void ARaceMode::Film(float Dt)
{
    if (bViews) return;
    auto* Cam = Camera->GetCameraComponent(); const bool bWatch = Karts.IsValidIndex(Watching); AKart* K = bWatch ? Karts[Watching].Get() : Player();
    if (!K) return;
    if (Phase == EPhase::Menu || bStaged)
    {
        // The chosen racer waits on the course with the town and the sea behind; the camera drifts around them.
        const FTransform T = K->GetActorTransform(); const FVector P = T.GetLocation() / 100.; const float A = FMath::DegreesToRadians(T.Rotator().Yaw + 24.f + (bTall ? 0.f : bStaged ? 5.f : 20.f) * FMath::Sin(PhaseTime * .16f)); const FVector D(FMath::Cos(A), FMath::Sin(A), 0), Right(-D.Y, D.X, 0);
        CamAt = P + D * (bTall ? 4.6 : (K->Racer>=9) ? 4.3 : bStaged ? 3.7 : 3.1) + FVector(0, 0, .95); const FVector Look = P + Right * (bTall ? 0. : bStaged ? .80 : .92) + FVector(0, 0, (K->Racer>=9) ? .95 : .60); Camera->SetActorLocationAndRotation(CamAt * 100., (Look - CamAt).Rotation()); Cam->SetFieldOfView(50); World3D->Pulse(0, 0);
        if (!bTall && (!bStaged || Cabinet::Has(K->Racer))) Showroom(*K);
        return;
    }
#if WITH_EDITOR
    if (ReelCamera && Phase == EPhase::Race) { FilmReel(*K, Dt); return; }
#endif
    const FTransform T = K->GetActorTransform(); const FVector P = T.GetLocation() / 100.; const float V = K->Sim.Forward();
    FVector At; FRotator To; float Fov; K->Behead(View == EView::Seat && Phase != EPhase::Grid && Phase != EPhase::Done); const bool bOver = Phase == EPhase::Done && !bWatch;
    const FVector Fwd = T.GetRotation().GetForwardVector(), Flat = FVector(Fwd.X, Fwd.Y, 0).GetSafeNormal(); FVector Heading = Flat;
    if (K->Sim.V.Size2D() > 4) Heading = (Flat * .68 + FVector(K->Sim.V.X, K->Sim.V.Y, 0).GetSafeNormal() * .32).GetSafeNormal();
    if (Phase == EPhase::Grid || bOver || View == EView::Orbit)
    {
        const float A = Phase == EPhase::Grid ? .9f + PhaseTime * .55f : 2.4f + PhaseTime * .30f; const float R = (K->Racer>=9) ? 4.1f : Phase == EPhase::Grid ? 3.5f : 4.0f;
        const FVector D = FVector(Flat.X * FMath::Cos(A) - Flat.Y * FMath::Sin(A), Flat.X * FMath::Sin(A) + Flat.Y * FMath::Cos(A), 0);
        At = P + D * R + FVector(0, 0, 1.15);
        if (Phase == EPhase::Done)
        {
            // The kart rolls on past the line while the camera swings, so the camera keeps to the course and in front of whatever stands beside it.
            const FSpot L = Course().At(FMath::Clamp(K->Along + float(FVector::DotProduct(At - P, Course().At(K->Along).Dir)), 0.f, Course().Length - 1.f)); const double Side = FVector2D::DotProduct(FVector2D(At - L.P), FVector2D(L.Right)), Room = FMath::Max(.5, double(L.Half) - .4); At -= FVector(L.Right.X, L.Right.Y, 0) * (Side - FMath::Clamp(Side, -Room, Room));
            FHitResult H; FCollisionQueryParams Q(TEXT("Cam"), false); if (GetWorld()->SweepSingleByObjectType(H, (P + FVector(0, 0, 1)) * 100., At * 100., FQuat::Identity, FCollisionObjectQueryParams(ECC_WorldStatic), FCollisionShape::MakeSphere(18), Q) && !H.bStartPenetrating) At = H.Location / 100.;
        }
        To = (P + FVector(0, 0, (K->Racer>=9) ? .95 : .55) - At).Rotation(); Fov = 55; CamAt = At; CamTo = To; CamFov = Fov;
    }
    else if (View == EView::Seat && !bWatch) { At = K->Eye() / 100.; To = (T.GetRotation() * FRotator(-7, 0, 0).Quaternion()).Rotator(); Fov = 88 + V * .25f; CamAt = At; CamTo = To; CamFov = Fov; }
    else
    {
        const bool Far = View == EView::Far; 
        // Someone right behind would stand between the camera and the player, so the camera climbs over them.
        float Want = 0; for (const auto& O : Karts) if (O != K) { const FVector R = O->Sim.Pose.P - P; const float B = -float(FVector::DotProduct(R, Heading)), W = FMath::Abs(float(R.X * Heading.Y - R.Y * Heading.X)); Want = FMath::Max(Want, FMath::Clamp((B - .5f) * 1.4f, 0.f, 1.f) * FMath::Clamp((7.5f - B) * .5f, 0.f, 1.f) * FMath::Clamp((2.1f - W) * 1.2f, 0.f, 1.f)); }
        Tuck += (Want - Tuck) * (1.f - FMath::Exp(-Dt * 4.5f));
        const float Back = Far ? 5.6f : 3.6f + V * .012f - .26f * Tuck + ((K->Racer>=9) ? .48f : 0.f), Up = (Far ? 2.35f + .5f * Tuck : 1.42f + .95f * Tuck) + ((K->Racer>=9) && K->Ride <= 0 ? .65f : 0.f);
        At = P - Heading * Back + FVector(0, 0, Up); To = (P + Heading * (Far ? 5. : 3.6) + FVector(0, 0, (K->Racer>=9) ? .67 : .5) - At).Rotation(); Fov = (Far ? 72.f : 76.f) + FMath::Square(V / 31.f) * 13.f + (K->Sim.Boost > 0 ? 6.f : 0.f);
        const float A = bCut ? 1.f : 1 - FMath::Exp(-Dt * 13.f), B = bCut ? 1.f : 1 - FMath::Exp(-Dt * 8.5f);
        FVector Rel = CamAt - P; const FVector Goal = At - P; if (!bCut) { Rel += K->Sim.V * -Dt * .10; } CamAt = P + (bCut ? Goal : FMath::Lerp(Rel, Goal, A));
        CamTo = FQuat::Slerp(CamTo.Quaternion(), To.Quaternion(), B).Rotator(); CamFov = FMath::Lerp(CamFov, Fov, bCut ? 1.f : 1 - FMath::Exp(-Dt * 4.f));
        // Lamps, posts and spectators all stand outside the fence, so the camera stays inside it.
        const FSpot L = Course().At(K->Along - Back); const double Side = FVector2D::DotProduct(FVector2D(CamAt - L.P), FVector2D(L.Right)), Room = L.Half - .25; if (FMath::Abs(Side) > Room && FMath::Abs(Side) < Room + 6) CamAt -= FVector(L.Right.X, L.Right.Y, 0) * (Side - FMath::Clamp(Side, -Room, Room));
        FHitResult H; FCollisionQueryParams Q(TEXT("Cam"), false);
        if (GetWorld()->SweepSingleByObjectType(H, (P + FVector(0, 0, 1)) * 100., CamAt * 100., FQuat::Identity, FCollisionObjectQueryParams(ECC_WorldStatic), FCollisionShape::MakeSphere(16), Q) && !H.bStartPenetrating) CamAt = H.Location / 100.;
    }
    bCut = false; Shake = FMath::Max(0.f, Shake - Dt * 2.6f);
    float Rough = 0; for (const auto& W : K->Sim.Wheel) Rough += W.bGround ? GripOf(W.Surface).Rough : 0; Rough *= .25f * FMath::Min(V / 12.f, 1.6f);
    const float T0 = GetWorld()->GetTimeSeconds(), S = Shake * Shake * .029f + Rough * .7f;
    const FVector Jolt(FMath::PerlinNoise1D(T0 * 23) * S, FMath::PerlinNoise1D(T0 * 27 + 9) * S, FMath::PerlinNoise1D(T0 * 31 + 4) * S);
    Camera->SetActorLocationAndRotation((CamAt + Jolt) * 100., CamTo + FRotator(Jolt.X * 22, Jolt.Y * 22, FMath::Clamp(K->Sim.G.Y, -2., 2.) * -.7)); Cam->SetFieldOfView(CamFov);
    if (bWatch) K->SetActorHiddenInGame(false);
    for (auto& O : Karts) if (O != K) O->SetActorHiddenInGame((Phase == EPhase::Race || bWatch) && FVector::DistSquared(O->Sim.Pose.P + FVector(0, 0, .5), CamAt) < 2.55 * 2.55);
    World3D->Pulse(V, Shake);
}
void ARaceMode::Watch()
{
    // Home before the others: after a moment the camera goes to whoever is leading among those still out.
    const int32 Was = Watching;
    if (Net->State() != EOnline::Racing || Phase != EPhase::Done || PhaseTime < 4) Watching = -1;
    else if (!Karts.IsValidIndex(Watching) || Karts[Watching]->bDone) { Watching = -1; for (int32 I : Order) if (Karts[I]->Who >= 0 && !Karts[I]->bDone) { Watching = I; break; } }
    if (Was != Watching) bCut = true;
}
void ARaceMode::Tick(float Dt)
{
    TouchMask = Touch::Read(!bPaused && (Phase == EPhase::Count || Phase == EPhase::Race),
                            Setup.bBalagan && !(Player() && Quiet(Course(),Player()->Along)));
    bTouch = (TouchMask & Touch::Visible) != 0;
    if (TouchMask & Touch::Pause) Pause(true);
    Super::Tick(Dt); Dt = FMath::Min(Dt, .1f); if (Soon && World3D->Whole()) { const FRaceSetup S = *Soon; Begin(S); }
    // On a very sharp screen the picture is built smaller and enlarged; the letters and buttons stay sharp. The Mac game builds it 2560 across, the
    // browser game with as many pixels as a 1920 x 1200 screen has: a laptop's sharp screen has 6 million, which is heat for detail nobody sees at speed.
    if (auto* G = GetWorld()->GetGameViewport(); G && G->Viewport) if (const int32 X = G->Viewport->GetSizeXY().X; X != Across && X > 0)
    {
        Across = X; float Sharp = X > 2600 ? 256000.f / X : 100.f;
#if PLATFORM_WASM
        Sharp = FMath::Min(100.f, 100.f * FMath::Sqrt(1920.f * 1200.f / (float(X) * FMath::Max(1, G->Viewport->GetSizeXY().Y))));
#endif
        if (auto* V = IConsoleManager::Get().FindConsoleVariable(TEXT("r.SecondaryScreenPercentage.GameViewport"))) V->Set(Tier ? FMath::Min(100.f, (Tier > 1 ? 160000.f : 192000.f) / X) : Sharp, ECVF_SetByCode);
        UE_LOG(LogTemp, Display, TEXT("RACE_SCREEN %d x %d"), X, G->Viewport->GetSizeXY().Y);
    }
    if (Slow > 0 && !bPaused && (Slow -= FApp::GetDeltaTime()) <= 0) UGameplayStatics::SetGlobalTimeDilation(this, 1);
    Rest(); Pace(); Counter::Step(FApp::GetDeltaTime(), Phase == EPhase::Menu ? TEXT("menu") : TEXT("race"));
#if WITH_EDITOR
    if (RidePictures()) return;
#endif
    if (bTour) Tour();
    static FString Script; static const bool bScript = FParse::Value(FCommandLine::Get(), TEXT("RaceKeys="), Script); if (bScript) Play(Script);
    // -RaceWatch reports what a person at the keys or the pad is doing, with a picture every few seconds.
    static const bool bWatch = FParse::Param(FCommandLine::Get(), TEXT("RaceWatch")); static float Seen = 0, Look = 0;
    if (auto* K = bWatch ? Player() : nullptr)
    {
        if ((Seen += FApp::GetDeltaTime()) > .2f) { Seen = 0; UE_LOG(LogTemp, Display, TEXT("RACE_WATCH phase=%d paused=%d view=%d t=%.1f s=%.0f side=%.2f v=%.1f up=%.2f item=%d rank=%d steer=%.2f nose=%.0f ms=%.1f game=%.1f draw=%.1f rhi=%.1f"), int32(Phase), int32(bPaused), int32(View), RaceClock, K->Along, K->Side, K->Sim.Forward(), float(K->Sim.Pose.P.Z - Course().At(K->Along).P.Z - K->Sim.T.Centre), int32(K->Item), K->Rank, K->Sim.SteerAngle, FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(FVector::DotProduct(K->Sim.Pose.Q.GetForwardVector(), FVector(Course().At(K->Along).Right)), -1., 1.))), FApp::GetDeltaTime() * 1000, FPlatformTime::ToMilliseconds(GGameThreadTime), FPlatformTime::ToMilliseconds(GRenderThreadTime), FPlatformTime::ToMilliseconds(GRHIThreadTime)); }
        if ((Look += FApp::GetDeltaTime()) > 3.f) { Look = 0; IFileManager::Get().MakeDirectory(*Folder, true); FScreenshotRequest::RequestScreenshot(Folder / FString::Printf(TEXT("watch_%05.1f.png"), FPlatformTime::Seconds() - GStartTime), true, false); }
    }
    if (!Turn(Dt)) return;
    // -RaceFilm keeps every frame, screen text included. Run it with -UseFixedTimeStep -FPS=60 (and SOUND=1, -RaceTape for the sound), and the film is smooth however long each frame takes.
    static const bool bFilm = FParse::Param(FCommandLine::Get(), TEXT("RaceFilm")); static int32 Frame = 0;
    if (bFilm)
    {
        FScreenshotRequest::RequestScreenshot(Folder / FString::Printf(TEXT("film_%05d.png"), Frame++), true, false);
        // The silent sound device makes a thirtieth of a second at every step, whatever the step is: every second one keeps -RaceTape in time with the picture.
        if (auto* V = IConsoleManager::Get().FindConsoleVariable(TEXT("au.nrt.RenderEveryTick"))) V->Set(Frame & 1);
    }
    if (Tourney.ReplayTime>=0) { WatchReplay(Dt); return; }
    Net->Step(Dt); const bool bNet = Net->State() == EOnline::Racing || Net->State() == EOnline::Results;
    Audio->Step(Dt); if (bPaused && !bNet) { return; }
    PhaseTime += Dt; CallLeft = FMath::Max(0.f, CallLeft - Dt);
    if (Phase != EPhase::Menu && !bViews)
    {
        // With other people the room's clock runs the countdown and the race, so that everybody starts and finishes by the same second.
        const double T = bNet ? Net->RaceTime() : 0; if (bNet && Phase == EPhase::Grid) PhaseTime = float(T) + 7.2f;
        if (Phase == EPhase::Grid && PhaseTime > (bAuto && !bTour && !bNet ? 1.f : (bNet ? 4.2f : 1.8f))) { Phase = EPhase::Count; PhaseTime = 0; bCut = true; }
        if (bNet && Phase == EPhase::Count) PhaseTime = float(T) + 3.f;
        if (Phase == EPhase::Count) { const int32 N = 3 - int32(PhaseTime); if (N != Counted && N > 0) { Counted = N; Audio->Flat(TEXT("Beep"), .7f); } }
        if (Phase == EPhase::Count && PhaseTime > 3.f) { Phase = EPhase::Race;
            if (bRecordEligible) ClubStart();
            if (Setup.bBalagan && Tourney.ReadyAt>=2.55f && Tourney.bHeld && Player() && !Player()->bRemote && T<.5)
            {
                Player()->Sim.Boost=1.15f; Tourney.Feats|=1;
                Say(TEXT("Perfect start"),TEXT(""),1.f, FLinearColor(1,.8f,.15f));
            }
            Counter::Event(TEXT("start")); PhaseTime = 0; Began = FPlatformTime::Seconds(); Audio->Flat(TEXT("Go"), .8f); for (auto& K : Karts) if (K->bPlayer || FMath::FRand() < .3f) Voice(*K, TEXT("Start")); }
        if (Phase == EPhase::Race || Phase == EPhase::Done) { RaceClock += Dt; if (Net->State() == EOnline::Racing) { const float Late = float(T) - RaceClock; RaceClock = FMath::Abs(Late) > .25f ? FMath::Max(0.f, float(T)) : RaceClock + Late * FMath::Min(1.f, Dt * 2.f); } }
        if (Net->State() != EOnline::Results) { ReadPad(Dt); Simulate(Dt); if (Phase==EPhase::Race) FestivalStep(Dt); NaNach->Step(Dt); }
        Standings();
        if (Net->State() == EOnline::Racing) Net->Report(RaceClock - Pile);
        // The race can end before this player does: a minute after the first one home.
        if (Net->State() == EOnline::Results && Phase == EPhase::Race) { Phase = EPhase::Done; PhaseTime = 0; Audio->Music(TEXT("Music_Finish")); }
        if (Phase==EPhase::Race && Player() && Player()->Racer==Cabinet::Lost && !Player()->bSanctuary &&
            FMath::Fmod(RaceClock,8.f)<1.2f && FMath::FloorToInt(RaceClock*3)>FMath::FloorToInt((RaceClock-Dt)*3))
            Audio->Flat(TEXT("Beep"),.22f,(FMath::FloorToInt(RaceClock*3)%2)?1.25f:.93f);
        Watch(); if (Phase == EPhase::Done && !bStaged && PhaseTime > 2.35f && (!bAuto || bTour) && Net->State() != EOnline::Racing) Stage();
    }
    Film(Dt); Effects->Step(Dt, CamAt);
#if WITH_EDITOR
    if (Reel()) return;
#endif
    if ((bAuto && !bTour) || bViews) Harness(Dt);
}
#if WITH_EDITOR
#include "AssetCompilingManager.h"
#include "RaceReel.inl"
#include "RidePictures.inl"
#endif
void ARaceMode::Views()
{
    // Camera list from the command line file: name,x,y,z,yaw,pitch,fov in metres and degrees, or evenly spaced course points.
    FString File; TArray<FString> Rows; IFileManager::Get().MakeDirectory(*Folder, true);
    if (FParse::Value(FCommandLine::Get(), TEXT("RaceViewFile="), File) && FFileHelper::LoadFileToStringArray(Rows, *File))
        for (const auto& R : Rows) { TArray<FString> V; R.ParseIntoArray(V, TEXT(","), false); if (V.Num() < 7) continue; auto N = [&](int32 I) { return FCString::Atod(*V[I]); }; Shots.Add({V[0], FTransform(FRotator(N(5), N(4), 0), FVector(N(1), N(2), N(3)) * 100., FVector(N(6)))}); }
    else { float Gap = 200; FParse::Value(FCommandLine::Get(), TEXT("RaceViewGap="), Gap); const auto& C = Course(); for (float A = 12; A < C.Length; A += Gap) { const FSpot X = C.At(A); Shots.Add({FString::Printf(TEXT("%s_%04d"), *C.Id, int32(A)), FTransform((X.Dir * FVector(1, 1, .3)).Rotation(), (X.P + FVector(0, 0, 1.7)) * 100., FVector(78))}); } }
    for (auto& K : Karts) if (!FParse::Param(FCommandLine::Get(), TEXT("RaceShowKarts"))) K->SetActorHiddenInGame(true);
}
void ARaceMode::Tour()
{
    // Walks through every screen once, with a picture of each: menu, grid, race, pause, finish, results, card, restart.
    const double Now = FPlatformTime::Seconds(), T = Now - TourSince; if (!TourSince) { TourSince = Now; return; }
    auto Snap = [&](const TCHAR* N) { IFileManager::Get().MakeDirectory(*Folder, true); FScreenshotRequest::RequestScreenshot(Folder / N + TEXT(".png"), true, false); };
    auto Next = [&] { ++TourAt; TourSince = Now; };
    const bool Racing = Phase == EPhase::Race, Over = Phase == EPhase::Done;
    switch (TourAt)
    {
    case 0: if (T > 12) { Snap(TEXT("01_menu")); Next(); } break;
    case 1: if (T > .5) { FRaceSetup S = Setup; S.Racer = 2; Preview(S); Next(); } break;
    case 2: if (T > 3) { Snap(TEXT("02_menu_racer")); Next(); } break;
    case 3: if (T > .5) { FRaceSetup S = Setup; S.Racer = 5; S.bSunset = true; Preview(S); Next(); } break;
    case 4: if (T > 4) { Snap(TEXT("03_menu_sunset")); Next(); } break;
    case 5: if (T > .5) { Setup.bSunset = FParse::Param(FCommandLine::Get(), TEXT("RaceSunset")); Hud->Press(5, -1); Next(); } break;
    case 6: if (Phase == EPhase::Grid && PhaseTime > 3) { Snap(TEXT("04_grid")); Next(); } break;
    case 7: if (Phase == EPhase::Count && PhaseTime > 1.2f) { Snap(TEXT("05_count")); Next(); } break;
    case 8: if (Racing && RaceClock > .6f) { Snap(TEXT("06_go")); Next(); } break;
    case 9: if (Racing && RaceClock > 22) { Snap(TEXT("07_race")); Next(); } break;
    case 10: if (T > .3) { Pause(true); Next(); } break;
    case 11: if (T > .8) { Snap(TEXT("08_pause")); Next(); } break;
    case 12: if (T > .4) { Pause(false); View = EView::Seat; bCut = true; Next(); } break;
    case 13: if (T > 3) { Snap(TEXT("09_seat")); Next(); } break;
    case 14: if (T > .4) { View = EView::Far; bCut = true; Next(); } break;
    case 15: if (T > 3) { Snap(TEXT("10_far")); Next(); } break;
    case 16: if (T > .4) { View = EView::Chase; bCut = true; Next(); } break;
    case 17: if (Over && PhaseTime > .8f) { Snap(TEXT("11_finish")); Next(); } break;
    case 18: if (Over && PhaseTime > 6) { Snap(TEXT("12_results")); Next(); } break;
    case 19: if (T > .5) { Hud->Press(1, -1); Next(); } break;
    case 20: if (T > 8) { Snap(TEXT("13_after_card")); Next(); } break;
    case 21: if (T > .5) { Hud->Press(0, -1); Next(); } break;
    case 22: if (Racing && RaceClock > 9) { Snap(TEXT("14_restarted")); Next(); } break;
    case 23: if (T > .5) { ToMenu(); Next(); } break;
    case 24: if (T > 3) { Snap(TEXT("15_menu_again")); Next(); } break;
    case 25: if (T > 1) { Note(TEXT("RACE_TOUR_DONE")); FPlatformMisc::RequestExit(false); Next(); } break;
    }
}
void ARaceMode::Harness(float Dt)
{
    if (bViews)
    {
        if (Soon) return; if (!Shots.Num()) Views();
        if (Shot >= Shots.Num()) { if (!FScreenshotRequest::IsScreenshotRequested()) { UE_LOG(LogTemp, Display, TEXT("RACE_VIEWS_DONE %d"), Shot); FPlatformMisc::RequestExit(false); } return; }
        const auto& S = Shots[Shot]; Camera->SetActorLocationAndRotation(S.Value.GetLocation(), S.Value.GetRotation()); Camera->GetCameraComponent()->SetFieldOfView(S.Value.GetScale3D().X);
        if (Wait++ == 0) if (auto* P = GetWorld()->GetFirstPlayerController()) P->PlayerCameraManager->SetGameCameraCutThisFrame();
        if (Wait == (Shot ? 45 : 160)) FScreenshotRequest::RequestScreenshot(Folder / (S.Key + TEXT(".png")), false, false);
        if (Wait > (Shot ? 48 : 163)) { ++Shot; Wait = 0; }
        return;
    }
    AKart* K = Player(); if (!K) return;
    if (Phase == EPhase::Race)
    {
        FrameMs.Add(FApp::GetDeltaTime() * 1000.f); GpuMs.Add(FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles()));
        FDynamicResolutionStateInfos R; GEngine->GetDynamicResolutionCurrentStateInfos(R); Scale += R.Status == EDynamicResolutionStatus::Enabled ? R.ResolutionFractionApproximations[GDynamicPrimaryResolutionFraction] : 1.f;
    }
    if (ShotGap > 0 && Phase == EPhase::Race && K->Along > NextShot) { IFileManager::Get().MakeDirectory(*Folder, true); FScreenshotRequest::RequestScreenshot(Folder / FString::Printf(TEXT("drive_%s_%04d.png"), *Course().Id, int32(K->Along)), true, false); NextShot = K->Along + ShotGap; }
    if ((Report += Dt) > 5.f && Phase == EPhase::Race) { Report = 0; UE_LOG(LogTemp, Display, TEXT("RACE_AT t=%.1f s=%.0f side=%.1f v=%.1f rank=%d %s"), RaceClock, K->Along, K->Side, K->Sim.Forward(), K->Rank, *Course().Place(K->Along)); }
    if (Net->State() == EOnline::Results || Net->State() == EOnline::Lost)
    {
        // One line per game with everybody's time, so that a test can hold them against each other.
        FString All; for (int32 I = 0; I < Karts.Num(); ++I) All += FString::Printf(TEXT(" %d:%d:%.3f:%d"), I, Karts[I]->Who, Karts[I]->bDone ? Karts[I]->Finish : 0.f, Karts[I]->Landed);
        FrameMs.Sort(); Note(FString::Printf(TEXT("RACE_ONLINE %s you=%d rank=%d ping=%d resets=%d p95=%.1fms karts%s"), *Course().Id, PlayerAt, K->Rank, Net->Ping(), K->Resets, FrameMs.Num() ? FrameMs[int32(FrameMs.Num() * .95f)] : 0.f, *All));
        FPlatformMisc::RequestExit(false); bAuto = false; return;
    }
    if (Net->State() == EOnline::Racing)
    {
        // Where this game sees every kart, four times a second: scripts/net_compare.py holds the games of one race against each other.
        static float Told = 0; if (Phase >= EPhase::Race && (RaceClock > Told + .25f || RaceClock < Told)) { Told = RaceClock; FString All; for (const auto& X : Karts) All += FString::Printf(TEXT(" %d,%.2f,%.2f,%d"), int32(!X->bRemote), X->Along, X->Side, int32(X->Ghost > 0)); UE_LOG(LogTemp, Display, TEXT("RACE_SYNC %.3f%s"), RaceClock - Pile, *All); }
        return;
    }
    int32 Left = 0; for (const auto& X : Karts) Left += !X->bDone;
    if ((Phase == EPhase::Done && !Left && PhaseTime > 3.f) || RaceClock > 420.f)
    {
        GpuMs.Sort(); const float G50 = GpuMs.Num() ? GpuMs[GpuMs.Num() / 2] : 0.f, G95 = GpuMs.Num() ? GpuMs[int32(GpuMs.Num() * .95f)] : 0.f; int32 Late = 0; for (float M : FrameMs) Late += M > 25.f;
        FrameMs.Sort(); const int32 N = FMath::Max(1, FrameMs.Num()); auto Q = [&](float F) { return FrameMs.Num() ? FrameMs[FMath::Min(int32(N * F), N - 1)] : 0.f; };
        int32 Resets = 0; for (const auto& X : Karts) Resets += X->Resets;
        Note(FString::Printf(TEXT("RACE_RESULT %s player=%.2f rank=%d unfinished=%d resets=%d falls=%.0f soft=%d frames=%d median=%.2fms p95=%.2fms p99=%.2fms gpu=%.1f/%.1fms scale=%.2f late=%d wall=%.0fs"), *Course().Id, K->Finish, K->Rank, Left, Resets, Fall, Soft, N, Q(.5f), Q(.95f), Q(.99f), G50, G95, Scale / N, Late, FPlatformTime::Seconds() - Began));
        // How long everybody drove with nothing to throw: all of it, and the longest stretch.
        FString Bare; for (const auto& X : Karts) Bare += FString::Printf(TEXT(" %d:%.0f/%.0f"), X->Rank, X->Bare, X->BareMost); Note(TEXT("RACE_BARE") + Bare);
        if (bTestCup) {
            if (!bTestReplay && Tourney.Line.Num()>2) { bTestReplay=true; Replay(); return; }
            int32 Total=0; for(int32 Points:Tourney.Points) Total+=Points;
            const bool Good=bTestReplay && Passport.Finishes==Tourney.Round+1 && Total==58*Passport.Finishes
                && Tourney.Line.Num()>=3 && Tourney.Line.Num()<=512 && Left==0 && Passport.XP>=100*Passport.Finishes;
            Note(FString::Printf(TEXT("CUP_TEST %s round=%d score=%d xp=%d samples=%d feats=%d"),Good?TEXT("PASS"):TEXT("FAIL"),Tourney.Round+1,Total,Passport.XP,Tourney.Line.Num(),Tourney.Feats));
            if (Good && Tourney.Round<3) { bTestReplay=false; AdvanceCup(); return; }
        }
        if (Loops-- > 0) { NextShot = 0; Begin(Setup); return; }
        FPlatformMisc::RequestExit(false); bAuto = false; Phase = EPhase::Menu;
    }
}
