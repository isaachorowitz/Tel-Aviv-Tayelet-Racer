#pragma once
#include "CoreMinimal.h"
#include "Fonts/SlateFontInfo.h"
#include "Widgets/SCompoundWidget.h"

class ARaceMode; struct FSlateBrush;

/** Everything drawn over the race: menu, countdown, race readout, pause, results and the picture card. Laid out on a 1920 by 1080 page. */
class SRaceHud : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SRaceHud) {} SLATE_ARGUMENT(ARaceMode*, Mode) SLATE_END_ARGS()
    void Construct(const FArguments& A);
    void Forget() { Mode = nullptr; }
    void Press(int32 R, int32 C) { Act(R, C); }
    virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& Geo, const FSlateRect& Cull, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const override;
    virtual void Tick(const FGeometry& Geo, const double Now, const float Dt) override;
    virtual FReply OnMouseButtonDown(const FGeometry& Geo, const FPointerEvent& E) override;
    virtual FReply OnMouseMove(const FGeometry& Geo, const FPointerEvent& E) override;
    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(1920, 1080); }
    virtual bool SupportsKeyboardFocus() const override { return false; }
private:
    struct FHot { FSlateRect R; int32 Row, Choice; };
    struct FPage;
    void Menu(FPage& P) const; void Race(FPage& P) const; void PauseCard(FPage& P) const; void Results(FPage& P) const; void Card(FPage& P) const; void TallCard(FPage& P) const; void Logo(FPage& P, float X, float Y, float Px) const; void Mess(FPage& P) const; void Keys(FPage& P, float X, float Y) const;
    void Act(int32 Row, int32 Choice); void Turn(int32 By); int32 Rows() const; void Refresh(); bool Showing() const;
    int32 Screen() const;   // 0 race, 1 menu, 2 pause, 3 results, 4 card
    const FSlateBrush* Pic(const FString& Name) const;
    ARaceMode* Mode = nullptr; int32 Row = 0, Was = -1; uint64 Read = 0; float Since = 0, Tapped = 0, Saved = 0, CardAt = 0; bool bCard = false, bStick = false; int32 LastRank = 0; float RankPop = 0; FString Beach; float ZoneAt = 0;
    mutable TArray<FHot> Hot; mutable TMap<FString, TSharedPtr<FSlateBrush>> Pics;
};
