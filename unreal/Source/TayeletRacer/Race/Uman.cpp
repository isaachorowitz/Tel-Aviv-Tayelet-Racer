#include "Uman.h"
#include "../Kit/StreetInstances.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Level.h"
#include "Engine/LevelStreamingDynamic.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "RaceEnvironment.h"
#include "RaceMode.h"
#include "TimerManager.h"

namespace Uman
{
    static const FVector Middle(19000., 885000., 0.);   // the town's centre, far south of the last Tel Aviv roof
    static const FLinearColor Dusk(.045f, .028f, .05f);
    static TWeakObjectPtr<ULevelStreamingDynamic> Level; static TArray<TWeakObjectPtr<AActor>> Away; static double Asked = 0; static bool bWanted = false, bVeil = false; static FTimerHandle Watch; static FDelegateHandle Later;

    static void Veil(UWorld& W, float From, float To, float Seconds, bool bHold)
    {
        if (auto* P = W.GetFirstPlayerController()) if (P->PlayerCameraManager) P->PlayerCameraManager->StartCameraFade(From, To, Seconds, Dusk, false, bHold);
    }
    static void Light(ARaceEnvironment& E)
    {
        // The sun is on the rooftops and the lamps are lit. Same photographed sky as the seafront's sunset, half as bright, so the lamps carry the street.
        E.Set(true); auto& P = E.Grade->Settings;
        E.Sun->SetWorldRotation(FRotator(-9.f, 28.f, 0)); E.Sun->SetIntensity(9000.f); E.Sun->SetLightColor(FLinearColor(1.f, .47f, .22f));
        E.Sky->SetIntensity(1700.f); E.Sky->SetLightColor(FLinearColor(.80f, .86f, 1.f));
        E.Haze->SetFogDensity(.009f); E.Haze->SetFogInscatteringColor(FLinearColor(.95f, .55f, .52f) * 420.f); E.Haze->SetStartDistance(3000.f);
        P.AutoExposureMinBrightness = 10.8f; P.AutoExposureBias = -.6f; P.BloomIntensity = .55f; P.WhiteTemp = 6500.f;
        E.Dome->SetWorldLocation(FVector(Middle.X, Middle.Y, -2000.));
    }
    /** Pieces that belong to one course are already ShowCourse's to hide. */
    static void Hide(ULevel* L)
    {
        if (!L || (Level.IsValid() && L == Level->GetLoadedLevel())) return;
        for (AActor* A : L->Actors)
        {
            if (!A || A->IsHidden() || A->Tags.Contains(TEXT("Uman")) || !(A->IsA<AStaticMeshActor>() || A->IsA<AStreetInstances>())) continue;
            if (!A->Tags.ContainsByPredicate([](const FName& T) { return T.ToString().StartsWith(TEXT("Only_")); })) { A->SetActorHiddenInGame(true); Away.Add(A); }
        }
    }
    static bool Fetch(UWorld& W)
    {
        if (!Level.IsValid()) { bool bOk = false; Level = ULevelStreamingDynamic::LoadLevelInstance(&W, TEXT("/Game/Race/Uman/Uman"), FVector::ZeroVector, FRotator::ZeroRotator, bOk); if (!bOk) UE_LOG(LogTemp, Warning, TEXT("UMAN_MISSING")); }
        if (!Level.IsValid()) return false;
        if (!Level->ShouldBeLoaded()) { Level->SetShouldBeLoaded(true); Level->SetShouldBeVisible(true); }
        return true;
    }
    bool Ready() { return !bWanted || (Level.IsValid() && Level->IsLevelVisible()); }
    void Show(ARaceEnvironment& E, bool bOn)
    {
        UWorld& W = *E.GetWorld(); if (Level.IsValid() && Level->GetWorld() != &W) { Level.Reset(); Away.Reset(); bWanted = false; }
        if (bOn) Light(E);
        if (bOn == bWanted) return;
        bWanted = bOn; W.GetTimerManager().ClearTimer(Watch); FWorldDelegates::LevelAddedToWorld.Remove(Later); Later.Reset();
        if (!bOn)
        {
            if (Level.IsValid()) { Level->SetShouldBeVisible(false); Level->SetShouldBeLoaded(false); }
            for (auto& A : Away) if (A.IsValid()) A->SetActorHiddenInGame(false);
            E.Sky->SetLightColor(FLinearColor::White);   // the one thing in Light() that ARaceEnvironment::Set leaves alone
            Away.Reset(); if (bVeil) Veil(W, 0, 0, .01f, false); bVeil = false;
            UE_LOG(LogTemp, Display, TEXT("UMAN_LEFT")); return;
        }
        // The sea, the promenade and the skyline belong to the other levels, one of which may still be on its way in the browser.
        for (ULevel* L : W.GetLevels()) Hide(L);
        Later = FWorldDelegates::LevelAddedToWorld.AddLambda([](ULevel* L, UWorld*) { if (bWanted) Hide(L); });
        Asked = FPlatformTime::Seconds();
        // The course data already carries the karts, so nothing falls while the town is read. The picture waits behind dusk.
        bVeil = true; Veil(W, 1, 1, 1.f, true);
        W.GetTimerManager().SetTimer(Watch, FTimerDelegate::CreateLambda([World = TWeakObjectPtr<UWorld>(&W)]
        {
            if (!World.IsValid()) return; const double T = FPlatformTime::Seconds() - Asked; const auto* Mode = World->GetAuthGameMode<ARaceMode>(); const bool bMenu = !Mode || Mode->Phase == EPhase::Menu;
            // Somebody going through the courses in the menu passes this one too. Nothing is fetched until they stay a moment, or start.
            if (bMenu && T < .9) return;
            if (!Fetch(*World)) { World->GetTimerManager().ClearTimer(Watch); if (bVeil) Veil(*World, 1, 0, .6f, false); bVeil = false; return; }
            // On a slow line the start waits: nobody is counted down into an empty field. In the menu the dusk gives way, so the page never looks stuck.
            if (!Ready() && Mode && (Mode->Phase == EPhase::Count || Mode->Phase == EPhase::Race)) { Level->bShouldBlockOnLoad = true; World->FlushLevelStreaming(); }
            const bool bIn = Ready();
            if (bVeil && (bIn || (bMenu && T > 6))) { Veil(*World, 1, 0, .6f, false); bVeil = false; }
            if (!bIn) return;
            UE_LOG(LogTemp, Display, TEXT("UMAN_READY %.2f s, %d pieces of Tel Aviv put away"), T, Away.Num()); World->GetTimerManager().ClearTimer(Watch);
        }), .05f, true);
    }
}
