#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "DialogueMix.h"
#include "RaceSound.generated.h"

class UAudioComponent; class USoundWave; class USoundAttenuation; class ARaceMode; class AKart;

/** Engines, tyres, wind, sea, crowd, shouts and music. Assets live in /Game/Race/Audio and a missing one is simply silent. */
UCLASS()
class TAYELETRACER_API ARaceSound : public AActor
{
    GENERATED_BODY()
public:
    ARaceSound();
    void Set(ARaceMode* InMode);
    void Step(float Dt);
    void Play(FName What, const FVector& P, float Volume, float Pitch = 1.f);
    void Flat(FName What, float Volume, float Pitch = 1.f);
    void Voice(const AKart& K, const TCHAR* Kind);
    void Music(FName What);
    float MusicLevel = .75f, SoundLevel = 1.f;
    Race::FDialogueMix Dialogue;
private:
    void CityScore();
    int32 LastBeat=-1;
    USoundWave* Wave(FName N);
    UAudioComponent* Loop(FName N, bool bFlat);
    struct FVoice { TObjectPtr<UAudioComponent> Part[4]; float Rpm = 3000, Load = 0; };
    TArray<FVoice> Engines; ARaceMode* Mode = nullptr; FName Tune; float Hush = 0;
    UPROPERTY() TMap<FName, TObjectPtr<USoundWave>> Waves;
    UPROPERTY() TArray<TObjectPtr<UAudioComponent>> Held;
    UPROPERTY() TObjectPtr<USoundAttenuation> Near;
    UPROPERTY() TObjectPtr<UAudioComponent> Skid;
    UPROPERTY() TObjectPtr<UAudioComponent> Wind;
    UPROPERTY() TObjectPtr<UAudioComponent> Ambience;
    UPROPERTY() TObjectPtr<UAudioComponent> Road;
    float Presence = 1.f, RadioGain = .4f, Slide = 0.f;
    UPROPERTY() TObjectPtr<UAudioComponent> Crowd;
    UPROPERTY() TObjectPtr<UAudioComponent> Rumble;
    UPROPERTY() TObjectPtr<UAudioComponent> Song;
    TMap<int32, float> Quiet;
};
