#include "RaceHud.h"
#include "Hands.h"
#include "RaceHudPage.h"
#include "Balagan.h"
#include "NaNach.h"
#include "Counter.h"
#include "Brushes/SlateImageBrush.h"
#include "Engine/Texture2D.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformProcess.h"
#include "ImageUtils.h"
#include "Page.h"
#include "Misc/FileHelper.h"
#include "Engine/GameViewportClient.h"
#include "RaceMode.h"
#include "RaceSound.h"
#include "UnrealClient.h"

using namespace Race;
using namespace HudInk;
static const TCHAR* Nth(int32 N) { return N == 1 ? TEXT("st") : N == 2 ? TEXT("nd") : N == 3 ? TEXT("rd") : TEXT("th"); }
const FSlateBrush* SRaceHud::Pic(const FString& Name) const
{
    if (auto* F = Pics.Find(Name)) return F->Get();
    TSharedPtr<FSlateBrush> B; if (UTexture2D* T = FImageUtils::ImportFileAsTexture2D(FPaths::ProjectContentDir() / TEXT("Survey/UI") / (Name + TEXT(".png")))) { T->AddToRoot(); B = MakeShared<FSlateImageBrush>(T, FVector2f(T->GetSizeX(), T->GetSizeY())); }
    Pics.Add(Name, B); return B.Get();
}
void SRaceHud::Construct(const FArguments& A) { Mode = A._Mode; bHints = !FPaths::FileExists(FPaths::ProjectSavedDir() / TEXT("nohints.txt")); SetCanTick(true); SetVisibility(EVisibility::Visible); }
int32 SRaceHud::Screen() const
{
    if (!Mode) return Racing; const EOnline L = Link(); const bool bMenu = Mode->Phase == EPhase::Menu;
    if (L == EOnline::Lost) return Trouble; if (L == EOnline::Joining) return Joining; if (L == EOnline::Lobby || (bMenu && L != EOnline::Off)) return Lobby;
    // Over the line with the pause card still up: the results come first.
    return bMenu ? (bFriends ? Friends : MainMenu) : Mode->Paused() && Mode->Phase != EPhase::Done ? Paused : Mode->Phase == EPhase::Done && Mode->PhaseTime > 2.4f ? (bCard ? Picture : Table) : Racing;
}
int32 SRaceHud::Rows() const { const int32 S = Screen(); return S == Paused ? 7 : S == Table ? 3 : 1; }
bool SRaceHud::Dusk() const { return Mode->Courses.IsValidIndex(Mode->Setup.Course) && Mode->Courses[Mode->Setup.Course].Id == TEXT("uman"); }
void SRaceHud::NoLight(FPage& P, float X, float Y, float W, float H, float Px) const { P.Text(TEXT("Light"), X, Y, 24, Fade(Sand, .4f), false); P.Box(X + 150, Y - H / 2, W, H, Fade(Deep, .4f), H / 2); ++P.L; P.Text(TEXT("Always Dusk"), X + 150 + W / 2, Y, Px, Fade(Sand, .5f), true, .5f); --P.L; }
FString SRaceHud::CourseTitle(int32 I) const { return I < UE_ARRAY_COUNT(CourseName) ? FString(CourseName[I]) : Mode->Courses.IsValidIndex(I) ? Mode->Courses[I].Title : FString(); }
TArray<FString> SRaceHud::CourseTitles() const { TArray<FString> T; for (int32 I = 0; I < Mode->Courses.Num(); ++I) T.Add(CourseTitle(I)); return T; }
void SRaceHud::Refresh() { FRaceSetup S = Mode->Setup; Mode->Preview(S); }
void SRaceHud::Turn(int32 By)
{
    auto& S = Mode->Setup; const int32 K = Screen(), N = Racers().Num(); Mode->Audio->Flat(TEXT("Tick"), .5f); if (K >= Friends) { TurnRoom(By); return; }
    if (K == 1)
    {
        if (Row == 0) S.Course = (S.Course + By + Mode->Courses.Num()) % Mode->Courses.Num(); else if (Row == 1) S.bBalagan = !S.bBalagan; else if (Row == 2) S.Racer = (S.Racer + By + N) % N; else if (Row == 3) { if (Dusk()) return; S.bSunset = !S.bSunset; } else if (Row == 4) S.Level = (S.Level + By + 3) % 3; else { if (Row == 9) Mode->SetCool(!Mode->Cool()); return; }
        if (Row == 0 || Row == 2 || Row == 3) Refresh();
    }
    if (K == 2) { if (Row == 2) Mode->Audio->MusicLevel = FMath::Clamp(Mode->Audio->MusicLevel + By * .1f, 0.f, 1.f); if (Row == 3) Mode->Audio->SoundLevel = FMath::Clamp(Mode->Audio->SoundLevel + By * .1f, 0.f, 1.f); if (Row == 5) Mode->SetCool(!Mode->Cool()); if (Row == 6) SetHints(!bHints); }
}
void SRaceHud::Act(int32 R, int32 C)
{
    auto& S = Mode->Setup; const int32 K = Screen(); Row = R; Tapped = 1; UE_LOG(LogTemp, Display, TEXT("RACE_MENU screen=%d row=%d choice=%d"), K, R, C); Mode->Audio->Flat(TEXT("Click"), .6f);
    if (K >= Friends) { ActRoom(K, R, C); return; }
    if (K == 1)
    {
        if (R == 5) { Ask(EAsk::Quick); return; } if (R == 6) { Mode->Begin(S); return; } if (R == 7) { bFriends = true; Code.Reset(); Hint.Reset(); return; } if (R == 8) { FPlatformMisc::RequestExit(false); return; } if (C < 0) { Turn(1); return; }
        const bool Look = (R == 0 && S.Course != C) || (R == 2 && S.Racer != C) || (R == 3 && S.bSunset != (C == 1));
        if (R == 0) S.Course = C; if (R == 1) S.bBalagan = C == 0; if (R == 2) S.Racer = C; if (R == 3) S.bSunset = C == 1; if (R == 4) S.Level = C; if (Look) Refresh();
    }
    else if (K == 2)
    {
        if (R == 0) Mode->Pause(false); if (R == 1 && !Online()) { Mode->Pause(false); Mode->Restart(); } if (R == 4) { Home(); return; } if (R == 5) Mode->SetCool(!Mode->Cool()); if (R == 6) SetHints(!bHints);
        if (C >= 0) { if (R == 2) Mode->Audio->MusicLevel = C * .1f; if (R == 3) Mode->Audio->SoundLevel = C * .1f; }
    }
    else if (K == Table) { if (R == 0) { if (Online()) bAgain = !bAgain; else Mode->Restart(); } if (R == 1) { bCard = true; CardAt = 0; } if (R == 2) Home(); }
}
void SRaceHud::Tick(const FGeometry& Geo, const double Now, const float Dt)
{
    SCompoundWidget::Tick(Geo, Now, Dt); if (!Mode || !Mode->GetWorld()) return; Since += Dt; Tapped = FMath::Max(0.f, Tapped - Dt * 6); Saved = FMath::Max(0.f, Saved - Dt); RankPop = FMath::Max(0.f, RankPop - Dt * 2.4f);
    ZoneAt = FMath::Max(0.f, ZoneAt - Dt); if (auto* K = Mode->Player(); K && Mode->Phase >= EPhase::Count && Mode->Phase <= EPhase::Race) if (const FString Z = Mode->Course().Place(K->Along); Z != Beach) { Beach = Z; ZoneAt = 3.6f; }
    if (auto* K = Mode->Player(); K && Mode->Phase == EPhase::Race) { if (LastRank && K->Rank != LastRank) RankPop = 1; LastRank = K->Rank; }
    if (auto* K = Mode->Player())
    {
        // What just landed on this player, so that it can arrive with a slap and leave slowly.
        BeanPop = K->Beans > LastBeans ? 1.f : FMath::Max(0.f, BeanPop - Dt * 3); LastBeans = K->Beans;
        SchugAge = K->Schug > 0 ? SchugAge + Dt : 0; SchugLong = K->Schug > 0 ? FMath::Max(SchugLong, K->Schug) : 0; TicketAge = K->Slowed > 0 ? TicketAge + Dt : 0;
    }
    NoteLeft = FMath::Max(0.f, NoteLeft - Dt);
    const int32 S = Screen(); if (S != Was) { if (S == Table) bAgain = false; Was = S; Since = 0; Row = First(S); Hot.Reset(); }
    TickRoom(Dt, S); if (!Mode || Screen() != S) return;
    SetVisibility(S && S != Picture ? EVisibility::Visible : EVisibility::HitTestInvisible);
    auto* PC = Mode->GetWorld()->GetFirstPlayerController(); if (!PC) return; // While driving, the pointer is there for a moment whenever the mouse is moved, so that nobody has to look for it.
    const FVector2D Mouse = FSlateApplication::Get().GetCursorPos(); if (FVector2D::DistSquared(Mouse, MouseWas) > 4) { MouseWas = Mouse; MouseLeft = 1.5f; } else MouseLeft = FMath::Max(0.f, MouseLeft - Dt);
    const bool Pointer = S != Picture && (S || MouseLeft > 0); if (PC->bShowMouseCursor != Pointer) { PC->bShowMouseCursor = Pointer; FSlateApplication::Get().QueryCursor(); }   // asked at once: by itself Slate only looks when the mouse moves
    // The screen can be drawn twice in one frame, and a key press must count once.
    const bool bFresh = Read != GFrameCounter; Read = GFrameCounter;
    auto Hit = [PC, bFresh](std::initializer_list<FKey> K) { if (!bFresh) return false; for (const FKey& X : K) if (PC->WasInputKeyJustPressed(X)) return true; return false; };
    if (bFresh) Watch(); TickHints(Dt);
    if (S == Picture)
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
    if (bTyping)
    {
        // Keys that did not come through the page itself: a pad, or a list of keys in a test.
        if (Hit({EKeys::Enter, EKeys::Gamepad_FaceButton_Bottom})) Name(true); else if (Hit({EKeys::Escape, EKeys::Gamepad_FaceButton_Right})) Name(false); else if (Hit({EKeys::BackSpace})) Typed.LeftChopInline(1); else if (Hit({EKeys::SpaceBar})) Letter(' ');
        else for (TCHAR C = 'A'; C <= 'Z'; ++C) if (Hit({FKey(*FString::Chr(C))})) Letter(Typed.IsEmpty() ? C : FChar::ToLower(C)); return;
    }
    if (S == Friends)
    {
        static const FKey Top[] = {EKeys::Zero, EKeys::One, EKeys::Two, EKeys::Three, EKeys::Four, EKeys::Five, EKeys::Six, EKeys::Seven, EKeys::Eight, EKeys::Nine}, Pad[] = {EKeys::NumPadZero, EKeys::NumPadOne, EKeys::NumPadTwo, EKeys::NumPadThree, EKeys::NumPadFour, EKeys::NumPadFive, EKeys::NumPadSix, EKeys::NumPadSeven, EKeys::NumPadEight, EKeys::NumPadNine};
        for (int32 I = 0; I < 10; ++I) if (Hit({Top[I], Pad[I]})) { Number(I); return; }
#if !PLATFORM_WASM
        // A French keyboard needs Shift for its digits, so the same keys count without it.
        if (Page::Azerty())
        {
            if (Hit({EKeys::A_AccentGrave})) { Number(0); return; } if (Hit({EKeys::Ampersand})) { Number(1); return; } if (Hit({EKeys::E_AccentAigu})) { Number(2); return; } if (Hit({EKeys::Quote})) { Number(3); return; } if (Hit({EKeys::Apostrophe})) { Number(4); return; }
            if (Hit({EKeys::LeftParantheses})) { Number(5); return; } if (Hit({EKeys::Section, EKeys::Hyphen})) { Number(6); return; } if (Hit({EKeys::E_AccentGrave})) { Number(7); return; } if (Hit({EKeys::Exclamation, EKeys::Underscore})) { Number(8); return; } if (Hit({EKeys::C_Cedille})) { Number(9); return; }
        }
#endif
        if (Hit({EKeys::BackSpace, EKeys::Delete, EKeys::Gamepad_FaceButton_Left})) { Number(-1); return; }
    }
    if (S >= Friends && Hit({EKeys::Escape, EKeys::Gamepad_FaceButton_Right}))
    {
        // Leaving a room takes two presses, the first of which only points at the way out.
        Mode->Audio->Flat(TEXT("Tick"), .5f); if (S == Friends) bFriends = false; else if (S == Lobby && Row != 1) Row = 1; else Home(); return;
    }
    if (S < Friends && Hit({EKeys::Escape, EKeys::P, EKeys::Gamepad_Special_Right})) { if (S == 2) Mode->Pause(false); else if (S == 0) Mode->Pause(true); return; }
    if (!S || Since < .12f) return;
    const float Y = PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftY), X = PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftX); const bool Push = FMath::Max(FMath::Abs(X), FMath::Abs(Y)) > .6f, First = Push && !bStick; bStick = Push;
    const int32 V = (Hit({EKeys::Down, EKeys::S, EKeys::Gamepad_DPad_Down}) || (First && Y < -.6f)) - (Hit({EKeys::Up, EKeys::W, EKeys::Z, EKeys::Gamepad_DPad_Up}) || (First && Y > .6f)), H = (Hit({EKeys::Right, EKeys::D, EKeys::Gamepad_DPad_Right}) || (First && X > .6f)) - (Hit({EKeys::Left, EKeys::A, EKeys::Q, EKeys::Gamepad_DPad_Left}) || (First && X < -.6f));
    if (V || H) UE_LOG(LogTemp, Display, TEXT("RACE_MENU screen=%d row=%d down=%d right=%d"), S, Row, V, H);
    if (S == MainMenu)
    {
        // Two rows of buttons under the choices: Race Online, then the ones beside each other. Row 9, the switch, lies above them.
        const int32 N = PLATFORM_WASM ? 2 : 3; if (V) { static const int32 Down[] = {0, 1, 2, 3, 4, 9, 5, 6}; int32 At = 0; while (At < 7 && Down[At] != Row) ++At; do At = (At + V + 8) % 8; while (Down[At] == 3 && Dusk()); Row = Down[At]; Mode->Audio->Flat(TEXT("Tick"), .5f); } if (H) { if (Row >= 6 && Row < 9) { Row = 6 + (Row - 6 + H + N) % N; Mode->Audio->Flat(TEXT("Tick"), .5f); } else Turn(H); }
    }
    else if (S >= Friends) { if (V || H) { if (H && S == Lobby && Row >= 4 && Row <= 8) Turn(H); else { Row = Beside(H, V); Mode->Audio->Flat(TEXT("Tick"), .5f); } } }
    else
    {
    if (V && S == Paused) { static const int32 Down[] = {0, 1, 2, 3, 6, 5, 4}; int32 At = 0; while (At < 6 && Down[At] != Row) ++At; do At = (At + V + 7) % 7; while (Down[At] == 1 && Online()); Row = Down[At]; Mode->Audio->Flat(TEXT("Tick"), .5f); } else if (V) { Row = (Row + V + Rows()) % Rows(); Mode->Audio->Flat(TEXT("Tick"), .5f); } if (H) { if (S == Table) { Row = (Row + H + 3) % 3; Mode->Audio->Flat(TEXT("Tick"), .5f); } else Turn(H); }
    }
    if (Hit({EKeys::Enter, EKeys::SpaceBar, EKeys::Gamepad_FaceButton_Bottom})) Act(Row, -1);
}
FReply SRaceHud::OnMouseButtonDown(const FGeometry& Geo, const FPointerEvent& E)
{
    const FVector2D P = Geo.AbsoluteToLocal(E.GetScreenSpacePosition()); for (int32 I = Hot.Num() - 1; I >= 0; --I) if (Hot[I].R.ContainsPoint(P)) { const auto H = Hot[I]; if (Mode) { if (bTyping && H.Row != 3) Name(true); Act(H.Row, H.Choice); } return FReply::Handled(); } if (bTyping) Name(true); return Screen() ? FReply::Handled() : FReply::Unhandled();
}
FReply SRaceHud::OnMouseMove(const FGeometry& Geo, const FPointerEvent& E) { if (E.GetCursorDelta().IsNearlyZero()) return FReply::Unhandled(); const FVector2D P = Geo.AbsoluteToLocal(E.GetScreenSpacePosition()); for (const auto& H : Hot) if (H.R.ContainsPoint(P) && !bTyping) { Row = H.Row; break; } return FReply::Unhandled(); }

