#include "RaceHud.h"
#include "Balagan.h"
#include "Counter.h"
#include "Brushes/SlateImageBrush.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Engine/Texture2D.h"
#include "Fonts/FontCache.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformProcess.h"
#include "ImageUtils.h"
#include "Kart.h"
#include "Page.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Engine/GameViewportClient.h"
#include "RaceMode.h"
#include "RaceSound.h"
#include "Rendering/DrawElements.h"
#include "Rendering/SlateRenderer.h"
#include "UnrealClient.h"

using namespace Race;
namespace
{
    FLinearColor Hex(uint32 C, float A = 1) { FLinearColor L = FLinearColor::FromSRGBColor(FColor(C >> 16 & 255, C >> 8 & 255, C & 255)); L.A = A; return L; }
    // Colours of the place: deep evening sea, wet sand, terracotta, lifeguard yellow, shallow water.
    const FLinearColor Ink = Hex(0x082A36), Deep = Hex(0x0F4252), Sand = Hex(0xFFF1D6), Coral = Hex(0xFF5B38), Sun = Hex(0xFFC93C), Lagoon = Hex(0x25C2B5), Red = Hex(0xE8302A);
    FLinearColor Fade(FLinearColor C, float A) { C.A *= A; return C; }
    bool Rtl(const FString& S) { for (TCHAR C : S) if (C >= 0x590 && C < 0x600) return true; return false; }
#if PLATFORM_WASM
    // The browser engine has no right-to-left layout, so Hebrew is put in the order it is drawn, with numbers and Latin words turned back.
    FString Drawn(const FString& S)
    {
        FString R = S.Reverse(); auto Plain = [](TCHAR C) { return FChar::IsDigit(C) || (C < 0x590 && FChar::IsAlpha(C)); };
// A run goes on over the spaces and marks between two Latin words, up to the last letter or digit before Hebrew.
        for (int32 I = 0; I < R.Len(); ++I) { if (!Plain(R[I])) continue; int32 End = I; for (int32 J = I; J < R.Len() && (R[J] < 0x590 || R[J] > 0x5FF); ++J) if (Plain(R[J])) End = J; for (int32 A = I, B = End; A < B; ++A, --B) Swap(R[A], R[B]); I = End; }
        return R;
    }
#else
    const FString& Drawn(const FString& S) { return S; }
#endif
    FString Clock(float T) { const int32 C = FMath::RoundToInt(FMath::Max(T, 0.f) * 100); return FString::Printf(TEXT("%d:%02d.%02d"), C / 6000, C / 100 % 60, C % 100); }
    const TCHAR* Nth(int32 N) { return N == 1 ? TEXT("st") : N == 2 ? TEXT("nd") : N == 3 ? TEXT("rd") : TEXT("th"); }
    float Pop(float T) { T = FMath::Clamp(T, 0.f, 1.f); const float U = T - 1; return 1 + 2.4f * U * U * U + 1.4f * U * U; }
    const TCHAR* CourseName[] = {TEXT("Boardwalk"), TEXT("Street"), TEXT("Sea to Street")};
}
struct SRaceHud::FPage
{
    const FGeometry& G; FSlateWindowElementList& Out; int32 L; float S; FVector2f O, Size;
    FVector2f At(float X, float Y) const { return O + FVector2f(X, Y) * S; }
    static FSlateFontInfo Font(float Px, bool Heavy, float Edge = 0)
    {
        static const FString Dir = FPaths::ProjectContentDir() / TEXT("Survey/Fonts/"); FSlateFontInfo F(Dir + (Heavy ? TEXT("Rubik760.ttf") : TEXT("Rubik620.ttf")), FMath::Clamp(Px * .75f, 1.f, 900.f));
        if (Edge > 0) { F.OutlineSettings.OutlineSize = FMath::Max(1, FMath::RoundToInt(Edge)); F.OutlineSettings.OutlineColor = Fade(Ink, .92f); } return F;
    }
    float Wide(const FString& T, float Px, bool Heavy) const { return FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(T, Font(Px, Heavy)).X; }
    void Text(const FString& T, float X, float Y, float Px, const FLinearColor& C, bool Heavy = true, float Align = 0, float Edge = 0) const
    {
        // Y is the middle of the line. Align 0 left, 0.5 centre, 1 right.
        if (T.IsEmpty()) return; FSlateFontInfo F = Font(Px * S, Heavy, Edge * S); F.OutlineSettings.OutlineColor.A *= C.A; auto R = FSlateApplication::Get().GetRenderer(); const auto M = R->GetFontMeasureService()->Measure(T, F);
        const FVector2f P = At(X, Y) - FVector2f(M.X * Align, M.Y * .5f); const auto PG = G.ToPaintGeometry(FVector2f(M.X, M.Y), FSlateLayoutTransform(P));
        if (Rtl(T)) { auto Q = R->GetFontCache()->ShapeBidirectionalText(Drawn(T), F, G.Scale, TextBiDi::ETextDirection::RightToLeft, ETextShapingMethod::FullShaping); FSlateDrawElement::MakeShapedText(Out, L, PG, Q, ESlateDrawEffect::None, C, F.OutlineSettings.OutlineColor); }
        else FSlateDrawElement::MakeText(Out, L, PG, T, F, ESlateDrawEffect::None, C);
    }
    void Box(float X, float Y, float W, float H, const FLinearColor& C, float Rad = 14) const
    {
        static TMap<int32, TSharedPtr<FSlateRoundedBoxBrush>> B; auto& Q = B.FindOrAdd(int32(Rad * S)); if (!Q) Q = MakeShared<FSlateRoundedBoxBrush>(FLinearColor::White, Rad * S);
        FSlateDrawElement::MakeBox(Out, L, G.ToPaintGeometry(FVector2f(W, H) * S, FSlateLayoutTransform(At(X, Y))), Q.Get(), ESlateDrawEffect::None, C);
    }
    void Ring(float X, float Y, float W, float H, const FLinearColor& C, float Rad, float T) const
    {
        const FSlateRoundedBoxBrush B(FLinearColor::Transparent, Rad * S, C, T * S); FSlateDrawElement::MakeBox(Out, L, G.ToPaintGeometry(FVector2f(W, H) * S, FSlateLayoutTransform(At(X, Y))), &B, ESlateDrawEffect::None, FLinearColor(1, 1, 1, 0));
    }
    void Image(const FSlateBrush* B, float X, float Y, float W, float H, const FLinearColor& C = FLinearColor::White, float Turn = 0) const
    {
        if (!B) return; const auto PG = G.ToPaintGeometry(FVector2f(W, H) * S, FSlateLayoutTransform(At(X, Y)));
        if (Turn) FSlateDrawElement::MakeRotatedBox(Out, L, PG, B, ESlateDrawEffect::None, Turn, TOptional<FVector2f>(), FSlateDrawElement::RelativeToElement, C); else FSlateDrawElement::MakeBox(Out, L, PG, B, ESlateDrawEffect::None, C);
    }
    void Line(const TArray<FVector2f>& P, const FLinearColor& C, float W) const { TArray<FVector2f> Q; for (const auto& A : P) Q.Add(At(A.X, A.Y)); FSlateDrawElement::MakeLines(Out, L, G.ToPaintGeometry(), Q, ESlateDrawEffect::None, C, true, W * S); }
    /** The promenade's own wave, three strands. */
    void Wave(float X, float Y, float W, float T, float A) const
    {
        const FLinearColor C[] = {Coral, Sun, Lagoon};
        for (int32 K = 0; K < 3; ++K) { TArray<FVector2f> P; for (float U = 0; U <= W; U += 6) P.Add({X + U, Y + K * 9 + FMath::Sin(U * .042f + T * 1.6f - K * .35f) * 6.5f}); Line(P, Fade(C[K], A), 5); }
    }
    void Sweep(float X, float W, const FLinearColor& A, const FLinearColor& B) const { TArray<FSlateGradientStop> T; T.Add({FVector2f(0, 0), A}); T.Add({FVector2f(W * .55f * S, 0), FMath::Lerp(A, B, .28f)}); T.Add({FVector2f(W * S, 0), B}); FSlateDrawElement::MakeGradient(Out, L, G.ToPaintGeometry(FVector2f(W * S, Size.Y), FSlateLayoutTransform(FVector2f(O.X + X * S, 0))), T, Orient_Vertical, ESlateDrawEffect::None); }
};
const FSlateBrush* SRaceHud::Pic(const FString& Name) const
{
    if (auto* F = Pics.Find(Name)) return F->Get();
    TSharedPtr<FSlateBrush> B; if (UTexture2D* T = FImageUtils::ImportFileAsTexture2D(FPaths::ProjectContentDir() / TEXT("Survey/UI") / (Name + TEXT(".png")))) { T->AddToRoot(); B = MakeShared<FSlateImageBrush>(T, FVector2f(T->GetSizeX(), T->GetSizeY())); }
    Pics.Add(Name, B); return B.Get();
}
void SRaceHud::Construct(const FArguments& A) { Mode = A._Mode; SetCanTick(true); SetVisibility(EVisibility::Visible); }
int32 SRaceHud::Screen() const { return !Mode ? 0 : Mode->Phase == EPhase::Menu ? 1 : Mode->Paused() ? 2 : Mode->Phase == EPhase::Done && Mode->PhaseTime > 2.4f ? (bCard ? 4 : 3) : 0; }
int32 SRaceHud::Rows() const { const int32 S = Screen(); return S == 1 ? (PLATFORM_WASM ? 6 : 7) : S == 2 ? 5 : S == 3 ? 3 : 0; }
void SRaceHud::Refresh() { FRaceSetup S = Mode->Setup; Mode->Preview(S); }
void SRaceHud::Turn(int32 By)
{
    auto& S = Mode->Setup; const int32 K = Screen(); Mode->Audio->Flat(TEXT("Tick"), .5f);
    if (K == 1)
    {
        if (Row == 0) S.Course = (S.Course + By + Mode->Courses.Num()) % Mode->Courses.Num(); else if (Row == 1) S.bBalagan = !S.bBalagan; else if (Row == 2) S.Racer = (S.Racer + By + 8) % 8; else if (Row == 3) S.bSunset = !S.bSunset; else if (Row == 4) S.Level = (S.Level + By + 3) % 3; else return;
        if (Row == 0 || Row == 2 || Row == 3) Refresh();
    }
    if (K == 2) { if (Row == 2) Mode->Audio->MusicLevel = FMath::Clamp(Mode->Audio->MusicLevel + By * .1f, 0.f, 1.f); if (Row == 3) Mode->Audio->SoundLevel = FMath::Clamp(Mode->Audio->SoundLevel + By * .1f, 0.f, 1.f); }
}
void SRaceHud::Act(int32 R, int32 C)
{
    auto& S = Mode->Setup; const int32 K = Screen(); Row = R; Tapped = 1; UE_LOG(LogTemp, Display, TEXT("RACE_MENU screen=%d row=%d choice=%d"), K, R, C); Mode->Audio->Flat(TEXT("Click"), .6f);
    if (K == 1)
    {
        if (R == 5) { Mode->Begin(S); return; } if (R == 6) { FPlatformMisc::RequestExit(false); return; } if (C < 0) { Turn(1); return; }
        const bool Look = (R == 0 && S.Course != C) || (R == 2 && S.Racer != C) || (R == 3 && S.bSunset != (C == 1));
        if (R == 0) S.Course = C; if (R == 1) S.bBalagan = C == 0; if (R == 2) S.Racer = C; if (R == 3) S.bSunset = C == 1; if (R == 4) S.Level = C; if (Look) Refresh();
    }
    else if (K == 2)
    {
        if (R == 0) Mode->Pause(false); if (R == 1) { Mode->Pause(false); Mode->Restart(); } if (R == 4) Mode->ToMenu();
        if (C >= 0) { if (R == 2) Mode->Audio->MusicLevel = C * .1f; if (R == 3) Mode->Audio->SoundLevel = C * .1f; }
    }
    else if (K == 3) { if (R == 0) Mode->Restart(); if (R == 1) { bCard = true; CardAt = 0; } if (R == 2) Mode->ToMenu(); }
}
void SRaceHud::Tick(const FGeometry& Geo, const double Now, const float Dt)
{
    SCompoundWidget::Tick(Geo, Now, Dt); if (!Mode || !Mode->GetWorld()) return; Since += Dt; Tapped = FMath::Max(0.f, Tapped - Dt * 6); Saved = FMath::Max(0.f, Saved - Dt); RankPop = FMath::Max(0.f, RankPop - Dt * 2.4f);
    ZoneAt = FMath::Max(0.f, ZoneAt - Dt); if (auto* K = Mode->Player(); K && Mode->Phase >= EPhase::Count && Mode->Phase <= EPhase::Race) if (const FString Z = Mode->Course().Place(K->Along); Z != Beach) { Beach = Z; ZoneAt = 3.6f; }
    if (auto* K = Mode->Player(); K && Mode->Phase == EPhase::Race) { if (LastRank && K->Rank != LastRank) RankPop = 1; LastRank = K->Rank; }
    const int32 S = Screen(); if (S != Was) { Was = S; Since = 0; Row = S == 1 ? 5 : 0; Hot.Reset(); }
    SetVisibility(S && S < 4 ? EVisibility::Visible : EVisibility::HitTestInvisible);
    auto* PC = Mode->GetWorld()->GetFirstPlayerController(); if (!PC) return; const bool Pointer = S && S < 4; if (PC->bShowMouseCursor != Pointer) PC->bShowMouseCursor = Pointer;
    // The screen can be drawn twice in one frame, and a key press must count once.
    const bool bFresh = Read != GFrameCounter; Read = GFrameCounter;
    auto Hit = [PC, bFresh](std::initializer_list<FKey> K) { if (!bFresh) return false; for (const FKey& X : K) if (PC->WasInputKeyJustPressed(X)) return true; return false; };
    if (S == 4)
    {
        CardAt += Dt;
#if PLATFORM_WASM
        // The browser gets one picture, as a download.
        if (CardAt > .35f && CardAt - Dt <= .35f)
        {
            static FDelegateHandle Shot; auto& D = UGameViewportClient::OnScreenshotCaptured(); if (Shot.IsValid()) D.Remove(Shot);
            Shot = D.AddLambda([](int32 Wd, int32 H, const TArray<FColor>& All)
            {
                TArray<FColor> Whole = All; for (FColor& C : Whole) C.A = 255;
                TArray64<uint8> Png; FImageUtils::PNGCompressImageArray(Wd, H, Whole, Png); Page::Keep(TEXT("Tayelet Racer.png"), Png); UGameViewportClient::OnScreenshotCaptured().Remove(Shot); Shot.Reset();
            });
            FScreenshotRequest::RequestScreenshot(TEXT("card"), true, false);
        }
        if (CardAt > 1.2f) { bCard = false; Saved = 4; Was = 3; }
        return;
#else
        if (CardAt > .35f && CardAt - Dt <= .35f)
        {
            const FString Dir = Mode->Album.IsEmpty() ? FPaths::Combine(FPlatformProcess::UserHomeDir(), TEXT("Pictures/Tayelet Racer")) : Mode->Album; IFileManager::Get().MakeDirectory(*Dir, true);
            FScreenshotRequest::RequestScreenshot(Dir / FString::Printf(TEXT("Tayelet Racer %s.png"), *FDateTime::Now().ToString(TEXT("%Y-%m-%d %H.%M.%S"))), true, false);
        }
        // Then the same moment upright, for a phone: the middle nine sixteenths of the screen.
        Mode->bTall = CardAt > .8f;
        if (CardAt > 1.7f && CardAt - Dt <= 1.7f)
        {
            const FString Dir = Mode->Album.IsEmpty() ? FPaths::Combine(FPlatformProcess::UserHomeDir(), TEXT("Pictures/Tayelet Racer")) : Mode->Album; const FString To = Dir / FString::Printf(TEXT("Tayelet Racer %s upright.png"), *FDateTime::Now().ToString(TEXT("%Y-%m-%d %H.%M.%S")));
            static FDelegateHandle Grab; auto& D = UGameViewportClient::OnScreenshotCaptured(); if (Grab.IsValid()) D.Remove(Grab);
            Grab = D.AddLambda([To](int32 W, int32 H, const TArray<FColor>& All)
            {
                const int32 Wd = FMath::Min(W, FMath::RoundToInt(H * 9.f / 16.f)), X0 = (W - Wd) / 2; TArray<FColor> Part; Part.Reserve(Wd * H); for (int32 Y = 0; Y < H; ++Y) for (int32 X = 0; X < Wd; ++X) { FColor C = All[Y * W + X0 + X]; C.A = 255; Part.Add(C); }
                TArray64<uint8> Png; FImageUtils::PNGCompressImageArray(Wd, H, Part, Png); FFileHelper::SaveArrayToFile(Png, *To); UGameViewportClient::OnScreenshotCaptured().Remove(Grab); Grab.Reset();
            });
            FScreenshotRequest::RequestScreenshot(TEXT("upright"), true, false);
        }
        if (CardAt > 2.3f) { bCard = false; Mode->bTall = false; Saved = 4; Was = 3; } return;
#endif
    }
    if (Hit({EKeys::Escape, EKeys::P, EKeys::Gamepad_Special_Right})) { if (S == 2) Mode->Pause(false); else if (S == 0) Mode->Pause(true); return; }
    if (!S || Since < .12f) return;
    const float Y = PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftY), X = PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftX); const bool Push = FMath::Max(FMath::Abs(X), FMath::Abs(Y)) > .6f, First = Push && !bStick; bStick = Push;
    const int32 V = (Hit({EKeys::Down, EKeys::S, EKeys::Gamepad_DPad_Down}) || (First && Y < -.6f)) - (Hit({EKeys::Up, EKeys::W, EKeys::Gamepad_DPad_Up}) || (First && Y > .6f)), H = (Hit({EKeys::Right, EKeys::D, EKeys::Gamepad_DPad_Right}) || (First && X > .6f)) - (Hit({EKeys::Left, EKeys::A, EKeys::Gamepad_DPad_Left}) || (First && X < -.6f));
    if (V || H) UE_LOG(LogTemp, Display, TEXT("RACE_MENU screen=%d row=%d down=%d right=%d"), S, Row, V, H);
    if (V) { Row = (Row + V + Rows()) % Rows(); Mode->Audio->Flat(TEXT("Tick"), .5f); } if (H) { if (S == 3) { Row = (Row + H + 3) % 3; Mode->Audio->Flat(TEXT("Tick"), .5f); } else Turn(H); }
    if (Hit({EKeys::Enter, EKeys::SpaceBar, EKeys::Gamepad_FaceButton_Bottom})) Act(Row, -1);
}
FReply SRaceHud::OnMouseButtonDown(const FGeometry& Geo, const FPointerEvent& E)
{
    const FVector2D P = Geo.AbsoluteToLocal(E.GetScreenSpacePosition()); for (int32 I = Hot.Num() - 1; I >= 0; --I) if (Hot[I].R.ContainsPoint(P)) { const auto H = Hot[I]; if (Mode) Act(H.Row, H.Choice); return FReply::Handled(); } return Screen() ? FReply::Handled() : FReply::Unhandled();
}
FReply SRaceHud::OnMouseMove(const FGeometry& Geo, const FPointerEvent& E) { if (E.GetCursorDelta().IsNearlyZero()) return FReply::Unhandled(); const FVector2D P = Geo.AbsoluteToLocal(E.GetScreenSpacePosition()); for (const auto& H : Hot) if (H.R.ContainsPoint(P)) { Row = H.Row; break; } return FReply::Unhandled(); }

