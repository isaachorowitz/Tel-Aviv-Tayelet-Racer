#include "RaceSound.h"
#include "Components/AudioComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Kart.h"
#include "Kismet/GameplayStatics.h"
#include "RaceMode.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundWave.h"

using namespace Race;
static const float LoopRpm[4] = {2600, 5200, 8400, 11800};
static const TCHAR* LoopName[4] = {TEXT("Engine_Idle"), TEXT("Engine_Low"), TEXT("Engine_Mid"), TEXT("Engine_High")};
static const TCHAR* MotorName[4] = {TEXT("Motor_Idle"), TEXT("Motor_Low"), TEXT("Motor_Mid"), TEXT("Motor_High")};

static FName CourseBed(const FString& Id)
{
    if (Id == TEXT("jerusalem")) return TEXT("Alley");
    if (Id == TEXT("intercity") || Id == TEXT("deadsea")) return TEXT("DryWind");
    if (Id == TEXT("boardwalk") || Id == TEXT("mixed") || Id == TEXT("haifa") || Id == TEXT("eilat")) return TEXT("Surf");
    return TEXT("Boulevard");
}

// Where the picture is taken from. Further off than 80 metres nothing can be heard.
static FVector Ears(const UObject* O) { const auto* C = UGameplayStatics::GetPlayerCameraManager(O, 0); return C ? C->GetCameraLocation() / 100. : FVector::ZeroVector; }

