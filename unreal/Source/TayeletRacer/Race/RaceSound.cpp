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

// Where the picture is taken from. Further off than 80 metres nothing can be heard.
static FVector Ears(const UObject* O) { const auto* C = UGameplayStatics::GetPlayerCameraManager(O, 0); return C ? C->GetCameraLocation() / 100. : FVector::ZeroVector; }

ARaceSound::ARaceSound() { PrimaryActorTick.bCanEverTick = false; RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root")); }
USoundWave* ARaceSound::Wave(FName N)
{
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
    Mode = InMode;
    if (!Near)
    {
        Near = NewObject<USoundAttenuation>(this); auto& A = Near->Attenuation; A.bAttenuate = true; A.bSpatialize = true; A.DistanceAlgorithm = EAttenuationDistanceModel::NaturalSound; A.AttenuationShapeExtents = FVector(300); A.FalloffDistance = 6500; A.dBAttenuationAtMax = -48;
        Skid = Loop(TEXT("Skid"), true); Wind = Loop(TEXT("Wind"), true); Sea = Loop(TEXT("Sea"), true); Crowd = Loop(TEXT("Crowd"), true); Rumble = Loop(TEXT("Rumble"), true); Song = Loop(NAME_None, true); Song->bIsUISound = true;
    }
    for (auto& E : Engines) for (auto& C : E.Part) if (C) { C->Stop(); Held.Remove(C); C->DestroyComponent(); }
    Engines.Reset(); Quiet.Reset();
    for (int32 I = 0; I < Mode->Karts.Num(); ++I)
    {
        FVoice V; const bool Me = I == Mode->PlayerAt;
        for (int32 J = 0; J < 4; ++J) if (Me || J == 1 || J == 2) V.Part[J] = Loop(LoopName[J], Me);
        Engines.Add(V);
    }
}
void ARaceSound::Music(FName What) { if (Tune == What) return; Tune = What; Song->Stop(); Song->SetSound(Wave(What)); Song->SetVolumeMultiplier(MusicLevel * .5f); if (Wave(What)) Song->Play(); }
void ARaceSound::Play(FName What, const FVector& P, float V, float Pitch) { if (FVector::DistSquared(Ears(this), P) > 80. * 80.) return; if (auto* W = Wave(What)) UGameplayStatics::PlaySoundAtLocation(this, W, P * 100., V * SoundLevel, Pitch, 0, Near); }
void ARaceSound::Flat(FName What, float V, float Pitch) { if (auto* W = Wave(What)) UGameplayStatics::PlaySound2D(this, W, V * SoundLevel, Pitch); }
void ARaceSound::Voice(const AKart& K, const TCHAR* Kind)
{
    if (!Mode) return; const int32 I = Mode->Karts.IndexOfByPredicate([&](const TObjectPtr<AKart>& O) { return O.Get() == &K; });
    float& Q = Quiet.FindOrAdd(I); if (Q > 0) return;
    const FName N(*FString::Printf(TEXT("V_%s_%s"), Racers()[K.Racer].Id, Kind)); auto* W = Wave(N); if (!W) return; Q = 3.2f;
    if (K.bPlayer) { UGameplayStatics::PlaySound2D(this, W, 1.05f * SoundLevel); Hush = 1.5f; } else UGameplayStatics::SpawnSoundAttached(W, K.GetRootComponent(), NAME_None, FVector(0, 0, 90), FRotator::ZeroRotator, EAttachLocation::KeepRelativeOffset, false, 1.5f * SoundLevel, 1.f, 0, Near);
}
void ARaceSound::Step(float Dt)
{
    if (!Mode) return; for (auto& Q : Quiet) Q.Value -= Dt; Hush = FMath::Max(0.f, Hush - Dt);
    const bool Live = !Mode->Paused(); const float Slow = UGameplayStatics::GetGlobalTimeDilation(this); const AKart* Me = Mode->Player(); const float S = SoundLevel * (Live ? 1.f : .0f);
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
            Put(E.Part[J], FMath::Sqrt(W) * (Mine ? .34f : .62f) * (.50f + .50f * E.Load) * S, E.Rpm / LoopRpm[J] * Slow);
        }
    }
    float Slip = 0, Rough = 0, V = 0, Along = 0; if (Me) { V = float(Me->Sim.V.Size()); Along = Me->Along; for (const auto& W : Me->Sim.Wheel) if (W.bGround) { Slip = FMath::Max(Slip, FMath::Sqrt(W.Slip * W.Slip + W.Side * W.Side)); Rough += GripOf(W.Surface).Rough * 160; } }
    const bool Racing = Me && Mode->Phase != EPhase::Menu; Put(Skid, Racing && V > 2 ? FMath::Clamp((Slip - .85f) * .9f, 0.f, .42f) * S : 0, (.82f + V * .009f) * Slow); Put(Wind, FMath::Square(FMath::Min(V / 31.f, 1.2f)) * .40f * S, (.7f + V * .016f) * Slow); Put(Rumble, FMath::Min(V / 14.f, 1.f) * FMath::Min(Rough, 1.f) * .22f * S, (.6f + V * .02f) * Slow);
    // The stands are loudest at the start, at each landmark and at the flag.
    float Fans = .10f; if (Me) { const auto& C = Mode->Course(); float D = FMath::Min(Along, C.Length - Along); for (const auto& P : C.Places) D = FMath::Min(D, FMath::Abs(P.Key - Along)); Fans = .10f + .34f * FMath::Clamp(1 - D / 70.f, 0.f, 1.f); }
    Put(Crowd, Fans * S, Slow); Put(Sea, Mode->Course().Id == TEXT("uman") ? 0.f : .20f * S, 1); Song->SetVolumeMultiplier(FMath::Max(.0001f, MusicLevel * (Live ? 1.f : .45f) * (Hush > 0 ? .22f : .40f))); Song->SetPitchMultiplier(FMath::Lerp(1.f, Slow, .35f));
}
