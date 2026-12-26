#include "PreviewMode.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Misc/CommandLine.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

void APreviewMode::StartPlay()
{
#if !WITH_EDITOR
    FCommandLine::Append(TEXT(" -RaceDrive=COURSE_ID_HERE -RaceField=1 -RacePure -RaceNoHud -NoCount -nosound"));
#endif
    Super::StartPlay();
    if (auto* View = GetWorld()->GetGameViewport())
    {
        Banner = SNew(SOverlay).Visibility(EVisibility::HitTestInvisible)
            + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top).Padding(0, 40)
            [
                SNew(SBorder)
                .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
                .BorderBackgroundColor(FLinearColor(.006f, .019f, .032f, .9f))
                .Padding(FMargin(24, 10))
                [
                    SNew(STextBlock)
                    .Font(FCoreStyle::GetDefaultFontStyle("Bold", 24))
                    .ColorAndOpacity(FLinearColor(.3f, .95f, .74f))
                    .Justification(ETextJustify::Center)
                    .Text_UObject(this, &APreviewMode::Message)
                ]
            ];
        View->AddViewportWidgetContent(Banner.ToSharedRef(), 20);
    }
}

FText APreviewMode::Message() const
{
    if (Paused()) return FText::FromString(TEXT("Paused"));
    if (Phase == EPhase::Grid) return FText::FromString(TEXT("W / S   Accelerate / Brake     A / D   Steer     R   Recover"));
    if (Phase == EPhase::Count) return FText::AsNumber(FMath::Max(1, 3 - int32(PhaseTime)));
    if (Phase == EPhase::Done) return FText::FromString(TEXT("Finish"));
    if (Phase != EPhase::Race || !Player()) return FText::FromString(TEXT("Ready"));
    if (RaceClock < 1.f) return FText::FromString(TEXT("GO!"));
    const float Along = Player()->Along;
    const float Finish = Course().Length - 26.f;
    const float Speed = FMath::Abs(Player()->Sim.Forward()) * 3.6f;
    for (const auto& Place : Course().Places)
    {
        const float Ahead = FMath::Min(Place.Key, Finish) - Along;
        if (Ahead < -25.f) continue;
        const FString Label = Ahead <= 5.f ? Place.Value :
            FString::Printf(TEXT("%s   %.0f m"), *Place.Value, Ahead);
        return FText::FromString(FString::Printf(TEXT("%.0f km/h     %s"), Speed, *Label));
    }
    return FText::FromString(FString::Printf(TEXT("%.0f km/h     %.0f m to finish"),
        Speed, FMath::Max(0.f, Finish - Along)));
}

void APreviewMode::EndPlay(const EEndPlayReason::Type Why)
{
    if (Banner && GetWorld()->GetGameViewport())
        GetWorld()->GetGameViewport()->RemoveViewportWidgetContent(Banner.ToSharedRef());
    Banner.Reset();
    Super::EndPlay(Why);
}