int32 SRaceHud::OnPaint(const FPaintArgs& Args, const FGeometry& Geo, const FSlateRect& Cull, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const
{
    if (!Mode || !Mode->Courses.Num()) return Layer; const FVector2f Z = Geo.GetLocalSize(); const float S = FMath::Min(Z.X / 1920.f, Z.Y / 1080.f);
    FPage P{Geo, Out, Layer + 1, S, FVector2f((Z.X - 1920 * S) * .5f, (Z.Y - 1080 * S) * .5f), Z}; Hot.Reset(); Mess(P); Schug(P); Ticket(P); P.L += 4;
    switch (Screen()) { case Friends: FriendsPage(P); break; case Lobby: LobbyPage(P); break; case Joining: JoiningPage(P); break; case Trouble: TroublePage(P); break; case 1: Menu(P); break; case 2: PauseCard(P); break; case 3: Results(P); break; case 4: if (Mode->bTall) TallCard(P); else Card(P); break; default: Race(P); } return P.L + 8;
}
void SRaceHud::Zone(const FPage& P, float X, float Y, float W, float H, int32 R, int32 C) const { const FVector2f A = P.At(X, Y), B = P.At(X + W, Y + H); Hot.Add({FSlateRect(A.X, A.Y, B.X, B.Y), R, C}); }
void SRaceHud::Button(FPage& P, float X, float Y, float W, float H, int32 R, const FString& T, float Px, const FLinearColor& Fill, const FLinearColor& Letters) const
{
    const float In = Row == R ? Tapped * 4 : 0; P.Box(X + In, Y + In, W - In * 2, H - In * 2, Fill, H / 2 - In); if (Row == R) P.Ring(X - 5, Y - 5, W + 10, H + 10, Sun, H / 2 + 5, 5);
    ++P.L; P.Fit(T, X + W / 2, Y + H / 2, Px, W - H * .45f, Letters, true, .5f); --P.L; Zone(P, X, Y, W, H, R);
}
void SRaceHud::Choices(FPage& P, float X, float Y, float W, float H, float Px, int32 R, const TArray<FString>& Names, int32 On) const
{
    // Each choice gets the room its label needs, and the spare width is shared out. A long row of long names gets smaller letters.
    P.Box(X, Y - H / 2, W, H, Fade(Deep, .85f), H / 2); if (Row == R) P.Ring(X, Y - H / 2, W, H, Sun, H / 2, 3); ++P.L; float Sum = 0; for (const FString& N : Names) Sum += P.Wide(N, Px, true); const float Least = W - Names.Num() * 30; if (Sum > Least) { Px *= Least / Sum; Sum = Least; }
    const float Spare = (W - Sum) / Names.Num(); float A = X;
    for (int32 I = 0; I < Names.Num(); ++I) { const float B = P.Wide(Names[I], Px, true) + Spare; if (I == On) P.Box(A + 5, Y - H / 2 + 5, B - 10, H - 10, Sand, H / 2 - 5); Zone(P, A, Y - H / 2, B, H, R, I); ++P.L; P.Text(Names[I], A + B * .5f, Y, Px, I == On ? Ink : Sand, true, .5f); --P.L; A += B; } --P.L;
}
void SRaceHud::Toggle(FPage& P, float X, float Y, float W, float H, bool bOn, const FLinearColor& Off) const
{
    P.Box(X, Y, W, H, bOn ? Lagoon : Off, H / 2); ++P.L; P.Box(bOn ? X + W - H + 5 : X + 5, Y + 5, H - 10, H - 10, Sand, H / 2 - 5); --P.L;
}
void SRaceHud::Face(FPage& P, float X, float Y, float D, int32 R, float A, bool bPerson) const
{
    // A person has a ring around the face, a computer rival has none.
    R = FMath::Clamp(R, 0, Racers().Num() - 1); if (bPerson) P.Box(X - D * .07f, Y - D * .07f, D * 1.14f, D * 1.14f, Fade(Lagoon, A), D * .57f); ++P.L; P.Box(X, Y, D, D, Fade(Racers()[R].Paint, A), D / 2); ++P.L; P.Image(Pic(FString(TEXT("Face_")) + Racers()[R].Id), X + D * .04f, Y + D * .04f, D * .92f, D * .92f, Fade(FLinearColor::White, A)); P.L -= 2;
}
void SRaceHud::Pill(FPage& P, float Right, float Y, const FString& T, const FLinearColor& Dot, float A) const { const float W = P.Wide(T, 28, true) + 86, X = Right - W; P.Box(X, Y, W, 58, Fade(Ink, .84f * A), 29); ++P.L; P.Box(X + 26, Y + 22, 14, 14, Fade(Dot, A), 7); P.Text(T, X + 58, Y + 29, 28, Fade(Sand, A), true); --P.L; }
void SRaceHud::Menu(FPage& P) const
{
    const auto& S = Mode->Setup; const float T = Since, In = FMath::Clamp(T * 3, 0.f, 1.f);
    Backdrop(P, 1180); { FPage Q = P; Q.O.X = 0; if (const float W = Mode->GetWorld()->GetTimeSeconds(); W < 1.9f) { const FLinearColor C = Fade(Ink, FMath::Clamp((1.9f - W) * 2, 0.f, 1.f)); Q.Sweep(0, P.Size.X / P.S * 1.02f, C, C); } } ++P.L; const float X = 96;
    Logo(P, X, 158, 92); P.Wave(X, 224, 680, Since, In);
    float Y = 290; auto Label = [&](const TCHAR* L, int32 R) { P.Text(L, X, Y, 24, Row == R ? Sun : Fade(Sand, .72f), false); };
    Label(TEXT("Course"), 0); Choices(P, X + 150, Y, 530, 56, 25, 0, CourseTitles(), S.Course); Y += 64; Label(TEXT("Mode"), 1); Choices(P, X + 150, Y, 530, 56, 25, 1, {ModeName[0], ModeName[1]}, S.bBalagan ? 0 : 1); Y += 40;
    // Every racer there is, five to a row.
    const int32 N = Racers().Num(); const float W = 98; const int32 Lines = (N + 4) / 5; Y += W / 2; Label(TEXT("Racer"), 2); Y -= W / 2;
    for (int32 I = 0; I < N; ++I)
    {
        const float A = X + 150 + I % 5 * (W + 10), B = Y + I / 5 * (W + 10); const bool On = S.Racer == I; P.Box(A, B, W, W, On ? Sand : Fade(Racers()[I].Paint * .55f + Deep * .45f, .95f), 18); if (On) P.Ring(A - 4, B - 4, W + 8, W + 8, Row == 2 ? Sun : Coral, 21, 5);
        ++P.L; P.Image(Pic(FString(TEXT("Face_")) + Racers()[I].Id), A + 4, B + 3, W - 8, W - 3); --P.L; Zone(P, A, B, W + 10, W + 10, 2, I);
    }
    Y += Lines * (W + 10) + 32; if (Dusk()) NoLight(P, X, Y, 530, 56, 25); else { Label(TEXT("Light"), 3); Choices(P, X + 150, Y, 530, 56, 25, 3, {LightName[0], LightName[1]}, S.bSunset); } Y += 64; Label(TEXT("Rivals"), 4); Choices(P, X + 150, Y, 530, 56, 25, 4, {LevelName[0], LevelName[1], LevelName[2]}, S.Level); Y += 72;
    P.Text(TEXT("Cool and Quiet"), X, Y - 14, 24, Row == 9 ? Sun : Sand, true); P.Text(TEXT("Less heat, simpler picture"), X, Y + 15, 22, Fade(Sand, .72f), false);
    Toggle(P, X + 584, Y - 25, 96, 50, Mode->Cool(), Fade(Deep, .85f)); if (Row == 9) P.Ring(X + 579, Y - 30, 106, 60, Sun, 30, 4); Zone(P, X, Y - 32, 680, 64, 9); Y += 48;
    // With whoever is online, alone, or with friends.
    Button(P, X, Y, 680, 84, 5, TEXT("Race Online"), 42, Coral, Dark); Y += 98; const float Bw = PLATFORM_WASM ? 332 : 276;
    Button(P, X, Y, Bw, 76, 6, Mode->Soon ? TEXT("Loading Track") : TEXT("Race Solo"), 34, Sun, Dark); Button(P, X + Bw + 16, Y, Bw, 76, 7, TEXT("Race Friends"), 34, Lagoon, Ink); if (!PLATFORM_WASM) Button(P, X + 584, Y, 96, 76, 8, TEXT("Quit"), 24, Fade(Deep, .85f), Sand);
    if (const int32 On = Counter::Now(); On > 1) { const FString Tx = FString::Printf(TEXT("%s Playing Now"), *FText::AsNumber(On).ToString()); const float Wd = P.Wide(Tx, 28, true) + 86; P.Box(1864 - Wd, 48, Wd, 58, Fade(Ink, .80f), 29); ++P.L; P.Box(1864 - Wd + 26, 70, 14, 14, Lagoon, 7); P.Text(Tx, 1836, 77, 28, Sand, true, 1); }
    // Who and where, beside the kart.
    const auto& R = Racers()[S.Racer]; const auto& C = Mode->Course(); const float Rx = 1824; const FString Said = FString::Printf(TEXT("\u201C%s\u201D"), R.Line);
    { const float Wd = FMath::Max(P.Wide(R.Name, 62, true), P.Wide(Said, 28, false)) + 80; P.Box(Rx + 40 - Wd, 764, Wd, 250, Fade(Ink, .80f), 34); ++P.L; }
    P.Text(R.Name, Rx, 862, 62, Sand, true, 1); P.Text(R.Hebrew, Rx, 802, 34, Sun, true, 1); P.Text(Said, Rx, 922, 28, Sand, false, 1);
    P.Text(FString::Printf(TEXT("%s   %.1f km"), *CourseTitle(S.Course), C.Length / 1000), Rx, 974, 26, Fade(Sand, .8f), true, 1);
}
void SRaceHud::Race(FPage& P) const
{
    const AKart* K = Mode->Player(); if (!K) return; const auto& C = Mode->Course(); const float T = Mode->PhaseTime; const int32 N = Mode->Karts.Num();
    if (Mode->Phase == EPhase::Grid)
    {
        const float A = FMath::Clamp(T * 2.5f, 0.f, 1.f); P.Text(CourseTitle(Mode->Setup.Course), 96, 130, 108, Fade(Sand, A), true, 0, 4); P.Text(Mode->Setup.Course < 3 ? FString(TEXT("Carlton to Charles Clore Park")) : C.Places.Num() > 1 ? C.Places[0].Value + TEXT(" to ") + C.Places.Last().Value : FString(), 100, 212, 34, Fade(Sun, A), true, 0, 3); P.Wave(100, 262, 420, T, A); Keys(P, 960, 932); return;
    }
    if (Mode->Phase == EPhase::Count || Mode->Phase == EPhase::Race) { Tags(P); P.L += 4; }
    const float Live = Mode->Phase == EPhase::Done ? FMath::Clamp(1.2f - T, 0.f, 1.f) : 1;
    // Place.
    const float Q = 1 + .35f * RankPop * RankPop; const FString Num = FString::FromInt(K->Rank); P.Text(Num, 72, 118, 150 * Q, Fade(K->Rank == 1 ? Sun : Sand, Live), true, 0, 6); const float Nw = P.Wide(Num, 150 * Q, true); P.Text(Nth(K->Rank), 80 + Nw, 82, 44, Fade(Sand, Live), true, 0, 4); P.Text(FString::Printf(TEXT("of %d"), N), 82 + Nw, 142, 32, Fade(Sand, .9f * Live), false, 0, 3);
    // The leader, the player and whoever is just ahead and just behind.
    const int32 Mine = K->Rank - 1; int32 Line = 0;
    for (int32 I = 0; I < Mode->Order.Num(); ++I)
    {
        if (I != 0 && FMath::Abs(I - FMath::Clamp(Mine, 2, N - 2)) > 1) continue;
        const AKart& O = *Mode->Karts[Mode->Order[I]]; const float Y = 214 + Line++ * 46; const bool Me = &O == K; P.Box(64, Y, 340, 40, Me ? Fade(Sand, .95f * Live) : Fade(Ink, .84f * Live), 20); ++P.L; Face(P, 67, Y + 3, 34, O.Racer, Live, O.Who >= 0 && !Me);
        const bool bPerson = O.Who >= 0; const FString Nm = bPerson ? Known(O) : FString(Racers()[O.Racer].Name).Replace(TEXT(" the "), TEXT(" ")); const FLinearColor Nc = Fade(Me ? Ink : Sand, bPerson || Me || !Online() ? Live : .68f * Live); P.Text(FString::FromInt(I + 1), 112, Y + 20, 20, Nc, Me || bPerson); P.Fit(Nm, 136, Y + 20, 20, 176, Nc, Me || bPerson); const FString Gp = O.bDone ? Clock(O.Finish) : I ? FString::Printf(TEXT("+%.1f"), Mode->Gap(Mode->Order[I])) : FString(); if (!Gp.IsEmpty()) P.Text(Gp, 390, Y + 20, 18, Fade(Me ? Ink : Sand, .85f * Live), false, 1); --P.L;
    }
    // The coast from Carlton to Clore, with everyone on it.
    const float Bx = 560, Bw = 800; P.Box(Bx - 10, 52, Bw + 20, 16, Fade(Ink, .62f * Live), 8); ++P.L; P.Box(Bx - 6, 56, FMath::Max(8.f, Bw * K->Along / C.Length + 12), 8, Fade(Lagoon, Live), 4); for (const auto& L : C.Places) P.Box(Bx + Bw * L.Key / C.Length - 2, 55, 4, 10, Fade(Sand, .7f * Live), 2); ++P.L;
    for (int32 I = N - 1; I >= 0; --I) { const AKart& O = *Mode->Karts[Mode->Order[I]]; if (&O == K) continue; const float X = Bx + Bw * O.Along / C.Length; P.Box(X - 9, 51, 18, 18, Fade(Ink, Live), 9); P.Box(X - 7, 53, 14, 14, Fade(Racers()[O.Racer].Paint, Live), 7); } { const float X = Bx + Bw * K->Along / C.Length; ++P.L; P.Box(X - 16, 44, 32, 32, Fade(Sand, Live), 16); P.Box(X - 11, 49, 22, 22, Fade(Coral, Live), 11); }
    if (ZoneAt > 0) { const float A = FMath::Min(1.f, ZoneAt * 2) * Live, Wd = P.Wide(Beach, 30, true) + 56; ++P.L; P.Box(960 - Wd * .5f, 84, Wd, 48, Fade(Ink, .86f * A), 24); ++P.L; P.Text(Beach, 960, 107, 30, Fade(Sand, A), true, .5f); }
    P.Text(Clock(K->bDone ? K->Finish : Mode->Clock()), 1848, 76, 52, Fade(Sand, Live), true, 1, 4); P.Text(FString::Printf(TEXT("%d m to go"), FMath::Max(0, int32(C.Length - 26 - K->Along))), 1848, 126, 26, Fade(Sand, Live), false, 1, 3);
    // Speed and revs. The corner under them, 1600 to 1848 by 1034 to 1072, belongs to the page on every screen.
    const float V = FMath::Max(0.f, float(K->Sim.V.Size()) * 3.6f); P.Text(FString::FromInt(FMath::RoundToInt(V)), 1848, 906, 150, Fade(K->Sim.Boost > 0 ? Lagoon : Sand, Live), true, 1, 6); P.Text(TEXT("km/h"), 1848, 990, 28, Fade(Sand, Live), false, 1, 3);
    const float Rev = FMath::Clamp((K->Sim.Rpm - 2000) / 10500, 0.f, 1.f); for (int32 I = 0; I < 16; ++I) { const float U = I / 15.f; P.Box(1562 + I * 18.2f, 812 - U * 16, 13, 14 + U * 16, U <= Rev ? Fade(U > .85f ? Red : U > .65f ? Sun : Lagoon, Live) : Fade(Ink, .55f * Live), 4); }
    if (Mode->Setup.bBalagan)
    {
        const float X = 72, Y = 876; const bool Roll = K->ItemRoll > 0; static TArray<int32> Have; if (!Have.Num()) for (int32 J = 0; J < int32(EItem::Count); ++J) if (Pic(ItemText(J).Icon)) Have.Add(J);
        const int32 I = K->Item < 0 ? -1 : Roll && Have.Num() ? Have[int32(Mode->GetWorld()->GetRealTimeSeconds() * 14) % Have.Num()] : K->Item;
        if (I >= 0) { P.Box(X, Y, 140, 140, Fade(Ink, .66f * Live), 34); P.Ring(X, Y, 140, 140, Roll ? Fade(Sand, .5f * Live) : Fade(Sun, Live), 34, 5); } ++P.L; if (I >= 0) P.Image(Pic(ItemText(I).Icon) ? Pic(ItemText(I).Icon) : Pic(TEXT("Item_Cooler")), X + 14, Y + 14, 112, 112, Fade(FLinearColor::White, Live));
        if (I >= 0 && !Roll) { P.Fit(ItemText(I).Name, X + 162, Y + 46, 34, 570, Fade(Sand, Live), true, 0, 3); P.Fit(ItemText(I).What, X + 162, Y + 84, 22, 570, Fade(Sand, Live), false, 0, 2); const float U = Used[UseItem] ? 0.f : 7 * FMath::Abs(FMath::Sin(Since * 5)); P.Box(X + 98 - U, Y + 100 - U, 48 + U * 2, 48 + U * 2, Fade(Sun, Live), 14); ++P.L; P.Text(KeyFor('E'), X + 122, Y + 124, 28, Fade(Ink, Live), true, .5f); }
        // Chickpeas picked up so far.
        if (K->Beans > 0) { const float U = 1 + .4f * BeanPop * BeanPop, By = Y - 40; P.Box(X, By - 26, 116, 52, Fade(Ink, .78f * Live), 26); ++P.L; P.Image(Pic(TEXT("Chickpeas")), X + 34 - 22 * U, By - 22 * U, 44 * U, 44 * U, Fade(FLinearColor::White, Live)); P.Text(FString::FromInt(K->Beans), X + 82, By, 32 * U, Fade(BeanPop > 0 || K->Beans >= 10 ? Sun : Sand, Live), true, .5f); --P.L; }
        // The slide's three stages, each with its own color. The word is what letting go now would give.
        if (K->Drift > .1f)
        {
            float Part; const int32 Has = FHands::Stage(K->Drift, Part); const FLinearColor Tones[] = {Sand, Lagoon, Sun, Coral}; P.Box(828, 856, 264, 22, Fade(Ink, .7f), 11); ++P.L;
            for (int32 J = 0; J < 3; ++J) { const float U = J < Has ? 1.f : J == Has ? Part : 0.f; P.Box(832 + J * 86, 860, 84, 14, Fade(Sand, .16f), 7); if (U > .02f) P.Box(832 + J * 86, 860, FMath::Max(14.f, 84 * U), 14, Has == 3 ? Coral : Tones[J < Has ? Has : FMath::Min(3, Has + 1)], 7); }
        }
    }
    Hints(P, Live);
    if (Mode->Phase == EPhase::Count && T < 3) { const int32 X = 3 - int32(T); const float U = FMath::Frac(T); P.Text(FString::FromInt(X), 960, 430, 300 * Pop(U * 5), Fade(X == 1 ? Coral : X == 2 ? Sun : Sand, FMath::Min(1.f, (1 - U) * 4)), true, .5f, 9); }
    if (Mode->Phase == EPhase::Race && T < 1.3f) P.Text(TEXT("\u05D9\u05D0\u05DC\u05DC\u05D4!"), 960, 430, 260 * Pop(T * 5), Fade(Lagoon, FMath::Min(1.f, (1.3f - T) * 3)), true, .5f, 9);
    if (K->Wrong > .7f && Mode->Phase == EPhase::Race) { P.Box(700, 330, 520, 110, Fade(Red, .94f), 55); ++P.L; P.Text(TEXT("Wrong Way"), 960, 385, 62, Sand, true, .5f); }
    else if (K->Stuck > 1.6f && Mode->Phase == EPhase::Race) { P.Box(760, 340, 400, 84, Fade(Ink, .8f), 42); ++P.L; P.Text(KeyFor('R') + TEXT("  Back on Track"), 960, 382, 34, Sand, true, .5f); }
    if (Mode->CallLeft > 0 && !(Mode->Phase == EPhase::Race && T < 1.3f)) { const float A = FMath::Min(1.f, Mode->CallLeft * 4); FLinearColor Cc = Mode->CallColor; P.Text(Mode->CallBig, 960, 246, 118, Fade(Cc, A), true, .5f, 7); P.Text(Mode->CallSmall, 960, 332, 38, Fade(Sand, A), true, .5f, 4); }
    if (NoteLeft > 0) { const float A = FMath::Min(1.f, NoteLeft * 3), W = FMath::Min(560.f, FMath::Max(P.Wide(NoteBig, 28, true), P.Wide(NoteSmall, 21, false)) + 56), Y = 724; P.Box(72, Y, W, 82, Fade(Ink, .84f * A), 24); ++P.L; P.Fit(NoteBig, 100, Y + (NoteSmall.IsEmpty() ? 41 : 29), 28, W - 52, Fade(Sun, A)); P.Fit(NoteSmall, 100, Y + 58, 21, W - 52, Fade(Sand, A), false); --P.L; }
    if (Online() && !Why().IsEmpty()) Pill(P, 1848, 162, TEXT("Reconnecting"), Coral, Live); else if (Poor > 0) Pill(P, 1848, 162, TEXT("Slow Connection"), Sun, FMath::Min(1.f, Poor * 2) * Live);
    if (Mode->Phase == EPhase::Done) { const float U = FMath::Min(T * 3, 1.f); P.Text(K->Rank == 1 ? TEXT("\u05D0\u05DC\u05D5\u05E3!") : TEXT("\u05E1\u05D9\u05D5\u05DD!"), 960, 190, 190 * Pop(U), Sun, true, .5f, 9); }
}
FString SRaceHud::KeyFor(TCHAR Letter) const
{
    if (bPad) switch (Letter) { case 'E': return TEXT("X"); case 'R': return TEXT("Y"); case 'C': return TEXT("R3"); case 'H': return TEXT("L3"); case 'N': return TEXT("D-pad Up"); }
    return FString::Chr(Page::Key(Letter));
}
void SRaceHud::Arrow(FPage& P, float X, float Y, float R, int32 Way, const FLinearColor& C) const
{
    // Way: 0 up, 1 right, 2 down, 3 left. The typeface has no arrows.
    const FVector2f D[] = {{0, -1}, {1, 0}, {0, 1}, {-1, 0}}, F = D[Way], N(-F.Y, F.X), At(X, Y), Tip = At + F * R; P.Line({At - F * R, Tip}, C, R * .42f); P.Line({Tip + (N - F) * R * .85f, Tip, Tip - (N + F) * R * .85f}, C, R * .42f);
}
void SRaceHud::Keys(FPage& P, float Cx, float Y) const
{
    // Driving takes two places: the letters and the arrows, or the triggers and the stick. No items in Simulation.
    const FString Four = FString::Chr(Page::Key('W')) + FString::Chr(Page::Key('A')) + FString::Chr(Page::Key('S')) + FString::Chr(Page::Key('D')); const bool bItems = Mode->Setup.bBalagan;
    TArray<TPair<FString, FString>> All = {{bPad ? TEXT("B") : TEXT("Space"), bItems ? TEXT("Slide") : TEXT("Handbrake")}}; if (bItems) All.Add({KeyFor('E'), TEXT("Use Item")});
    All.Append({{KeyFor('R'), TEXT("Back on Track")}, {KeyFor('C'), TEXT("Camera")}, {KeyFor('H'), TEXT("Horn")}, {KeyFor('N'), TEXT("Radio")}, {bPad ? TEXT("Menu") : TEXT("Esc"), TEXT("Pause")}});
    const float Step = 190, W = Step * (All.Num() + 2); float X = Cx - W / 2; P.Box(X - 16, Y - 62, W + 32, 124, Fade(Ink, .72f), 30); ++P.L;
    auto Cap = [&](const FString& T) { P.Box(X + 11, Y - 40, Step - 22, 46, Sand, 12); ++P.L; if (T.IsEmpty()) for (int32 I = 0; I < 4; ++I) { static const int32 Way[] = {3, 0, 2, 1}; Arrow(P, X + Step / 2 + (I - 1.5f) * 34, Y - 17, 10, Way[I], Ink); } else P.Text(T, X + Step / 2, Y - 17, 24, Ink, true, .5f); --P.L; };
    P.Text(TEXT("Drive"), X + Step, Y + 32, 24, Sand, true, .5f); Cap(bPad ? FString(TEXT("Triggers")) : Four); X += Step; Cap(bPad ? FString(TEXT("Left Stick")) : FString()); X += Step;
    for (const auto& R : All) { P.Text(R.Value, X + Step / 2, Y + 32, 24, Sand, true, .5f); Cap(R.Key); X += Step; }
}
void SRaceHud::SetHints(bool b)
{
    bHints = b; const FString File = FPaths::ProjectSavedDir() / TEXT("nohints.txt"); if (b) IFileManager::Get().Delete(*File); else FFileHelper::SaveStringToFile(TEXT("1"), *File);
    if (b) for (float& U : Used) U = 0;
}
void SRaceHud::Watch()
{
    // Whatever was touched last is what the controls are shown for.
    auto* PC = Mode->GetWorld()->GetFirstPlayerController(); if (!PC) return;
    static const FKey Pad[] = {EKeys::Gamepad_FaceButton_Bottom, EKeys::Gamepad_FaceButton_Right, EKeys::Gamepad_FaceButton_Left, EKeys::Gamepad_FaceButton_Top, EKeys::Gamepad_LeftShoulder, EKeys::Gamepad_RightShoulder, EKeys::Gamepad_Special_Left, EKeys::Gamepad_Special_Right, EKeys::Gamepad_LeftThumbstick, EKeys::Gamepad_RightThumbstick, EKeys::Gamepad_DPad_Up, EKeys::Gamepad_DPad_Down, EKeys::Gamepad_DPad_Left, EKeys::Gamepad_DPad_Right};
    static const FKey Board[] = {EKeys::Up, EKeys::Down, EKeys::Left, EKeys::Right, EKeys::SpaceBar, EKeys::Enter, EKeys::Escape, EKeys::LeftShift, EKeys::RightShift, EKeys::W, EKeys::A, EKeys::S, EKeys::D, EKeys::Z, EKeys::Q, EKeys::E, EKeys::R, EKeys::C, EKeys::H, EKeys::N, EKeys::P};
    for (const FKey& K : Board) if (PC->WasInputKeyJustPressed(K)) { bPad = false; return; }
    for (const FKey& K : Pad) if (PC->WasInputKeyJustPressed(K)) { bPad = true; return; }
    for (const FKey& K : {EKeys::Gamepad_LeftX, EKeys::Gamepad_LeftY, EKeys::Gamepad_LeftTriggerAxis, EKeys::Gamepad_RightTriggerAxis}) if (FMath::Abs(PC->GetInputAnalogKeyState(K)) > .5f) { bPad = true; return; }
}
void SRaceHud::TickHints(float Dt)
{
    const AKart* K = Mode->Player(); if (!K || Mode->Phase == EPhase::Menu || Mode->Phase == EPhase::Grid) { for (int32 I = 0; I < HintCount; ++I) Used[I] = HintIn[I] = 0; HintAside = 0; bHeld = false; return; }
    const bool bRace = Mode->Phase == EPhase::Race, bLost = bRace && (K->Stuck > 1.6f || K->Wrong > .7f), bHas = Mode->Setup.bBalagan && K->Item >= 0 && K->ItemRoll <= 0; if (Mode->Paused()) return;
    if (bRace)
    {
        // Seconds of use, enough to know that it was meant.
        if (K->Input.Throttle > .3f) Used[Go] += Dt / 2.5f; if (FMath::Abs(K->Input.Steer) > .3f) Used[Steer] += Dt / 1.5f; if (K->Input.Hand) Used[Slide] += Dt / .8f; if (bHeld && K->Item < 0) Used[UseItem] = 1; bHeld = bHas;
        // Nobody has to practise going back to the track: that one stays as long as there is something else to learn.
        if (Used[Go] >= 1 && Used[Steer] >= 1 && Used[Slide] >= 1) Used[Back] += Dt / 2;
        if (bLost) { Used[Go] = Used[Steer] = 0; Used[Back] = 0; }
    }
    HintAside = FMath::FInterpConstantTo(HintAside, bHas ? 1.f : 0.f, Dt, 4.f);
    const bool On[HintCount] = {Used[Go] < 1, bLost, Used[Steer] < 1, Used[Slide] < 1, bHas && Used[UseItem] < 1, Used[Back] < 1};
    for (int32 I = 0; I < HintCount; ++I) HintIn[I] = FMath::FInterpConstantTo(HintIn[I], bHints && On[I] && Mode->Phase != EPhase::Done ? 1.f : 0.f, Dt, 3.f);
}
void SRaceHud::Hints(FPage& P, float Live) const
{
    // One dark strip above the Na Nach words, as wide as what is left to show. It moves aside for the name of an item.
    struct FCap { FString T; int32 Way = -1; }; struct FItem { int32 I; TArray<FCap> Caps; const TCHAR* What; }; auto Of = [](TCHAR C) { return FCap{FString::Chr(Page::Key(C))}; };
    TArray<FItem> All; const TCHAR* Skid = Mode->Setup.bBalagan ? TEXT("Slide") : TEXT("Handbrake");
    if (bPad) All = {{Go, {{TEXT("RT")}}, TEXT("Go")}, {Reverse, {{TEXT("LT")}}, TEXT("Reverse")}, {Steer, {{TEXT("Left Stick")}}, TEXT("Steer")}, {Slide, {{TEXT("B")}}, Skid}, {UseItem, {{KeyFor('E')}}, TEXT("Use Item")}, {Back, {{KeyFor('R')}}, TEXT("Back on Track")}};
    else All = {{Go, {{FString(), 0}, Of('W')}, TEXT("Go")}, {Reverse, {{FString(), 2}, Of('S')}, TEXT("Reverse")}, {Steer, {{FString(), 3}, {FString(), 1}, Of('A'), Of('D')}, TEXT("Steer")}, {Slide, {{TEXT("Space")}}, Skid}, {UseItem, {Of('E')}, TEXT("Use Item")}, {Back, {Of('R')}, TEXT("Back on Track")}};
    constexpr float H = 40, Gap = 6, Y = 966; auto Broad = [&](const FCap& C) { return C.Way >= 0 ? H : FMath::Max(H, P.Wide(C.T, 23, true) + 24); };
    float Sum = 0, Most = 0; TArray<float> Wide; for (const FItem& A : All) { float W = 12 + P.Wide(A.What, 25, true) + 34; for (const FCap& C : A.Caps) W += Broad(C) + Gap; Wide.Add(W); const float U = FMath::SmoothStep(0.f, 1.f, HintIn[A.I]); Sum += W * U; Most = FMath::Max(Most, HintIn[A.I]); }
    if (Most <= .01f) return; const float Seen = Most * Live; float X = 960 - Sum / 2;
    if (const AKart* K = Mode->Player(); K && K->Item >= 0 && HintAside > 0) { const auto& Tx = ItemText(K->Item); const float Clear = 234 + FMath::Min(570.f, FMath::Max(P.Wide(Tx.Name, 34, true), P.Wide(Tx.What, 22, false))) + 56; X = FMath::Lerp(X, FMath::Max(X, Clear), FMath::SmoothStep(0.f, 1.f, HintAside)); }
    P.Box(X - 20, Y - 31, Sum + 40 - 34 + 14, 62, Fade(Ink, .80f * Seen), 31); ++P.L;
    for (int32 J = 0; J < All.Num(); ++J)
    {
        // A hint on its way in or out is only seen while there is nearly room for it.
        const FItem& A = All[J]; const float U = FMath::SmoothStep(0.f, 1.f, HintIn[A.I]), V = FMath::Clamp(U * 2.5f - 1.5f, 0.f, 1.f) * Live; float At = X; X += Wide[J] * U; if (V <= .01f) continue; const FLinearColor Tone = Fade(A.I == UseItem ? Sun : Sand, V);
        for (const FCap& C : A.Caps) { const float W = Broad(C); P.Box(At, Y - H / 2, W, H, Tone, 11); ++P.L; if (C.Way >= 0) Arrow(P, At + W / 2, Y, 9, C.Way, Fade(Ink, V)); else P.Text(C.T, At + W / 2, Y, 23, Fade(Ink, V), true, .5f); --P.L; At += W + Gap; }
        P.Text(A.What, At + 6, Y, 25, Tone, true);
    }
    --P.L;
}
void SRaceHud::PauseCard(FPage& P) const
{
    // With other people the race goes on behind the card, so more of it shows through and there is no starting over.
    const bool bNet = Online(); { FPage Q = P; Q.O = FVector2f::ZeroVector; Q.Box(0, 0, P.Size.X / P.S, P.Size.Y / P.S, Fade(Ink, bNet ? .30f : .55f), 0); } ++P.L; const float Top = bNet ? 160 : 140;
    P.Box(700, Top, 520, bNet ? 602 : 642, Fade(Ink, .95f), 36); ++P.L; P.Text(bNet ? TEXT("Race Menu") : TEXT("Paused"), 960, Top + 64, 54, Sand, true, .5f); if (bNet) P.Text(TEXT("The race is still going"), 960, Top + 118, 26, Sun, false, .5f);
    static const TCHAR* L[] = {TEXT("Resume"), TEXT("Restart"), TEXT("Music"), TEXT("Sound"), TEXT("Main Menu"), TEXT("Cool and Quiet"), TEXT("Show Controls")}; float Y = Top + (bNet ? 158 : 118); constexpr float H = 62;
    for (int32 I : {0, 1, 2, 3, 6, 5, 4})
    {
        if (I == 1 && bNet) continue; const bool On = Row == I; P.Box(740, Y, 440, H, On ? Sand : Deep, H / 2); ++P.L;
        if (I == 2 || I == 3) { const float V = I == 2 ? Mode->Audio->MusicLevel : Mode->Audio->SoundLevel; P.Text(L[I], 772, Y + H / 2, 28, On ? Ink : Sand); for (int32 J = 1; J <= 10; ++J) { P.Box(890 + J * 24, Y + H / 2 - 13, 16, 26, V * 10 + .5f >= J ? Coral : Fade(On ? Ink : Sand, .22f), 5); Zone(P, 886 + J * 24, Y, 24, H, I, J); } }
        else if (I == 5) { P.Text(L[I], 772, Y + 21, 28, On ? Ink : Sand); P.Text(TEXT("Less heat, simpler picture"), 772, Y + 46, 20, Fade(On ? Ink : Sand, .8f), false); Toggle(P, 1078, Y + 10, 82, 42, Mode->Cool(), Fade(On ? Ink : Sand, .3f)); }
        else if (I == 6) { P.Text(L[I], 772, Y + H / 2, 28, On ? Ink : Sand); Toggle(P, 1078, Y + 10, 82, 42, bHints, Fade(On ? Ink : Sand, .3f)); }
        else P.Text(I == 4 && bNet ? TEXT("Leave Race") : L[I], 960, Y + H / 2, 30, On ? Ink : Sand, true, .5f); --P.L; if (I != 2 && I != 3) Zone(P, 740, Y, 440, H, I, -1); Y += H + 11;
    }
    Keys(P, 960, 860);
}
void SRaceHud::Results(FPage& P) const
{
    const AKart* K = Mode->Player(); if (!K) return; const float In = FMath::Clamp(Since * 3, 0.f, 1.f); { FPage Q = P; Q.O.X = 0; Q.Sweep(0, 1240 + P.O.X / P.S, Fade(Ink, .94f * In), Fade(Ink, 0)); } ++P.L; const float X = 96; const bool bNet = Online(), bGoing = Link() == EOnline::Racing;
    P.Text(FString::Printf(TEXT("%d%s"), K->Rank, Nth(K->Rank)), X, 138, 150, K->Rank == 1 ? Sun : Sand); P.Text(K->bDone ? Clock(K->Finish) : FString(TEXT("Time Ran Out")), X + 780, 108, K->bDone ? 60 : 44, Sand, true, 1); P.Text(CourseTitle(Mode->Setup.Course), X + 780, 166, 28, Fade(Sand, .8f), false, 1); P.Wave(X, 236, 780, Since, In);
    // The rows share the height, however many raced.
    const float Step = FMath::Min(68.f, 556.f / FMath::Max(1, Mode->Order.Num())), H = Step - 8;
    for (int32 I = 0; I < Mode->Order.Num(); ++I)
    {
        const AKart& O = *Mode->Karts[Mode->Order[I]]; const float Y = 288 + I * Step; const bool Me = &O == K, bPerson = O.Who >= 0; P.Box(X, Y, 780, H, Me ? Sand : Fade(Deep, bNet && !bPerson ? .55f : .86f), H / 2); ++P.L; const FLinearColor C = Me ? Ink : Fade(Sand, bNet && !bPerson ? .66f : 1.f); P.Text(FString::FromInt(I + 1), X + 38, Y + H / 2, 30, C, true, .5f); Face(P, X + 74, Y + 5, H - 10, O.Racer, 1, bPerson && !Me);
        P.Fit(Known(O), X + 144, Y + H / 2, 27, 300, C, !bNet || bPerson); if (Mode->Setup.bBalagan && O.Landed) P.Text(FString::Printf(TEXT("%d %s"), O.Landed, O.Landed == 1 ? TEXT("hit") : TEXT("hits")), X + 560, Y + H / 2, 23, Fade(C, .8f), false, 1);
        const bool bOut = bNet && !bGoing && bPerson; P.Text(O.bDone ? Clock(O.Finish) : FString(bOut ? TEXT("Did Not Finish") : TEXT("Racing")), X + 750, Y + H / 2, O.bDone ? 27 : 24, O.bDone || Me || bOut ? C : Fade(Lagoon, bNet ? .86f + .14f * FMath::Sin(Since * 4 + I) : 1.f), true, 1); --P.L;
    }
    const FString L[] = {!bNet ? TEXT("Race Again") : bAgain ? TEXT("Waiting") : TEXT("Race Again"), Saved > 0 ? TEXT("Saved") : TEXT("Save Picture"), bNet ? TEXT("Leave") : TEXT("Main Menu")}; for (int32 I = 0; I < 3; ++I) Button(P, X + I * 264, 868, 252, 84, I, L[I], 30, I ? Fade(Deep, .92f) : bAgain && bNet ? Sand : Coral, I ? Sand : Dark);
    if (bGoing)
    {
        // Who is still out there, by name while the names fit in a line.
        TArray<FString> Out; for (int32 I : Mode->Order) if (const AKart& O = *Mode->Karts[I]; &O != K && O.Who >= 0 && !O.bDone) Out.Add(Known(O)); TArray<FString> Said;
        if (Out.Num() == 1) Said = {Out[0], TEXT(" is still racing")}; else if (Out.Num() == 2) Said = {Out[0], TEXT(" and "), Out[1], TEXT(" are still racing")}; else if (Out.Num()) Said = {FString::Printf(TEXT("%d people are still racing"), Out.Num())}; else Said = {TEXT("Counting the results")};
        P.Busy(X + 18, 1000, 11, Since, Sun); P.Parts(Said, X + 46, 1000, 27, Sand);
        if (Mode->Karts.IsValidIndex(Mode->Watching)) { const AKart& O = *Mode->Karts[Mode->Watching]; const FString N = Known(O); const float W = 208 + P.Wide(TEXT("Watching "), 32, false) + P.Wide(N, 32, true); P.Box(1824 - W, 932, W, 88, Fade(Ink, .84f), 44); ++P.L; Face(P, 1824 - W + 20, 944, 64, O.Racer, 1, true); P.Text(TEXT("Watching "), 1824 - W + 104, 976, 32, Fade(Sand, .8f), false); P.Text(N, 1824 - W + 104 + P.Wide(TEXT("Watching "), 32, false), 976, 32, Sand); P.Text(FString::Printf(TEXT("%d%s"), O.Rank, Nth(O.Rank)), 1824 - 30, 976, 32, Sun, true, 1); --P.L; }
    }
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
    P.Text(FString::Printf(TEXT("%s   %s"), R.Name, R.Hebrew), X, 730, 42, Sand); P.Text(FString::Printf(TEXT("%s in %s"), *CourseTitle(Mode->Setup.Course), *Clock(K->Finish)), X, 790, 36, Sand, false);
    if (Mode->Setup.bBalagan) P.Text(FString::Printf(TEXT("%d %s served, %d taken"), K->Landed, K->Landed == 1 ? TEXT("hit") : TEXT("hits"), K->Taken), X, 844, 36, Sand, false);
}
void SRaceHud::TallCard(FPage& P) const
{
    const AKart* K = Mode->Player(); if (!K) return; const auto& R = Racers()[K->Racer]; const int32 N = Mode->Karts.Num(); const float C = 960, W = 560;
    { TArray<FSlateGradientStop> T; T.Add({FVector2f(0, 0), Fade(Ink, .92f)}); T.Add({FVector2f(0, 430 * P.S), Fade(Ink, 0)}); FSlateDrawElement::MakeGradient(P.Out, P.L, P.G.ToPaintGeometry(FVector2f(608, 430) * P.S, FSlateLayoutTransform(P.At(656, 0))), T, Orient_Horizontal, ESlateDrawEffect::None); }
    { TArray<FSlateGradientStop> T; T.Add({FVector2f(0, 0), Fade(Ink, 0)}); T.Add({FVector2f(0, 170 * P.S), Fade(Ink, .90f)}); T.Add({FVector2f(0, 380 * P.S), Fade(Ink, .96f)}); FSlateDrawElement::MakeGradient(P.Out, P.L, P.G.ToPaintGeometry(FVector2f(608, 380) * P.S, FSlateLayoutTransform(P.At(656, 700))), T, Orient_Horizontal, ESlateDrawEffect::None); } ++P.L;
    float Lp = 74; while (P.Wide(TEXT("Tayelet Racer"), Lp, true) > W) Lp -= 2; Logo(P, C - W * .5f, 118, Lp); P.Wave(C - W * .5f, 172, W, 1, 1);
    P.Text(FString::Printf(TEXT("%d%s"), K->Rank, Nth(K->Rank)), C, 806, 118, K->Rank == 1 ? Sun : Sand, true, .5f); float Px = 54; while (P.Wide(Quip(K->Rank, N), Px, true) > W) Px -= 2; P.Text(Quip(K->Rank, N), C, 896, Px, Sun, true, .5f); P.Text(QuipLine(K->Rank, N), C, 944, 24, Fade(Sand, .85f), false, .5f);
    P.Text(FString::Printf(TEXT("%s, %s in %s"), R.Name, *CourseTitle(Mode->Setup.Course), *Clock(K->Finish)), C, 1000, 26, Sand, true, .5f);
}
void SRaceHud::Mess(FPage& P) const
{
    const AKart* K = Mode->Player(); if (!K || K->Splat <= 0 || Mode->View == EView::Orbit) return; const float U = K->Splat, A = FMath::Clamp(U * 2.2f, 0.f, 1.f), Sl = FMath::Square(1 - U) * 150, W = P.Size.X / P.S; FPage Q = P; Q.O = FVector2f::ZeroVector;
    struct FB { float X, Y, S, R; int32 K; }; static const FB B[] = {{.16f, .22f, 760, .3f, 1}, {.80f, .16f, 680, 2.1f, 2}, {.52f, .66f, 560, 4.f, 1}, {.90f, .70f, 640, 5.2f, 1}, {.10f, .78f, 520, 1.4f, 2}};
    for (const auto& X : B) Q.Image(Pic(FString::Printf(TEXT("Splat%d"), X.K)), X.X * W - X.S * .5f, X.Y * P.Size.Y / P.S - X.S * .5f + Sl, X.S, X.S * (1 + Sl * .002f), Fade(FLinearColor::White, A), X.R);
}
void SRaceHud::Schug(FPage& P) const
{
    // Hot sauce in the eyes: a smear that burns in time with the heart, tears running down through it, and lids that will not stay open.
    const AKart* K = Mode->Player(); if (!K || K->Schug <= 0 || Mode->Phase != EPhase::Race || Mode->View == EView::Orbit || Screen() > Paused) return;
    const float U = FMath::Clamp(K->Schug / FMath::Max(SchugLong, .1f), 0.f, 1.f), T = SchugAge, Beat = FMath::Pow(.5f + .5f * FMath::Sin(T * 8.5f), 2.f), A = FMath::Clamp(U * 1.7f, 0.f, 1.f), W = P.Size.X / P.S, H = P.Size.Y / P.S; FPage Q = P; Q.O = FVector2f::ZeroVector;
    Q.Box(0, 0, W, H, Fade(Hex(0xD81E08), (.07f + .12f * Beat) * A), 0); Q.Image(Pic(TEXT("Edge")), 0, 0, W, H, Fade(Hex(0xC81400), (.70f + .30f * Beat) * A)); ++Q.L;
    // The middle of the road stays clear enough to steer by.
    struct FB { float X, Y, S, R; int32 K; }; static const FB B[] = {{.13f, .27f, 940, -.25f, 1}, {.88f, .24f, 900, .30f, 2}, {.90f, .86f, 800, 3.5f, 1}, {.07f, .90f, 780, 2.75f, 2}, {.50f, .05f, 640, 1.4f, 1}};
    for (int32 I = 0; I < UE_ARRAY_COUNT(B); ++I) { const auto& X = B[I]; const float Z = X.S * (1 + .035f * Beat) * FMath::Lerp(1.5f, 1.f, FMath::Min(1.f, T * 9)), Sl = FMath::Square(1 - U) * (70 + 40 * I); Q.Image(Pic(FString::Printf(TEXT("Schug%d"), X.K)), X.X * W - Z * .5f, X.Y * H - Z * .5f + Sl, Z, Z, Fade(FLinearColor::White, FMath::Clamp(U * 2.4f - I * .16f, 0.f, 1.f)), X.R + .02f * FMath::Sin(T * 5 + I)); } ++Q.L;
    // Tears.
    for (int32 I = 0; I < 9; ++I) { const float X = (.06f + FMath::Frac(I * .377f) * .9f) * W, F = FMath::Frac(T * (.34f + .05f * (I % 4)) + I * .29f), Y = F * F * (H + 260) - 160, Z = 15 + I % 3 * 6; Q.Image(Pic(TEXT("Tear")), X, Y - Z * 5, Z * 2, Z * 8, Fade(FLinearColor::White, A * FMath::Min(1.f, T * 2))); } ++Q.L;
    // Shut tight as it lands, then blinking, less and less.
    auto Blink = [T](float At, float For) { return FMath::Max(0.f, 1 - FMath::Abs(T - At) / For); }; const float Lid = FMath::Max3(Blink(.10f, .16f) * .96f, Blink(.95f, .13f) * .62f, Blink(1.8f, .12f) * .44f) * H * .5f; if (Lid > 1) { const float E = FMath::Min(Lid * 1.6f, H * .3f), Y = Lid - E * .35f; Q.Box(0, 0, W, Y + 1, Hex(0x3A0F0A), 0); Q.Box(0, H - Y - 1, W, Y + 1, Hex(0x3A0F0A), 0); Q.Image(Pic(TEXT("Lid")), 0, Y, W, E); Q.Image(Pic(TEXT("Lid")), 0, H - Y - E, W, E, FLinearColor::White, PI); }
}
void SRaceHud::Ticket(FPage& P) const
{
    // A parking ticket, slapped on the glass.
    const AKart* K = Mode->Player(); if (!K || K->Slowed <= 0 || Mode->Phase != EPhase::Race || Mode->View == EView::Orbit || Screen() > Paused) return;
    const float U = FMath::Clamp(TicketAge / .16f, 0.f, 1.f), Off = FMath::Square(FMath::Max(0.f, 1 - K->Slowed / .35f)), W = 430, H = 560, Z = .93f * FMath::Lerp(1.9f, 1.f, U * U) * (1 - .04f * FMath::Exp(-TicketAge * 9) * FMath::Sin(TicketAge * 50)), A = FMath::Min(1.f, U * 2) * (1 - Off);
    const FGeometry G = P.G.MakeChild(FVector2f(W, H) * P.S, FSlateLayoutTransform(P.At(1370 + 40 * Off, 218 + 300 * Off)), FSlateRenderTransform(Concatenate(FScale2f(Z), FQuat2f(.11f + .5f * Off))), FVector2f(.5f, .5f));
    FPage Q{G, P.Out, P.L + 3, P.S, FVector2f::ZeroVector, FVector2f(W, H) * P.S}; const FLinearColor Pen = Fade(Ink, A);
    Q.Box(8, 12, W, H, Fade(FLinearColor::Black, .28f * A), 10); ++Q.L; Q.Box(0, 0, W, H, Fade(Hex(0xFFF9E8), A), 10); ++Q.L; Q.Box(0, 0, W, 122, Fade(Hex(0x1C5FA8), A), 10); Q.Box(0, 60, W, 62, Fade(Hex(0x1C5FA8), A), 0); ++Q.L;
    Q.Text(TEXT("\u05D3\u05D5\u05F4\u05D7 \u05D7\u05E0\u05D9\u05D4"), W / 2, 48, 62, Fade(FLinearColor::White, A), true, .5f); Q.Text(TEXT("Parking Ticket"), W / 2, 98, 24, Fade(FLinearColor::White, .9f * A), true, .5f);
    Q.Text(TEXT("חניה על הטיילת"), W - 30, 164, 34, Pen, true, 1); Q.Text(TEXT("Parked on the tayelet"), 30, 206, 24, Fade(Ink, .8f * A), false);   // on the promenade
    for (float Y : {236.f, 382.f}) for (float X = 30; X < W - 34; X += 16) Q.Box(X, Y, 9, 3, Fade(Ink, .35f * A), 1);
    Q.Text(TEXT("קנס"), W - 30, 272, 32, Pen, true, 1); Q.Text(TEXT("Fine"), 30, 272, 26, Fade(Ink, .8f * A), false); Q.Text(TEXT("\u20AA500"), W / 2, 330, 92, Fade(Red, A), true, .5f);
    Q.Text(TEXT("לא כולל את הגרר"), W - 30, 420, 30, Pen, true, 1); Q.Text(TEXT("Tow truck not included"), 30, 460, 23, Fade(Ink, .8f * A), false);
    float X = 30; for (int32 I = 0; X < W - 40; ++I) { const float B = 3 + I * 7 % 5 * 2; Q.Box(X, 492, B, 44, Pen, 0); X += B + 4 + I * 3 % 4 * 2; }
}
void SRaceHud::Tags(FPage& P) const
{
    // Names over the people, never the computer rivals: smaller and fainter with distance, one above another where they would touch, and gone where they would cover this player's own kart.
    auto* W = Mode->GetWorld(); auto* PC = W->GetFirstPlayerController(); const AKart* Me = Mode->Player(); int32 Vx = 0, Vy = 0; if (!PC || !PC->PlayerCameraManager || !Me) return; PC->GetViewportSize(Vx, Vy); if (Vx < 1 || Vy < 1) return;
    auto See = [&](const FVector& Cm, FVector2f& To) { FVector2D S; if (!PC->ProjectWorldLocationToScreen(Cm, S)) return false; To = (FVector2f(S.X / Vx * P.Size.X, S.Y / Vy * P.Size.Y) - P.O) / P.S; return true; };
    FBox2f Own(ForceInit); { const auto& Q = Me->Sim.Pose; for (float X : {-.9f, .9f}) for (float Y : {-.65f, .65f}) for (float Z : {.1f, 1.45f}) if (FVector2f S; See((Q.P + Q.Q.RotateVector(FVector(X, Y, Z))) * 100., S)) Own += S; }
    struct FTag { const AKart* K; int32 I; float D, Px, A, W, Up; FVector2f S; }; TArray<FTag> All; const FVector Eye = PC->PlayerCameraManager->GetCameraLocation();
    for (int32 I = 0; I < Mode->Karts.Num(); ++I)
    {
        const AKart& K = *Mode->Karts[I]; if (&K == Me || K.Who < 0) continue; FTag T; T.K = &K; T.I = I; const FVector Top = K.Crown() + FVector(0, 0, 14); T.D = float(FVector::Dist(Top, Eye)) / 100; bool bOn = !K.IsHidden() && T.D > 2.4f && T.D < 120 && See(Top, T.S);
        if (bOn) { FHitResult H; bOn = !W->LineTraceSingleByObjectType(H, Eye, Top, FCollisionObjectQueryParams(ECC_WorldStatic), FCollisionQueryParams(TEXT("Name"), false)); }
        // Eased, so that a name behind a tree for a moment does not flicker.
        FVector2f& Ease = TagAt.FindOrAdd(I, FVector2f::ZeroVector); Ease.X = FMath::Clamp(Ease.X + (bOn ? 1.f : -1.f) * float(FApp::GetDeltaTime()) * 5, 0.f, 1.f); if (!bOn) continue;
        T.Px = FMath::GetMappedRangeValueClamped(FVector2f(5, 60), FVector2f(29, 20), T.D); T.A = Ease.X * FMath::GetMappedRangeValueClamped(FVector2f(55, 115), FVector2f(1, 0), T.D); T.W = FMath::Min(P.Wide(Known(K), T.Px, true), 300.f) + T.Px * 1.5f; T.Up = 0; All.Add(T);
    }
    All.Sort([](const FTag& A, const FTag& B) { return A.D < B.D; }); TArray<FBox2f> Taken; int32 Shown = 0; if (const AKart* Slider = Mode->Player(); Slider && Slider->Drift > .1f && Mode->Setup.bBalagan) Taken.Add(FBox2f(FVector2f(816, 844), FVector2f(1104, 890))); const bool bCall = Mode->CallLeft > 0; const float L0 = -P.O.X / P.S, R0 = P.Size.X / P.S + L0;
    if (Mode->NaNach && Mode->NaNach->Talking()) Taken.Add(FBox2f(FVector2f(480, 140), FVector2f(1440, 280)));
    for (FTag& T : All)
    {
        const float H = T.Px * 1.5f; float Y = T.S.Y - H; const float X = T.S.X - T.W / 2; bool bFits = false; auto At = [&] { return FBox2f(FVector2f(X, Y), FVector2f(X + T.W, Y + H)); };
        for (int32 Try = 0; Try < 6 && !bFits; ++Try) { bFits = true; if (Own.bIsValid && At().Intersect(Own)) { Y = Own.Min.Y - H - 4; bFits = false; } for (const FBox2f& B : Taken) if (At().Intersect(B)) { Y = B.Min.Y - H - 5; bFits = false; break; } }
        // The nearest four at most. Too far from its kart to be read as its name, or over the readouts: left out.
        if (!bFits || Shown > 3 || T.S.Y - H - Y > H * 1.4f || (bCall && At().Intersect(FBox2f(FVector2f(560, 170), FVector2f(1360, 365)))) || (Mode->Phase == EPhase::Count && FMath::Abs(T.S.X - 960) < 130 + T.W / 2 && Y > 270) || X < L0 + 12 || X + T.W > R0 - 12 || Y < 146 || (X < 420 && Y < 460) || (X + T.W > 1540 && Y < 230)) { TagAt[T.I].X = 0; continue; }
        ++Shown; Taken.Add(At()); float& Up = TagAt[T.I].Y; const float Goal = T.S.Y - H - Y; Up += (Goal - Up) * FMath::Min(1.f, float(FApp::GetDeltaTime()) * 12); Y = T.S.Y - H - Up;
        P.Box(X, Y, T.W, H, Fade(Ink, .66f * T.A), H / 2); ++P.L; P.Box(X + H * .3f, Y + H * .33f, H * .34f, H * .34f, Fade(Lagoon, T.A), H * .17f); P.Fit(Known(*T.K), X + H * .8f, Y + H / 2, T.Px, 300, Fade(Sand, T.A)); --P.L;
    }
}