int32 SRaceHud::OnPaint(const FPaintArgs& Args, const FGeometry& Geo, const FSlateRect& Cull, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const
{
    if (!Mode || !Mode->Courses.Num()) return Layer; const FVector2f Z = Geo.GetLocalSize(); const float S = FMath::Min(Z.X / 1920.f, Z.Y / 1080.f);
    FPage P{Geo, Out, Layer + 1, S, FVector2f((Z.X - 1920 * S) * .5f, (Z.Y - 1080 * S) * .5f), Z}; Hot.Reset(); Mess(P); P.L += 4;
    switch (Screen()) { case 1: Menu(P); break; case 2: PauseCard(P); break; case 3: Results(P); break; case 4: if (Mode->bTall) TallCard(P); else Card(P); break; default: Race(P); } return P.L + 8;
}
void SRaceHud::Menu(FPage& P) const
{
    const auto& S = Mode->Setup; const float T = Since, In = FMath::Clamp(T * 3, 0.f, 1.f); auto Zone = [&](float X, float Y, float W, float H, int32 R, int32 C) { const FVector2f A = P.At(X, Y), B = P.At(X + W, Y + H); Hot.Add({FSlateRect(A.X, A.Y, B.X, B.Y), R, C}); };
    { FPage Q = P; Q.O.X = 0; Q.Sweep(0, 1180 + P.O.X / P.S, Fade(Ink, .93f), Fade(Ink, 0)); if (const float W = Mode->GetWorld()->GetTimeSeconds(); W < 1.9f) { const FLinearColor C = Fade(Ink, FMath::Clamp((1.9f - W) * 2, 0.f, 1.f)); Q.Sweep(0, P.Size.X / P.S * 1.02f, C, C); } } ++P.L; const float X = 96;
    Logo(P, X, 158, 92); P.Wave(X, 224, 680, Since, In);
    float Y = 300; auto Label = [&](const TCHAR* L, int32 R) { P.Text(L, X, Y, 24, Row == R ? Sun : Fade(Sand, .72f), false); };
    auto Seg = [&](int32 R, TArrayView<const TCHAR* const> Names, int32 On, float W) {
        // Each choice gets the room its label needs, and the spare width is shared out.
        P.Box(X + 150, Y - 28, 530, 56, Fade(Deep, .85f), 28); if (Row == R) P.Ring(X + 150, Y - 28, 530, 56, Sun, 28, 3); ++P.L; TArray<float> C; float Sum = 0; for (const TCHAR* N : Names) { C.Add(P.Wide(N, 25, true)); Sum += C.Last(); }
        const float Spare = (530.f - Sum) / Names.Num(); float A = X + 150;
        for (int32 I = 0; I < Names.Num(); ++I) { const float B = C[I] + Spare; if (I == On) P.Box(A + 5, Y - 23, B - 10, 46, Sand, 23); Zone(A, Y - 28, B, 56, R, I); ++P.L; P.Text(Names[I], A + B * .5f, Y, 25, I == On ? Ink : Sand, true, .5f); --P.L; A += B; } --P.L; };
    static const TCHAR* Modes[] = {TEXT("Balagan"), TEXT("Simulation")}; static const TCHAR* Hours[] = {TEXT("Day"), TEXT("Sunset")}; static const TCHAR* Levels[] = {TEXT("Easy"), TEXT("Normal"), TEXT("Hard")};
    Label(TEXT("Course"), 0); Seg(0, CourseName, S.Course, 0); Y += 76; Label(TEXT("Mode"), 1); Seg(1, Modes, S.bBalagan ? 0 : 1, 0); Y += 76 + 40;
    Label(TEXT("Racer"), 2); const float W = 125;
    for (int32 I = 0; I < 8; ++I)
    {
        const float A = X + 150 + I % 4 * (W + 10), B = Y - 58 + I / 4 * (W + 10); const bool On = S.Racer == I; P.Box(A, B, W, W, On ? Sand : Fade(Racers()[I].Paint * .55f + Deep * .45f, .95f), 18); if (On) P.Ring(A - 4, B - 4, W + 8, W + 8, Row == 2 ? Sun : Coral, 21, 5);
        ++P.L; P.Image(Pic(FString(TEXT("Face_")) + Racers()[I].Id), A + 4, B + 3, W - 8, W - 3); --P.L; Zone(A, B, W + 10, W + 10, 2, I);
    }
    Y += 58 + W + 10 + 28 + 26; Label(TEXT("Light"), 3); Seg(3, Hours, S.bSunset, 0); Y += 76; Label(TEXT("Rivals"), 4); Seg(4, Levels, S.Level, 0); Y += 62;
    const float K = Row == 5 ? 1.f : 0.f, Go = PLATFORM_WASM ? 680 : 500; P.Box(X, Y, Go, 92, Row == 5 ? Coral : Fade(Coral, .92f), 46); if (K) P.Ring(X - 5, Y - 5, Go + 10, 102, Sun, 51, 5); P.Text(TEXT("Start Race"), X + Go / 2, Y + 45, 42, Hex(0x2A0D04), true, .5f); Zone(X, Y, Go, 92, 5, -1);
    if (!PLATFORM_WASM) { P.Box(X + 516, Y, 164, 92, Fade(Deep, .85f), 46); if (Row == 6) P.Ring(X + 511, Y - 5, 174, 102, Sun, 51, 5); P.Text(TEXT("Quit"), X + 598, Y + 45, 30, Sand, true, .5f); Zone(X + 516, Y, 164, 92, 6, -1); }
    if (const int32 N = Counter::Now(); N > 1) { const FString Tx = FString::Printf(TEXT("%s Playing Now"), *FText::AsNumber(N).ToString()); const float Wd = P.Wide(Tx, 28, true) + 86; P.Box(1864 - Wd, 48, Wd, 58, Fade(Ink, .80f), 29); ++P.L; P.Box(1864 - Wd + 26, 70, 14, 14, Lagoon, 7); P.Text(Tx, 1836, 77, 28, Sand, true, 1); }
    // Who and where, beside the kart.
    const auto& R = Racers()[S.Racer]; const auto& C = Mode->Course(); const float Rx = 1824; const FString Said = FString::Printf(TEXT("\u201C%s\u201D"), R.Line);
    { const float Wd = FMath::Max(P.Wide(R.Name, 62, true), P.Wide(Said, 28, false)) + 80; P.Box(Rx + 40 - Wd, 764, Wd, 250, Fade(Ink, .80f), 34); ++P.L; }
    P.Text(R.Name, Rx, 862, 62, Sand, true, 1); P.Text(R.Hebrew, Rx, 802, 34, Sun, true, 1); P.Text(Said, Rx, 922, 28, Sand, false, 1);
    P.Text(FString::Printf(TEXT("%s   %.1f km"), CourseName[S.Course], C.Length / 1000), Rx, 974, 26, Fade(Sand, .8f), true, 1);
}
void SRaceHud::Race(FPage& P) const
{
    const AKart* K = Mode->Player(); if (!K) return; const auto& C = Mode->Course(); const float T = Mode->PhaseTime; const int32 N = Mode->Karts.Num();
    if (Mode->Phase == EPhase::Grid)
    {
        const float A = FMath::Clamp(T * 2.5f, 0.f, 1.f); P.Text(CourseName[Mode->Setup.Course], 96, 130, 108, Fade(Sand, A), true, 0, 4); P.Text(TEXT("Carlton to Charles Clore Park"), 100, 212, 34, Fade(Sun, A), true, 0, 3); P.Wave(100, 262, 420, T, A); Keys(P, 960, 960); return;
    }
    const float Live = Mode->Phase == EPhase::Done ? FMath::Clamp(1.2f - T, 0.f, 1.f) : 1;
    // Place.
    const float Q = 1 + .35f * RankPop * RankPop; const FString Num = FString::FromInt(K->Rank); P.Text(Num, 72, 118, 150 * Q, Fade(K->Rank == 1 ? Sun : Sand, Live), true, 0, 6); const float Nw = P.Wide(Num, 150 * Q, true); P.Text(Nth(K->Rank), 80 + Nw, 82, 44, Fade(Sand, Live), true, 0, 4); P.Text(FString::Printf(TEXT("of %d"), N), 82 + Nw, 142, 32, Fade(Sand, .9f * Live), false, 0, 3);
    // The leader, the player and whoever is just ahead and just behind.
    const int32 Mine = K->Rank - 1; int32 Line = 0;
    for (int32 I = 0; I < Mode->Order.Num(); ++I)
    {
        if (I != 0 && FMath::Abs(I - FMath::Clamp(Mine, 2, N - 2)) > 1) continue;
        const AKart& O = *Mode->Karts[Mode->Order[I]]; const float Y = 214 + Line++ * 46; const bool Me = &O == K; P.Box(64, Y, 340, 40, Me ? Fade(Sand, .95f * Live) : Fade(Ink, .84f * Live), 20); ++P.L; P.Box(66, Y + 2, 36, 36, Fade(Racers()[O.Racer].Paint, Live), 18); ++P.L; P.Image(Pic(FString(TEXT("Face_")) + Racers()[O.Racer].Id), 67, Y + 3, 34, 34, Fade(FLinearColor::White, Live));
        const FString Nm = FString(Racers()[O.Racer].Name).Replace(TEXT(" the "), TEXT(" ")); P.Text(FString::Printf(TEXT("%d  %s"), I + 1, *Nm), 112, Y + 20, 20, Fade(Me ? Ink : Sand, Live), Me); const FString Gp = O.bDone ? Clock(O.Finish) : I ? FString::Printf(TEXT("+%.1f"), Mode->Gap(Mode->Order[I])) : FString(); if (!Gp.IsEmpty()) P.Text(Gp, 390, Y + 20, 18, Fade(Me ? Ink : Sand, .85f * Live), false, 1); P.L -= 2;
    }
    // The coast from Carlton to Clore, with everyone on it.
    const float Bx = 560, Bw = 800; P.Box(Bx - 10, 52, Bw + 20, 16, Fade(Ink, .62f * Live), 8); ++P.L; P.Box(Bx - 6, 56, FMath::Max(8.f, Bw * K->Along / C.Length + 12), 8, Fade(Lagoon, Live), 4); for (const auto& L : C.Places) P.Box(Bx + Bw * L.Key / C.Length - 2, 55, 4, 10, Fade(Sand, .7f * Live), 2); ++P.L;
    for (int32 I = N - 1; I >= 0; --I) { const AKart& O = *Mode->Karts[Mode->Order[I]]; if (&O == K) continue; const float X = Bx + Bw * O.Along / C.Length; P.Box(X - 9, 51, 18, 18, Fade(Ink, Live), 9); P.Box(X - 7, 53, 14, 14, Fade(Racers()[O.Racer].Paint, Live), 7); } { const float X = Bx + Bw * K->Along / C.Length; ++P.L; P.Box(X - 16, 44, 32, 32, Fade(Sand, Live), 16); P.Box(X - 11, 49, 22, 22, Fade(Coral, Live), 11); }
    if (ZoneAt > 0) { const float A = FMath::Min(1.f, ZoneAt * 2) * Live, Wd = P.Wide(Beach, 30, true) + 56; ++P.L; P.Box(960 - Wd * .5f, 84, Wd, 48, Fade(Ink, .86f * A), 24); ++P.L; P.Text(Beach, 960, 107, 30, Fade(Sand, A), true, .5f); }
    P.Text(Clock(K->bDone ? K->Finish : Mode->Clock()), 1848, 76, 52, Fade(Sand, Live), true, 1, 4); P.Text(FString::Printf(TEXT("%d m to go"), FMath::Max(0, int32(C.Length - 26 - K->Along))), 1848, 126, 26, Fade(Sand, Live), false, 1, 3);
    // Speed and revs.
    const float V = FMath::Max(0.f, float(K->Sim.V.Size()) * 3.6f); P.Text(FString::FromInt(FMath::RoundToInt(V)), 1848, 940, 150, Fade(K->Sim.Boost > 0 ? Lagoon : Sand, Live), true, 1, 6); P.Text(TEXT("km/h"), 1848, 1024, 28, Fade(Sand, Live), false, 1, 3);
    const float Rev = FMath::Clamp((K->Sim.Rpm - 2000) / 10500, 0.f, 1.f); for (int32 I = 0; I < 16; ++I) { const float U = I / 15.f; P.Box(1562 + I * 18.2f, 846 - U * 16, 13, 14 + U * 16, U <= Rev ? Fade(U > .85f ? Red : U > .65f ? Sun : Lagoon, Live) : Fade(Ink, .55f * Live), 4); }
    if (Mode->Setup.bBalagan)
    {
        const float X = 72, Y = 876; const bool Roll = K->ItemRoll > 0; const int32 I = K->Item < 0 ? -1 : Roll ? int32(Mode->GetWorld()->GetRealTimeSeconds() * 14) % 6 : K->Item; static const TCHAR* Ic[] = {TEXT("Item_Hummus"), TEXT("Item_Falafel"), TEXT("Item_Matkot"), TEXT("Item_Limonana"), TEXT("Item_Krembo"), TEXT("Item_Kafkaf")};
        if (I >= 0) { P.Box(X, Y, 140, 140, Fade(Ink, .66f * Live), 34); P.Ring(X, Y, 140, 140, Roll ? Fade(Sand, .5f * Live) : Fade(Sun, Live), 34, 5); } ++P.L; if (I >= 0) P.Image(Pic(Ic[I]), X + 14, Y + 14, 112, 112, Fade(FLinearColor::White, Live));
        if (I >= 0 && !Roll) { P.Text(ItemText(I).Name, X + 162, Y + 46, 34, Fade(Sand, Live), true, 0, 3); P.Text(ItemText(I).What, X + 162, Y + 84, 22, Fade(Sand, Live), false, 0, 2); P.Box(X + 98, Y + 100, 48, 48, Fade(Sun, Live), 14); ++P.L; P.Text(TEXT("E"), X + 122, Y + 124, 28, Fade(Ink, Live), true, .5f); }
        if (K->Drift > .15f) { const float U = FMath::Clamp(K->Drift / 2.2f, 0.f, 1.f); P.Box(840, 960, 240, 18, Fade(Ink, .65f), 9); ++P.L; P.Box(843, 963, FMath::Max(12.f, 234 * U), 12, K->Drift > 1.6f ? Coral : K->Drift > .75f ? Sun : Sand, 6); }
    }
    if (Mode->Phase == EPhase::Count && T < 3) { const int32 X = 3 - int32(T); const float U = FMath::Frac(T); P.Text(FString::FromInt(X), 960, 430, 300 * Pop(U * 5), Fade(X == 1 ? Coral : X == 2 ? Sun : Sand, FMath::Min(1.f, (1 - U) * 4)), true, .5f, 9); }
    if (Mode->Phase == EPhase::Race && T < 1.3f) P.Text(TEXT("\u05D9\u05D0\u05DC\u05DC\u05D4!"), 960, 430, 260 * Pop(T * 5), Fade(Lagoon, FMath::Min(1.f, (1.3f - T) * 3)), true, .5f, 9);
    if (K->Wrong > .7f && Mode->Phase == EPhase::Race) { P.Box(700, 330, 520, 110, Fade(Red, .94f), 55); ++P.L; P.Text(TEXT("Wrong Way"), 960, 385, 62, Sand, true, .5f); }
    else if (K->Stuck > 1.6f && Mode->Phase == EPhase::Race) { P.Box(760, 340, 400, 84, Fade(Ink, .8f), 42); ++P.L; P.Text(TEXT("R  Back on Track"), 960, 382, 34, Sand, true, .5f); }
    if (Mode->CallLeft > 0 && !(Mode->Phase == EPhase::Race && T < 1.3f)) { const float A = FMath::Min(1.f, Mode->CallLeft * 4); FLinearColor Cc = Mode->CallColor; P.Text(Mode->CallBig, 960, 246, 118, Fade(Cc, A), true, .5f, 7); P.Text(Mode->CallSmall, 960, 332, 38, Fade(Sand, A), true, .5f, 4); }
    if (Mode->Phase == EPhase::Done) { const float U = FMath::Min(T * 3, 1.f); P.Text(K->Rank == 1 ? TEXT("\u05D0\u05DC\u05D5\u05E3!") : TEXT("\u05E1\u05D9\u05D5\u05DD!"), 960, 190, 190 * Pop(U), Sun, true, .5f, 9); }
}
void SRaceHud::Keys(FPage& P, float Cx, float Y) const
{
    static const TCHAR* Rows[][3] = {{TEXT("WASD"), TEXT("Triggers, Stick"), TEXT("Drive")}, {TEXT("Space"), TEXT("B"), TEXT("Handbrake")}, {TEXT("E"), TEXT("X"), TEXT("Use Item")}, {TEXT("C"), TEXT("R3"), TEXT("Camera")}, {TEXT("R"), TEXT("Y"), TEXT("Back on Track")}, {TEXT("H"), TEXT("L3"), TEXT("Horn")}, {TEXT("Esc"), TEXT("Menu"), TEXT("Pause")}};
    float X = Cx - 750; P.Box(X - 20, Y - 62, 1540, 150, Fade(Ink, .72f), 30); ++P.L;
    for (const auto& R : Rows) { P.Box(X + 14, Y - 40, 186, 46, Sand, 12); ++P.L; P.Text(R[0], X + 107, Y - 17, 24, Ink, true, .5f); --P.L; P.Text(R[2], X + 107, Y + 28, 24, Sand, true, .5f); P.Text(R[1], X + 107, Y + 60, 19, Fade(Sand, .75f), false, .5f); X += 214; }
}
void SRaceHud::PauseCard(FPage& P) const
{
    { FPage Q = P; Q.O = FVector2f::ZeroVector; Q.Box(0, 0, P.Size.X / P.S, P.Size.Y / P.S, Fade(Ink, .55f), 0); } ++P.L; auto Zone = [&](float X, float Y, float W, float H, int32 R, int32 C) { const FVector2f A = P.At(X, Y), B = P.At(X + W, Y + H); Hot.Add({FSlateRect(A.X, A.Y, B.X, B.Y), R, C}); };
    P.Box(700, 180, 520, 560, Fade(Ink, .95f), 36); ++P.L; P.Text(TEXT("Paused"), 960, 244, 54, Sand, true, .5f); static const TCHAR* L[] = {TEXT("Resume"), TEXT("Restart"), TEXT("Music"), TEXT("Sound"), TEXT("Main Menu")};
    for (int32 I = 0; I < 5; ++I)
    {
        const float Y = 306 + I * 82; const bool On = Row == I; P.Box(740, Y, 440, 66, On ? Sand : Deep, 33); ++P.L;
        if (I == 2 || I == 3) { const float V = I == 2 ? Mode->Audio->MusicLevel : Mode->Audio->SoundLevel; P.Text(L[I], 772, Y + 33, 28, On ? Ink : Sand); for (int32 J = 1; J <= 10; ++J) { P.Box(890 + J * 24, Y + 20, 16, 26, V * 10 + .5f >= J ? Coral : Fade(On ? Ink : Sand, .22f), 5); Zone(886 + J * 24, Y, 24, 66, I, J); } }
        else P.Text(L[I], 960, Y + 33, 30, On ? Ink : Sand, true, .5f); --P.L; if (I != 2 && I != 3) Zone(740, Y, 440, 66, I, -1);
    }
    Keys(P, 960, 860);
}
void SRaceHud::Results(FPage& P) const
{
    const AKart* K = Mode->Player(); if (!K) return; const float In = FMath::Clamp(Since * 3, 0.f, 1.f); { FPage Q = P; Q.O.X = 0; Q.Sweep(0, 1240 + P.O.X / P.S, Fade(Ink, .94f * In), Fade(Ink, 0)); } ++P.L; const float X = 96; auto Zone = [&](float A, float B, float W, float H, int32 R) { const FVector2f U = P.At(A, B), V = P.At(A + W, B + H); Hot.Add({FSlateRect(U.X, U.Y, V.X, V.Y), R, -1}); };
    P.Text(FString::Printf(TEXT("%d%s"), K->Rank, Nth(K->Rank)), X, 138, 150, K->Rank == 1 ? Sun : Sand); P.Text(Clock(K->Finish), X + 780, 108, 60, Sand, true, 1); P.Text(CourseName[Mode->Setup.Course], X + 780, 166, 28, Fade(Sand, .8f), false, 1); P.Wave(X, 236, 780, Since, In);
    for (int32 I = 0; I < Mode->Order.Num(); ++I)
    {
        const AKart& O = *Mode->Karts[Mode->Order[I]]; const float Y = 292 + I * 68; const bool Me = &O == K; P.Box(X, Y, 780, 60, Me ? Sand : Fade(Deep, .82f), 30); ++P.L; const FLinearColor C = Me ? Ink : Sand; P.Text(FString::FromInt(I + 1), X + 38, Y + 30, 30, C, true, .5f); P.Box(X + 72, Y + 4, 52, 52, Racers()[O.Racer].Paint, 26); ++P.L; P.Image(Pic(FString(TEXT("Face_")) + Racers()[O.Racer].Id), X + 74, Y + 6, 48, 48);
        P.Text(Racers()[O.Racer].Name, X + 144, Y + 30, 27, C); if (Mode->Setup.bBalagan && O.Landed) P.Text(FString::Printf(TEXT("%d %s"), O.Landed, O.Landed == 1 ? TEXT("hit") : TEXT("hits")), X + 560, Y + 30, 23, Fade(C, .8f), false, 1); P.Text(O.bDone ? Clock(O.Finish) : FString(TEXT("Racing")), X + 750, Y + 30, 27, C, true, 1); P.L -= 2;
    }
    static const TCHAR* L[] = {TEXT("Race Again"), TEXT("Save Picture"), TEXT("Main Menu")}; for (int32 I = 0; I < 3; ++I) { const float A = X + I * 264, Y = 876; const bool On = Row == I; P.Box(A, Y, 252, 84, I ? Fade(Deep, .92f) : Coral, 42); if (On) P.Ring(A - 5, Y - 5, 262, 94, Sun, 47, 5); P.Text(I == 1 && Saved > 0 ? TEXT("Saved") : L[I], A + 126, Y + 41, 30, I ? Sand : Hex(0x2A0D04), true, .5f); Zone(A, Y, 252, 84, I); }
}
// What the card says about the day. Hebrew first, because that is where the joke is.
static const TCHAR* Quip(int32 Rank, int32 N)
{
    if (Rank == 1) return TEXT("תגידו לאמא שניצחתי");                 // Tell Mom I won
    if (Rank <= 3) return TEXT("כמעט. גם אחי בהייטק כמעט");          // Almost. So is my brother in high tech
    if (Rank >= N && N > 1) return TEXT("הפקק באיילון היה מהיר יותר");   // The Ayalon traffic jam was faster
    return TEXT("העיקר ההשתתפות. והחומוס");                         // What counts is taking part. And the hummus
}
static const TCHAR* QuipLine(int32 Rank, int32 N) { return Rank == 1 ? TEXT("Tell Mom I won") : Rank <= 3 ? TEXT("Almost. So is my brother in high tech") : Rank >= N && N > 1 ? TEXT("The Ayalon traffic jam was faster") : TEXT("It's about taking part. And the hummus"); }
void SRaceHud::Logo(FPage& P, float X, float Y, float Px) const
{
    // One mark in two scripts, the same width as the wave under it.
    P.Text(TEXT("Tayelet Racer"), X - 4, Y, Px, Sand); const float W = P.Wide(TEXT("Tayelet Racer"), Px, true); P.Text(TEXT("TEL AVIV"), X, Y - Px * .72f, Px * .44f, Sun); P.Text(TEXT("\u05D8\u05D9\u05D9\u05DC\u05EA \u05EA\u05DC \u05D0\u05D1\u05D9\u05D1"), X - 4 + W, Y - Px * .74f, Px * .50f, Sand, true, 1);
}
void SRaceHud::Card(FPage& P) const
{
    const AKart* K = Mode->Player(); if (!K) return; const auto& R = Racers()[K->Racer]; const int32 N = Mode->Karts.Num(); { FPage Q = P; Q.O.X = 0; Q.Sweep(0, 1180 + P.O.X / P.S, Fade(Ink, .95f), Fade(Ink, 0)); } ++P.L; const float X = 96;
    Logo(P, X, 150, 84); P.Wave(X, 214, 620, 1, 1);
    P.Text(FString::Printf(TEXT("%d%s"), K->Rank, Nth(K->Rank)), X, 390, 230, K->Rank == 1 ? Sun : Sand); float Px = 72; while (P.Wide(Quip(K->Rank, N), Px, true) > 720) Px -= 3;
    P.Text(Quip(K->Rank, N), X, 560, Px, Sun); P.Text(QuipLine(K->Rank, N), X, 626, 32, Fade(Sand, .85f), false);
    P.Text(FString::Printf(TEXT("%s   %s"), R.Name, R.Hebrew), X, 730, 42, Sand); P.Text(FString::Printf(TEXT("%s in %s"), CourseName[Mode->Setup.Course], *Clock(K->Finish)), X, 790, 36, Sand, false);
    if (Mode->Setup.bBalagan) P.Text(FString::Printf(TEXT("%d %s served, %d taken"), K->Landed, K->Landed == 1 ? TEXT("hit") : TEXT("hits"), K->Taken), X, 844, 36, Sand, false);
}
void SRaceHud::TallCard(FPage& P) const
{
    const AKart* K = Mode->Player(); if (!K) return; const auto& R = Racers()[K->Racer]; const int32 N = Mode->Karts.Num(); const float C = 960, W = 560;
    { TArray<FSlateGradientStop> T; T.Add({FVector2f(0, 0), Fade(Ink, .92f)}); T.Add({FVector2f(0, 430 * P.S), Fade(Ink, 0)}); FSlateDrawElement::MakeGradient(P.Out, P.L, P.G.ToPaintGeometry(FVector2f(608, 430) * P.S, FSlateLayoutTransform(P.At(656, 0))), T, Orient_Horizontal, ESlateDrawEffect::None); }
    { TArray<FSlateGradientStop> T; T.Add({FVector2f(0, 0), Fade(Ink, 0)}); T.Add({FVector2f(0, 170 * P.S), Fade(Ink, .90f)}); T.Add({FVector2f(0, 380 * P.S), Fade(Ink, .96f)}); FSlateDrawElement::MakeGradient(P.Out, P.L, P.G.ToPaintGeometry(FVector2f(608, 380) * P.S, FSlateLayoutTransform(P.At(656, 700))), T, Orient_Horizontal, ESlateDrawEffect::None); } ++P.L;
    float Lp = 74; while (P.Wide(TEXT("Tayelet Racer"), Lp, true) > W) Lp -= 2; Logo(P, C - W * .5f, 118, Lp); P.Wave(C - W * .5f, 172, W, 1, 1);
    P.Text(FString::Printf(TEXT("%d%s"), K->Rank, Nth(K->Rank)), C, 806, 118, K->Rank == 1 ? Sun : Sand, true, .5f); float Px = 54; while (P.Wide(Quip(K->Rank, N), Px, true) > W) Px -= 2; P.Text(Quip(K->Rank, N), C, 896, Px, Sun, true, .5f); P.Text(QuipLine(K->Rank, N), C, 944, 24, Fade(Sand, .85f), false, .5f);
    P.Text(FString::Printf(TEXT("%s, %s in %s"), R.Name, CourseName[Mode->Setup.Course], *Clock(K->Finish)), C, 1000, 26, Sand, true, .5f);
}
void SRaceHud::Mess(FPage& P) const
{
    const AKart* K = Mode->Player(); if (!K || K->Splat <= 0 || Mode->View == EView::Orbit) return; const float U = K->Splat, A = FMath::Clamp(U * 2.2f, 0.f, 1.f), Sl = FMath::Square(1 - U) * 150, W = P.Size.X / P.S; FPage Q = P; Q.O = FVector2f::ZeroVector;
    struct FB { float X, Y, S, R; int32 K; }; static const FB B[] = {{.16f, .22f, 760, .3f, 1}, {.80f, .16f, 680, 2.1f, 2}, {.52f, .66f, 560, 4.f, 1}, {.90f, .70f, 640, 5.2f, 1}, {.10f, .78f, 520, 1.4f, 2}};
    for (const auto& X : B) Q.Image(Pic(FString::Printf(TEXT("Splat%d"), X.K)), X.X * W - X.S * .5f, X.Y * P.Size.Y / P.S - X.S * .5f + Sl, X.S, X.S * (1 + Sl * .002f), Fade(FLinearColor::White, A), X.R);
}