ARaceSound::ARaceSound() { PrimaryActorTick.bCanEverTick = false; RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root")); }
USoundWave* ARaceSound::Wave(FName N)
{
    if (N.IsNone()) return nullptr;
    if (N == TEXT("Boost")) if (auto* Turbo = Wave(TEXT("Turbo"))) return Turbo;
    if (auto* F = Waves.Find(N)) return *F;
    auto* W = LoadObject<USoundWave>(nullptr, *FString::Printf(TEXT("/Game/Race/Audio/%s.%s"), *N.ToString(), *N.ToString()), nullptr, LOAD_NoWarn | LOAD_Quiet); Waves.Add(N, W); return W;
}
UAudioComponent* ARaceSound::Loop(FName N, bool bFlat)
{
    auto* C = NewObject<UAudioComponent>(this); C->SetupAttachment(RootComponent); C->bAutoDestroy = false; C->bAllowSpatialization = !bFlat; C->bIsUISound = false;
    if (!bFlat) C->AttenuationSettings = Near; C->RegisterComponent(); C->SetSound(Wave(N)); C->SetVolumeMultiplier(.0001f); if (Wave(N)) C->Play(FMath::FRand() * .5f); Held.Add(C); return C;
}
void ARaceSound::Set(ARaceMode* InMode)
{
    Mode = InMode; LastBeat=-1;
    if (!Near)
    {
        Near = NewObject<USoundAttenuation>(this); auto& A = Near->Attenuation; A.bAttenuate = true; A.bSpatialize = true; A.DistanceAlgorithm = EAttenuationDistanceModel::NaturalSound; A.AttenuationShapeExtents = FVector(300); A.FalloffDistance = 6500; A.dBAttenuationAtMax = -48;
        Skid = Loop(Wave(TEXT("Scrub")) ? TEXT("Scrub") : TEXT("Skid"), true);
        Wind = Loop(TEXT("Wind"), true);
        Road = Loop(TEXT("Tarmac"), true);
        Ambience = Loop(NAME_None, true);
        Crowd = Loop(TEXT("Crowd"), true);
        Rumble = Loop(TEXT("Rumble"), true);
        Song = Loop(NAME_None, true);
        Song->bIsUISound = true;
    }
    const FName Bed = CourseBed(Mode->Course().Id);
    auto* Background = Wave(Bed);
    if (!Background && Bed == TEXT("Surf")) Background = Wave(TEXT("Sea"));
    Ambience->Stop();
    Ambience->SetSound(Background);
    Hush = Slide = 0.f;
    Dialogue = {};
    Presence = 1.f;
    for (auto& E : Engines) for (auto& C : E.Part) if (C) { C->Stop(); Held.Remove(C); C->DestroyComponent(); }
    Engines.Reset(); Quiet.Reset();
    for (int32 I = 0; I < Mode->Karts.Num(); ++I)
    {
        FVoice V; const bool Me = I == Mode->PlayerAt;
        for (int32 J = 0; J < 4; ++J) if (Me || J == 1 || J == 2)
            V.Part[J] = Loop(Wave(MotorName[J]) ? MotorName[J] : LoopName[J], Me);
        Engines.Add(V);
    }
}
void ARaceSound::Music(FName What) { if (Tune == What) return; Tune = What; Song->Stop(); Song->SetSound(Wave(What)); Song->SetVolumeMultiplier(Dialogue.Gain(MusicLevel) * .5f); if (Wave(What)) Song->Play(); }
void ARaceSound::Play(FName What, const FVector& P, float V, float Pitch) { if (FVector::DistSquared(Ears(this), P) > 80. * 80.) return; if (auto* W = Wave(What)) UGameplayStatics::PlaySoundAtLocation(this, W, P * 100., V * SoundLevel, Pitch, 0, Near); }
void ARaceSound::Flat(FName What, float V, float Pitch) { if (auto* W = Wave(What)) UGameplayStatics::PlaySound2D(this, W, V * SoundLevel, Pitch); }
void ARaceSound::Voice(const AKart& K, const TCHAR* Kind)
{
    if (Cabinet::Has(K.Racer)) return;
    if (!Mode) return; const int32 I = Mode->Karts.IndexOfByPredicate([&](const TObjectPtr<AKart>& O) { return O.Get() == &K; });
    float& Q = Quiet.FindOrAdd(I); if (Q > 0) return;
    const FName N(*FString::Printf(TEXT("V_%s_%s"), Racers()[K.Racer].Id, Kind)); auto* W = Wave(N); if (!W) return; Q = 3.2f;
    if (K.bPlayer) { UGameplayStatics::PlaySound2D(this, W, 1.05f * SoundLevel); Hush = 1.5f; } else UGameplayStatics::SpawnSoundAttached(W, K.GetRootComponent(), NAME_None, FVector(0, 0, 90), FRotator::ZeroRotator, EAttachLocation::KeepRelativeOffset, false, 1.5f * SoundLevel, 1.f, 0, Near);
}
// Original station arrangements use short notes from the game's instrument bank.
// Follow the room clock, dropping missed steps after a pause instead of replaying a burst.
void ARaceSound::CityScore()
{
    const int32 City=Mode->Setup.Course-4;
    if (City<0 || City>=6 || Mode->Phase!=EPhase::Race || Mode->Paused() ||
        (Tune!=TEXT("Music_Balagan") && Tune!=TEXT("Music_Pure")) || MusicLevel<=0) return;
    static constexpr int32 Tempo[]={116,132,126,104,92,144};
    static constexpr int8 Melody[][16]={
        {0,-1,1,4,5,-1,4,-1,1,0,-1,7,5,4,1,-1},
        {12,7,-1,5,4,2,-1,0,7,5,4,-1,2,-1,0,-1},
        {0,-1,7,-1,3,-1,10,7,0,-1,7,10,12,-1,10,-1},
        {7,-1,-1,9,7,-1,4,-1,2,4,-1,7,9,-1,7,-1},
        {0,-1,-1,-1,7,-1,-1,5,-1,-1,3,-1,2,-1,-1,-1},
        {0,0,-1,4,7,-1,4,7,9,9,-1,7,4,2,-1,0}};
    const int32 Beat=FMath::FloorToInt(Mode->Clock()*Tempo[City]/30.f);
    if (Beat==LastBeat) return;
    LastBeat=Beat;
    if (Mode->Player() && Race::Quiet(Mode->Course(),Mode->Player()->Along)) return;
    const float Gain=Dialogue.Gain(MusicLevel)*(Hush>0?.028f:.067f);
    const int32 Note=Melody[City][Beat%16];
    if (Note>=0) if (auto* W=Wave(City==2 || City==5 ? TEXT("Beep") : TEXT("Bell")))
        UGameplayStatics::PlaySound2D(this,W,Gain,.60f*FMath::Pow(2.f,Note/12.f));
    if (Beat%4==2 && City!=4) if (auto* W=Wave(TEXT("Click")))
        UGameplayStatics::PlaySound2D(this,W,Gain*1.4f,.78f);
}
void ARaceSound::Step(float Dt)
{
    if (!Mode) return; for (auto& Q : Quiet) Q.Value -= Dt; Hush = FMath::Max(0.f, Hush - Dt);
    Dialogue.Step(Dt);
    const bool Live = !Mode->Paused(); const float Slow = UGameplayStatics::GetGlobalTimeDilation(this); const AKart* Me = Mode->Player(); const float S = SoundLevel * (Live ? 1.f : .0f);
    const bool InQuietZone = Me && Race::Quiet(Mode->Course(), Me->Along);
    Presence = FMath::FInterpTo(Presence, InQuietZone ? .18f : 1.f, Dt, 5.f);
    const float Duck = Hush > 0.f ? .55f : 1.f;
    RadioGain = FMath::FInterpTo(RadioGain, .4f * Duck * Presence, Dt, Hush > 0.f ? 18.f : 4.f);
    CityScore();
    const FVector Ear = Ears(this); auto Put = [](UAudioComponent* C, float V, float P) { if (!C) return; C->SetVolumeMultiplier(FMath::Max(V, .0001f)); C->SetPitchMultiplier(FMath::Clamp(P, .3f, 3.f)); if (V > .002f && !C->IsPlaying() && C->GetSound()) C->Play(FMath::FRand() * .5f); else if (V <= .002f && C->IsPlaying()) C->Stop(); };   // a silent loop still costs a voice
    for (int32 I = 0; I < Engines.Num() && I < Mode->Karts.Num(); ++I)
    {
        auto& E = Engines[I]; const AKart& K = *Mode->Karts[I]; const bool Mine = E.Part[0] != nullptr;
        // Before the start the drivers blip the throttle.
        float Want = FMath::Max(2300.f, K.Sim.Rpm), Load = K.Input.Throttle; if (Mode->Phase < EPhase::Race && Mode->Phase != EPhase::Menu) { const float B = K.bPlayer ? K.Input.Throttle : FMath::Max(0.f, FMath::PerlinNoise1D(Mode->PhaseTime * 2.3f + I * 7.7f)) * 1.5f; Want = 2500 + 6000 * B; Load = B; }
        if (K.Sim.Airborne() || (K.Input.Hand && Load > .3f)) Want *= 1.12f; E.Rpm += (Want - E.Rpm) * FMath::Min(1.f, Dt * (Want > E.Rpm ? 14.f : 9.f)); E.Load += (Load - E.Load) * FMath::Min(1.f, Dt * 10.f);
        for (int32 J = 0; J < 4; ++J)
        {
            if (!E.Part[J]) continue; if (!Mine && FVector::DistSquared(Ear, K.Sim.Pose.P) > 80. * 80.) { Put(E.Part[J], 0, 1); continue; } if (!Mine) E.Part[J]->SetWorldLocation(K.GetActorLocation());
            float W; if (Mine) { const float L = J ? LoopRpm[J - 1] : 0, H = J < 3 ? LoopRpm[J + 1] : 1e9f; W = E.Rpm < LoopRpm[J] ? (J ? FMath::Clamp((E.Rpm - L) / (LoopRpm[J] - L), 0.f, 1.f) : 1.f) : (J < 3 ? FMath::Clamp((H - E.Rpm) / (H - LoopRpm[J]), 0.f, 1.f) : 1.f); }
            else { const float U = FMath::Clamp((E.Rpm - 5200) / 3200, 0.f, 1.f); W = J == 1 ? 1 - U : U; }
            // Give the local motor space even with a full grid beside the camera.
            const float MotorGain = Mine ? .34f : .32f / FMath::Max(1.f, FMath::Sqrt(float(Engines.Num()-1) / 4.f));
            Put(E.Part[J], FMath::Sqrt(W) * MotorGain * (.50f + .50f * E.Load) * S * (.6f + .4f * Duck) * (.6f + .4f * Presence), E.Rpm / LoopRpm[J] * Slow);
        }
    }
    float Slip = 0, Rough = 0, V = 0, Along = 0; if (Me) { V = float(Me->Sim.V.Size()); Along = Me->Along; for (const auto& W : Me->Sim.Wheel) if (W.bGround) { Slip = FMath::Max(Slip, FMath::Sqrt(W.Slip * W.Slip + W.Side * W.Side)); Rough += GripOf(W.Surface).Rough * 160; } }
    const bool Ground = Me && !Me->Sim.Airborne() && Mode->Phase != EPhase::Menu;
    const float Speed = FMath::Min(V / 31.f, 1.2f);
    const float Surface = FMath::Min(Rough, 1.f);
    const float Motion = S * (.45f + .55f * Presence);
    Slide = FMath::FInterpTo(Slide, Ground && V > 2 ? FMath::Clamp((Slip - .85f) * .9f, 0.f, .31f) : 0.f, Dt, 15.f);
    Put(Skid, Slide * Motion, (.82f + V * .009f) * Slow);
    Put(Wind, Speed * Speed * .22f * Motion, (.7f + V * .016f) * Slow);
    Put(Road, Ground ? Speed * (.035f + .11f * Surface) * Motion : 0.f, (.65f + V * .016f) * Slow);
    Put(Rumble, Ground ? FMath::Min(V / 14.f, 1.f) * Surface * .16f * Motion : 0.f, (.6f + V * .02f) * Slow);
    // The stands are loudest at the start, at each landmark and at the flag.
    float Fans = .10f; if (Me) { const auto& C = Mode->Course(); float D = FMath::Min(Along, C.Length - Along); for (const auto& P : C.Places) D = FMath::Min(D, FMath::Abs(P.Key - Along)); Fans = .10f + .34f * FMath::Clamp(1 - D / 70.f, 0.f, 1.f); }
    Put(Crowd, Fans * S * .65f * Presence * Duck, Slow);
    Put(Ambience, (.24f - .07f * Speed) * S * Presence, 1.f);
    Song->SetVolumeMultiplier(FMath::Max(.0001f, Dialogue.Gain(MusicLevel) * (Live ? 1.f : .45f) * RadioGain));
    Song->SetPitchMultiplier(FMath::Lerp(1.f, Slow, .35f));
}
