// Editor runs only. -RaceRidePictures=<folder> stands racers 9 to 15 on the course one after another and photographs each
// with its rider and nothing else, for the menu tiles that scripts/race/ride_pictures.sh crops.
#include "Components/PointLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Engine/TextureRenderTarget2D.h"
#include "ImageUtils.h"
bool ARaceMode::RidePictures()
{
    static FString To; static const bool bOn = FParse::Value(FCommandLine::Get(), TEXT("RaceRidePictures="), To); if (!bOn) return false;
    static int32 Now = 8; static float Since = 0; static USceneCaptureComponent2D* Eye = nullptr; static UTextureRenderTarget2D* Film = nullptr; static TArray<UPointLightComponent*> Lamps; constexpr int32 N = 1024;
    if (!World3D->Whole()) return true;
    if (!Eye)
    {
        Film = NewObject<UTextureRenderTarget2D>(this); Film->AddToRoot(); Film->ClearColor = FLinearColor(0, 0, 0, 1); Film->InitCustomFormat(N, N, PF_FloatRGBA, true);
        Eye = NewObject<USceneCaptureComponent2D>(this); Eye->AddToRoot(); Eye->RegisterComponent(); Eye->TextureTarget = Film; Eye->CaptureSource = SCS_SceneColorHDR; Eye->PrimitiveRenderMode = ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
        // A studio of three lamps, so bright beside the sun that every course and hour gives the same picture.
        for (const auto& [Strength, Hue] : {TPair<float, FLinearColor>(9e4f, FLinearColor(1, .95f, .86f)), TPair<float, FLinearColor>(4.5e4f, FLinearColor(.80f, .91f, 1)), TPair<float, FLinearColor>(5e4f, FLinearColor(1, .86f, .70f))}) { auto* L = NewObject<UPointLightComponent>(Camera); L->AddToRoot(); L->SetMobility(EComponentMobility::Movable); L->RegisterComponent(); L->bUseInverseSquaredFalloff = false; L->LightFalloffExponent = .01f; L->SetAttenuationRadius(3000); L->SetIntensity(Strength); L->SetLightColor(Hue); L->SetCastShadows(false); L->SetSpecularScale(.2f); Lamps.Add(L); }   // on the camera, as the game mode itself is hidden and so would they be
        Eye->bCaptureEveryFrame = Eye->bCaptureOnMovement = false; Eye->FOVAngle = 15; Eye->ShowFlags.SetFog(false); Eye->ShowFlags.SetAtmosphere(false); Eye->ShowFlags.SetVolumetricFog(false);
    }
    auto Next = [&] { Since = 0; if (++Now > 15) { UE_LOG(LogTemp, Display, TEXT("RIDE_PICTURES_DONE")); FPlatformMisc::RequestExit(false); return; } FRaceSetup S = Setup; S.Racer = Now; Preview(S); };
    if (Now < 9) { Next(); return true; }
    Since += FApp::GetDeltaTime(); if (Now > 15 || Since < 3.f || FAssetCompilingManager::Get().GetNumRemainingAssets()) return true;
    AKart* K = Player(); const FTransform T = K->GetActorTransform(); const FVector P = T.GetLocation() + FVector(0, 0, 105), D = (T.Rotator() + FRotator(0, 26, 0)).Vector();
    const FVector At = P + D * 900 + FVector(0, 0, 130); Eye->SetWorldLocationAndRotation(At, (P - At).Rotation()); { const FVector Aside(-D.Y, D.X, 0); Lamps[0]->SetWorldLocation(P + D * 500 + Aside * 350 + FVector(0, 0, 500)); Lamps[1]->SetWorldLocation(P + D * 600 - Aside * 500 + FVector(0, 0, 80)); Lamps[2]->SetWorldLocation(P - D * 400 - Aside * 300 + FVector(0, 0, 450)); } Eye->ShowOnlyActors = {K}; TArray<AActor*> With; K->GetAttachedActors(With); for (AActor* A : With) Eye->ShowOnlyActors.Add(A); Eye->CaptureScene(); FlushRenderingCommands();
    TArray<FFloat16Color> Raw; Film->GameThread_GetRenderTargetResource()->ReadFloat16Pixels(Raw); if (Raw.Num() != N * N) { UE_LOG(LogTemp, Error, TEXT("no picture of racer %d"), Now); Next(); return true; }
    // Exposed for the subject: its bright parts end up just under white.
    TArray<float> Light; for (const auto& C : Raw) if (C.A.GetFloat() < .5f) Light.Add(FMath::Max3(C.R.GetFloat(), C.G.GetFloat(), C.B.GetFloat())); Light.Sort(); const float Gain = Light.Num() ? 1.05f / FMath::Max(1e-6f, Light[Light.Num() * 9 / 10]) : 1.f;
    TArray<FColor> Out; Out.Reserve(N * N); auto Tone = [Gain](float V) { V = FMath::Max(0.f, V * Gain); return FMath::Clamp(V * (2.51f * V + .03f) / (V * (2.43f * V + .59f) + .14f), 0.f, 1.f); };
    for (const auto& C : Raw) { FColor Q = FLinearColor(Tone(C.R.GetFloat()), Tone(C.G.GetFloat()), Tone(C.B.GetFloat())).ToFColorSRGB(); Q.A = uint8(255 * FMath::Clamp(1 - C.A.GetFloat(), 0.f, 1.f)); Out.Add(Q); }
    TArray64<uint8> Png; FImageUtils::PNGCompressImageArray(N, N, Out, Png); FFileHelper::SaveArrayToFile(Png, *(To / FString::Printf(TEXT("ride_%d.png"), Now))); UE_LOG(LogTemp, Display, TEXT("RIDE_PICTURE %d subject=%d"), Now, Light.Num()); Next(); return true;
}
