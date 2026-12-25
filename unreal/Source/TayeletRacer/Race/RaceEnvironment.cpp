#include "RaceEnvironment.h"
#include "Frames.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Level.h"
#include "Engine/LevelStreamingDynamic.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureCube.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/PackageName.h"
#include "RaceMode.h"
#if PLATFORM_WASM
#include <emscripten.h>
#endif

static const TCHAR* RestMap = TEXT("/Game/Race/Tayelet_Rest");
/** The page has everything the menu needs. Anything of the second download read before this is fetched twice. */
static bool PageReady()
{
#if PLATFORM_WASM
    return MAIN_THREAD_EM_ASM_INT({ return /^$|click|lifted/.test(document.body.dataset.cover || "") ? 1 : 0; }) != 0;
#else
    return true;
#endif
}

ARaceEnvironment::ARaceEnvironment()
{
    PrimaryActorTick.bCanEverTick = true;
    RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
    Sun = CreateDefaultSubobject<UDirectionalLightComponent>(TEXT("Sun")); Sun->SetupAttachment(RootComponent); Sun->SetMobility(EComponentMobility::Movable);
    Sky = CreateDefaultSubobject<USkyLightComponent>(TEXT("Sky")); Sky->SetupAttachment(RootComponent); Sky->SetMobility(EComponentMobility::Movable);
    Haze = CreateDefaultSubobject<UExponentialHeightFogComponent>(TEXT("Haze")); Haze->SetupAttachment(RootComponent);
    Grade = CreateDefaultSubobject<UPostProcessComponent>(TEXT("Grade")); Grade->SetupAttachment(RootComponent); Grade->bUnbound = true;
    Dome = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Dome")); Dome->SetupAttachment(RootComponent);
    Dome->SetCollisionEnabled(ECollisionEnabled::NoCollision); Dome->SetCastShadow(false); Dome->SetMobility(EComponentMobility::Movable);
}
void ARaceEnvironment::Set(bool bSunset)
{
    // The HDR photograph supplies the sky and all of its fill light. The sun is separate so it can cast sharp shadows,
    // and its direction is measured from the same photograph.
    const TCHAR* Name = bSunset ? TEXT("Sunset") : TEXT("Day");
    auto* Cube = LoadObject<UTextureCube>(nullptr, *FString::Printf(TEXT("/Game/Race/Sky/HDRI_%s.HDRI_%s"), Name, Name), nullptr, LOAD_NoWarn | LOAD_Quiet);
    auto* DomeMat = LoadObject<UMaterialInterface>(nullptr, *FString::Printf(TEXT("/Game/Race/Sky/M_Sky_%s.M_Sky_%s"), Name, Name), nullptr, LOAD_NoWarn | LOAD_Quiet);
    auto* Ball = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/EngineSky/SM_SkySphere.SM_SkySphere"));
    const FRotator Light = bSunset ? FRotator(-7.5f, 10.f, 0) : FRotator(-47.9f, 20.f, 0);   // the sea, and the afternoon sun, are to the west
    Sun->SetWorldRotation(Light);
    Sun->SetIntensity(bSunset ? 36000.f : 92000.f);
    Sun->SetLightColor(bSunset ? FLinearColor(1.f, .56f, .27f) : FLinearColor(1.f, .945f, .86f));
    Sun->LightSourceAngle = .6f; Sun->bAtmosphereSunLight = true;
    Sun->ContactShadowLengthInWS = true; Sun->ContactShadowLength = 22.f; Sun->ContactShadowCastingIntensity = .75f; Sun->ContactShadowNonCastingIntensity = .35f;
    Sun->SetIndirectLightingIntensity(1.f); Sun->SetVolumetricScatteringIntensity(.6f); Sun->MarkRenderStateDirty();
    if (Cube && DomeMat && Ball)
    {
        Dome->SetStaticMesh(Ball); Dome->SetMaterial(0, DomeMat); Dome->SetWorldScale3D(FVector(900.f)); Dome->SetWorldLocation(FVector(-60000, 0, -2000));
        Sky->SourceType = ESkyLightSourceType::SLS_SpecifiedCubemap; Sky->SetCubemap(Cube); Sky->SetIntensity(bSunset ? 2100.f : 14200.f); Sky->SourceCubemapAngle = bSunset ? 210.7f : 194.2f; Sky->bLowerHemisphereIsBlack = false;
    }
    else
    {
        if (!FindComponentByClass<USkyAtmosphereComponent>()) { auto* A = NewObject<USkyAtmosphereComponent>(this); A->SetupAttachment(RootComponent); A->RegisterComponent(); }
        Sky->SetRealTimeCaptureEnabled(true); Sky->SetIntensity(1.16f);
    }
    Sky->bCloudAmbientOcclusion = false; Sky->RecaptureSky();
    Haze->SetFogDensity(bSunset ? .0062f : .0031f); Haze->SetFogHeightFalloff(.11f); Haze->SetStartDistance(2500.f); Haze->SetFogMaxOpacity(.62f);
    const float Level = bSunset ? 980.f : 1850.f;
    Haze->SetFogInscatteringColor((bSunset ? FLinearColor(1.f, .60f, .44f) : FLinearColor(.62f, .80f, 1.f)) * Level);
    Haze->SetDirectionalInscatteringColor(FLinearColor(1.f, .80f, .58f) * .008f); Haze->SetDirectionalInscatteringExponent(12.f);
    Haze->SetVolumetricFog(false);
    // The dome is a photograph with its own haze in it, so the fog stops short of it.
    if (Ball) Haze->SetFogCutoffDistance(Ball->GetBounds().SphereRadius * 900.f * .55f);

    auto& P = Grade->Settings;
    #define RACE_PP(Field, Value) P.bOverride_##Field = true; P.Field = Value
    RACE_PP(AutoExposureMethod, AEM_Histogram); RACE_PP(AutoExposureMinBrightness, bSunset ? 8.f : 13.2f); RACE_PP(AutoExposureMaxBrightness, 17.f); RACE_PP(AutoExposureBias, bSunset ? .35f : .55f);
    RACE_PP(AutoExposureSpeedUp, 4.f); RACE_PP(AutoExposureSpeedDown, 2.f);
    RACE_PP(BloomMethod, BM_SOG); RACE_PP(BloomIntensity, bSunset ? .42f : .28f); RACE_PP(BloomThreshold, -1.f);
    RACE_PP(LensFlareIntensity, .08f); RACE_PP(VignetteIntensity, .28f); RACE_PP(SceneFringeIntensity, .12f);
    RACE_PP(FilmSlope, .88f); RACE_PP(FilmToe, .56f); RACE_PP(FilmShoulder, .27f); RACE_PP(FilmBlackClip, 0.f); RACE_PP(FilmWhiteClip, .04f);
    RACE_PP(WhiteTemp, bSunset ? 6900.f : 6650.f); RACE_PP(ColorSaturation, FVector4(1.06, 1.06, 1.06, 1)); RACE_PP(ColorContrast, FVector4(1.03, 1.03, 1.03, 1));
    RACE_PP(LocalExposureHighlightContrastScale, .82f); RACE_PP(LocalExposureShadowContrastScale, .78f);
    RACE_PP(MotionBlurAmount, .32f); RACE_PP(MotionBlurMax, 3.2f); RACE_PP(MotionBlurTargetFPS, 60);
    RACE_PP(DynamicGlobalIlluminationMethod, EDynamicGlobalIlluminationMethod::Lumen); RACE_PP(ReflectionMethod, EReflectionMethod::Lumen);
    RACE_PP(LumenSceneLightingQuality, 1.f); RACE_PP(LumenSceneDetail, 1.f); RACE_PP(LumenFinalGatherQuality, 1.f); RACE_PP(LumenReflectionQuality, 1.f); RACE_PP(LumenMaxTraceDistance, 14000.f);
    // Under roofs and in deep shade the traced light runs out and the road went black. A little sky gets in everywhere, as it does in life.
    RACE_PP(LumenSkylightLeaking, .06f); RACE_PP(LumenFullSkylightLeakingDistance, 1200.f);
    RACE_PP(AmbientOcclusionIntensity, .6f); RACE_PP(AmbientOcclusionRadius, 90.f);
    RACE_PP(FilmGrainIntensity, .06f); RACE_PP(Sharpen, .35f);
    #undef RACE_PP
    if (auto* C = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/City/Materials/MPC_City.MPC_City")))
    {
        Climate = GetWorld()->GetParameterCollectionInstance(C);
        Climate->SetScalarParameterValue(TEXT("Night"), 0.f); Climate->SetScalarParameterValue(TEXT("Rain"), 0.f); Climate->SetScalarParameterValue(TEXT("Wind"), .42f);
    }
}
void ARaceEnvironment::Pulse(float Speed, float Hit)
{
    auto& P = Grade->Settings; P.SceneFringeIntensity = .10f + .55f * Hit; P.VignetteIntensity = .28f + .14f * FMath::Clamp(Speed / 32.f, 0.f, 1.f);
}
void ARaceEnvironment::BeginPlay() { Super::BeginPlay(); Race::KeepFrames(); bRest = FPackageName::DoesPackageExist(RestMap); }
void ARaceEnvironment::Finish() { for (int32 I = 0; I < 4 && bRest; ++I) Bring(true); }
void ARaceEnvironment::Bring(bool bNow)
{
    const auto* Mode = GetWorld()->GetAuthGameMode<ARaceMode>(); const bool bRacing = bNow || (Mode && Mode->Phase != EPhase::Menu);
    if (!Rest)
    {
        if (!bRacing && !bWanted) { if (Clock < Asked) return; Asked = Clock + .5f; if (!PageReady()) return; }
        bool bOk = false; Rest = ULevelStreamingDynamic::LoadLevelInstance(this, RestMap, FVector::ZeroVector, FRotator::ZeroRotator, bOk); if (!Rest) { bRest = false; return; }
        Rest->SetShouldBeVisible(false);
    }
    // A race needs the road under it, so one that starts too early stands still until the city is here.
    if (bRacing) { Rest->bShouldBlockOnLoad = true; GetWorld()->FlushLevelStreaming(); }
    if (Rest->IsLevelLoaded() && !Rest->GetShouldBeVisibleFlag()) { Sort(); Rest->SetShouldBeVisible(true); if (bRacing) GetWorld()->FlushLevelStreaming(); }
    if (Rest->IsLevelVisible()) { Sort(); bRest = false; UE_LOG(LogTemp, Display, TEXT("RACE_WHOLE %.1f"), Clock); }
}
void ARaceEnvironment::Sort() const
{
    // Each course has dressing of its own. ARaceMode::ShowCourse does this for what was there when the course was chosen.
    const auto* Mode = GetWorld()->GetAuthGameMode<ARaceMode>(); if (!Mode || !Rest->GetLoadedLevel()) return; const FName Mine(*(TEXT("Only_") + Mode->Course().Id));
    for (AActor* A : Rest->GetLoadedLevel()->Actors) if (A) for (const FName& T : A->Tags) if (T.ToString().StartsWith(TEXT("Only_"))) { A->SetActorHiddenInGame(T != Mine); break; }
}
void ARaceEnvironment::Tick(float Dt)
{
    Super::Tick(Dt); Clock += Dt; if (bRest) Bring();
    if (USceneComponent* Flag=RooftopBanner.Get())
        Flag->SetRelativeRotation(FRotator(0,6.*FMath::Sin(Clock*1.7f)+2.*FMath::Sin(Clock*3.17f),0));
    for (int32 I=0;I<PrayerRows.Num();++I)
        if (USceneComponent* Row=PrayerRows[I].Get())
        {
            const float Phase=Clock*(1.59f+(I%5)*.16f)+I*2.4f;
            Row->SetRelativeRotation(FRotator(-6.f-4.1f*FMath::Sin(Phase),0,0));
        }
    if (Climate) { Climate->SetScalarParameterValue(TEXT("Clock"), Clock); Climate->SetScalarParameterValue(TEXT("SignalTime"), Clock); }
}
