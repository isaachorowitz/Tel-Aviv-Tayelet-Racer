#pragma once
// The page the screens are drawn on, shared by RaceHud.cpp and Lobby.cpp and by nothing else.
#include "RaceHud.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Fonts/FontCache.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "Kart.h"
#include "Misc/Paths.h"
#include "Rendering/DrawElements.h"
#include "Rendering/SlateRenderer.h"

namespace HudInk
{
    inline FLinearColor Hex(uint32 C, float A = 1) { FLinearColor L = FLinearColor::FromSRGBColor(FColor(C >> 16 & 255, C >> 8 & 255, C & 255)); L.A = A; return L; }
    // Colours of the place: deep evening sea, wet sand, terracotta, lifeguard yellow, shallow water.
    inline const FLinearColor Ink = Hex(0x082A36), Deep = Hex(0x0F4252), Sand = Hex(0xFFF1D6), Coral = Hex(0xFF5B38), Sun = Hex(0xFFC93C), Lagoon = Hex(0x25C2B5), Red = Hex(0xE8302A), Dark = Hex(0x2A0D04);
    inline FLinearColor Fade(FLinearColor C, float A) { C.A *= A; return C; }
    inline bool Hebrew(TCHAR C) { return C >= 0x590 && C < 0x700; }   // and Arabic
    inline bool Rtl(const FString& S) { for (TCHAR C : S) if (Hebrew(C)) return true; return false; }
    /** A line runs the way its first letter does. */
    inline bool FromLeft(const FString& S) { for (TCHAR C : S) { if (Hebrew(C)) return false; if (FChar::IsAlpha(C)) return true; } return true; }
    /** The browser engine has no right-to-left layout, so Hebrew is put in the order it is drawn, with numbers and Latin words turned back. */
    inline FString Drawn(const FString& S)
    {
        if (FromLeft(S))
        {
            // Latin first: only the Hebrew inside is turned, each stretch from its first letter to its last, with the numbers that follow it.
            FString R; for (int32 I = 0; I < S.Len(); ++I) { if (!Hebrew(S[I])) { R.AppendChar(S[I]); continue; } int32 End = I; for (int32 J = I; J < S.Len() && (Hebrew(S[J]) || !FChar::IsAlpha(S[J])); ++J) if (Hebrew(S[J]) || FChar::IsDigit(S[J])) End = J; R += Drawn(S.Mid(I, End - I + 1)); I = End; }
            return R;
        }
        // Hebrew first: everything goes in from the left, except that a number or a stretch of Latin keeps its own order. A number by itself does not take the Latin words after it along.
        FString R; auto Latin = [](TCHAR C) { return !Hebrew(C) && FChar::IsAlpha(C); };
        for (int32 I = 0; I < S.Len(); ++I)
        {
            int32 End = I; while (FChar::IsDigit(S[I]) && End + 1 < S.Len() && FChar::IsDigit(S[End + 1])) ++End; const int32 L = Latin(S[End]) ? End : End + 1;
            if (L < S.Len() && Latin(S[L]) && (L == I || FChar::IsDigit(S[I]))) for (int32 J = L; J < S.Len() && !Hebrew(S[J]); ++J) if (Latin(S[J]) || FChar::IsDigit(S[J])) End = J;
            R = S.Mid(I, End - I + 1) + R; I = End;
        }
        return R;
    }
    /** Names come from strangers. Only what the typeface can draw is kept, and marks that turn or stack text are not. */
    inline bool Drawable(TCHAR C) { return (C >= 0x20 && C < 0x7F) || (C >= 0xA1 && C < 0x180 && C != 0xAD) || (C >= 0x400 && C < 0x482) || (C >= 0x5D0 && C < 0x5F5) || (!PLATFORM_WASM && C >= 0x620 && C < 0x64B); }
    inline FString Clean(const FString& S) { FString R; for (TCHAR C : S) if (R.Len() < 24 && Drawable(C) && !(C == ' ' && (R.IsEmpty() || R.EndsWith(TEXT(" "))))) R.AppendChar(C); R.TrimEndInline(); return R; }
    /** The name to show for a person, or the racer's own when there is none that can be shown. */
    /** What to call somebody: their own name if they gave one, or else their racer's, without its "the" to keep it short. */
    inline FString Known(const FString& Name, int32 Racer) { const FString R = Clean(Name), Own = Race::Racers()[FMath::Clamp(Racer, 0, Race::Racers().Num() - 1)].Name; return R.IsEmpty() || R == Own ? Own.Replace(TEXT(" the "), TEXT(" ")) : R; }
    inline FString Known(const AKart& K) { return Known(K.Called(), K.Racer); }
    inline FString Clock(float T) { const int32 C = FMath::RoundToInt(FMath::Max(T, 0.f) * 100); return FString::Printf(TEXT("%d:%02d.%02d"), C / 6000, C / 100 % 60, C % 100); }
    inline float Pop(float T) { T = FMath::Clamp(T, 0.f, 1.f); const float U = T - 1; return 1 + 2.4f * U * U * U + 1.4f * U * U; }
    inline constexpr const TCHAR* CourseName[] = {TEXT("Boardwalk"), TEXT("Street"), TEXT("Sea to Street")};
    inline constexpr const TCHAR* ModeName[] = {TEXT("Balagan"), TEXT("Simulation")};
    inline constexpr const TCHAR* LightName[] = {TEXT("Day"), TEXT("Sunset")};
    inline constexpr const TCHAR* LevelName[] = {TEXT("Easy"), TEXT("Normal"), TEXT("Hard")};
}
struct SRaceHud::FPage
{
    const FGeometry& G; FSlateWindowElementList& Out; int32 L; float S; FVector2f O, Size;
    FVector2f At(float X, float Y) const { return O + FVector2f(X, Y) * S; }
    static FSlateFontInfo Font(float Px, bool Heavy, float Edge = 0)
    {
        static const FString Dir = FPaths::ProjectContentDir() / TEXT("Survey/Fonts/"); FSlateFontInfo F(Dir + (Heavy ? TEXT("Rubik760.ttf") : TEXT("Rubik620.ttf")), FMath::Clamp(Px * .75f, 1.f, 900.f));
        if (Edge > 0) { F.OutlineSettings.OutlineSize = FMath::Max(1, FMath::RoundToInt(Edge)); F.OutlineSettings.OutlineColor = HudInk::Fade(HudInk::Ink, .92f); } return F;
    }
    // Measured at the size it is drawn, the window's own scale included: letters do not shrink evenly on a small screen.
    FVector2f Span(const FString& T, const FSlateFontInfo& F) const { const float K = FMath::Max(G.Scale, .01f); const auto M = FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(T, F, K); return FVector2f(M.X / K, M.Y / K); }
    float Wide(const FString& T, float Px, bool Heavy) const { return Span(T, Font(Px * S, Heavy)).X / S; }
    void Text(const FString& T, float X, float Y, float Px, const FLinearColor& C, bool Heavy = true, float Align = 0, float Edge = 0) const
    {
        // Y is the middle of the line. Align 0 left, 0.5 centre, 1 right.
        if (T.IsEmpty()) return; FSlateFontInfo F = Font(Px * S, Heavy, Edge * S); F.OutlineSettings.OutlineColor.A *= C.A; auto R = FSlateApplication::Get().GetRenderer(); const FVector2f M = Span(T, F);
        const FVector2f P = At(X, Y) - FVector2f(M.X * Align, M.Y * .5f); const auto PG = G.ToPaintGeometry(FVector2f(M.X, M.Y), FSlateLayoutTransform(P));
        if (HudInk::Rtl(T)) { auto Q = R->GetFontCache()->ShapeBidirectionalText(PLATFORM_WASM ? HudInk::Drawn(T) : T, F, G.Scale, !PLATFORM_WASM && HudInk::FromLeft(T) ? TextBiDi::ETextDirection::LeftToRight : TextBiDi::ETextDirection::RightToLeft, ETextShapingMethod::FullShaping); FSlateDrawElement::MakeShapedText(Out, L, PG, Q, ESlateDrawEffect::None, C, F.OutlineSettings.OutlineColor); }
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
        const FLinearColor C[] = {HudInk::Coral, HudInk::Sun, HudInk::Lagoon};
        for (int32 K = 0; K < 3; ++K) { TArray<FVector2f> P; for (float U = 0; U <= W; U += 6) P.Add({X + U, Y + K * 9 + FMath::Sin(U * .042f + T * 1.6f - K * .35f) * 6.5f}); Line(P, HudInk::Fade(C[K], A), 5); }
    }
    void Sweep(float X, float W, const FLinearColor& A, const FLinearColor& B) const { TArray<FSlateGradientStop> T; T.Add({FVector2f(0, 0), A}); T.Add({FVector2f(W * .55f * S, 0), FMath::Lerp(A, B, .28f)}); T.Add({FVector2f(W * S, 0), B}); FSlateDrawElement::MakeGradient(Out, L, G.ToPaintGeometry(FVector2f(W * S, Size.Y), FSlateLayoutTransform(FVector2f(O.X + X * S, 0))), T, Orient_Vertical, ESlateDrawEffect::None); }
    /** Text that has to stay inside a width, whatever it says: a little smaller first, then cut with an ellipsis. */
    float Fit(FString T, float X, float Y, float Px, float Max, const FLinearColor& C, bool Heavy = true, float Align = 0, float Edge = 0) const
    {
        float W = Wide(T, Px, Heavy); for (const float Least = Px * .6f; W > Max && Px > Least; W = Wide(T, Px, Heavy)) Px = FMath::Max(Least, Px * FMath::Min(.98f, Max / W));
        if (W > Max) { while (T.Len() > 1 && Wide(T + TEXT("\u2026"), Px, Heavy) > Max) T.LeftChopInline(1); T = T.TrimEnd() + TEXT("\u2026"); W = Wide(T, Px, Heavy); }
        Text(T, X, Y, Px, C, Heavy, Align, Edge); return W;
    }
    /** An English sentence with names in it. Each piece is laid out by itself, so that a Hebrew name does not turn the sentence round. */
    void Parts(const TArray<FString>& All, float X, float Y, float Px, const FLinearColor& C, bool Heavy = false) const { for (const FString& A : All) { Text(A, X, Y, Px, C, Heavy); X += Wide(A, Px, Heavy); } }
    /** Sentences broken between words. Returns the height used. */
    float Lines(const FString& T, float X, float Y, float Px, float Max, const FLinearColor& C) const
    {
        TArray<FString> W; T.ParseIntoArrayWS(W); FString Said; float Now = Y; for (const FString& A : W) { const FString Longer = Said.IsEmpty() ? A : Said + TEXT(" ") + A; if (!Said.IsEmpty() && Wide(Longer, Px, false) > Max) { Text(Said, X, Now, Px, C, false); Now += Px * 1.4f; Said = A; } else Said = Longer; } Text(Said, X, Now, Px, C, false); return Now - Y + Px * 1.4f;
    }
    void Busy(float X, float Y, float R, float T, const FLinearColor& C) const { for (int32 I = 0; I < 8; ++I) { const float A = I * PI / 4, D = R * .34f; Box(X + FMath::Cos(A) * R - D / 2, Y + FMath::Sin(A) * R - D / 2, D, D, HudInk::Fade(C, .18f + .82f * FMath::Frac(I / 8.f - T * 1.1f)), D / 2); } }
};
