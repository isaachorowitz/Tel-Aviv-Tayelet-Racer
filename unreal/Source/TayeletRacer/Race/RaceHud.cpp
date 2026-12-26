#include "RaceHud.h"
#include "Hands.h"
#include "RaceHudPage.h"
#include "Balagan.h"
#include "BonusArt.h"
#include "NaNach.h"
#include "Counter.h"
#include "Brushes/SlateImageBrush.h"
#include "Engine/Texture2D.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformProcess.h"
#include "ImageUtils.h"
#include "Page.h"
#include "RideIcons.h"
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
const FSlateBrush* SRaceHud::Portrait(int32 R) const { return R < 9 || Cabinet::Has(R) ? Pic(FString(TEXT("Face_")) + Racers()[R].Id) : nullptr; }
void SRaceHud::Construct(const FArguments& A) { Mode = A._Mode; bHints = !FPaths::FileExists(FPaths::ProjectSavedDir() / TEXT("nohints.txt")); SetCanTick(true); SetVisibility(EVisibility::Visible); }
int32 SRaceHud::Screen() const
{
    if (!Mode || Mode->Tourney.ReplayTime>=0) return Racing; const EOnline L = Link(); const bool bMenu = Mode->Phase == EPhase::Menu;
    if (L == EOnline::Lost) return Trouble; if (L == EOnline::Joining) return Joining; if (L == EOnline::Lobby || (bMenu && L != EOnline::Off)) return Lobby;
    // Over the line with the pause card still up: the results come first.
    return bMenu ? (bFriends ? Friends : MainMenu) : Mode->Paused() && Mode->Phase != EPhase::Done ? Paused : Mode->Phase == EPhase::Done && Mode->PhaseTime > 2.4f ? (bCard ? Picture : Table) : Racing;
}
int32 SRaceHud::Rows() const { const int32 S = Screen(); return S == Paused ? 7 : S == Table ? (Online() ? 3 : 5) : 1; }
bool SRaceHud::Dusk() const { return Mode->Courses.IsValidIndex(Mode->Setup.Course) && Mode->Courses[Mode->Setup.Course].Id == TEXT("uman"); }
void SRaceHud::NoLight(FPage& P, float X, float Y, float W, float H, float Px) const { P.Box(X, Y - H / 2, W, H, Fade(Deep, .6f), H / 2); ++P.L; P.Text(TEXT("Always Dusk"), X + W / 2, Y, Px, Fade(Sand, .5f), true, .5f); --P.L; }
void SRaceHud::Light(FPage& P, float X, float Y, float W, float H, float Px, int32 R) const { if (Dusk()) NoLight(P, X, Y, W, H, Px); else Choices(P, X, Y, W, H, Px, R, {LightName[0], LightName[1]}, Mode->Setup.bSunset ? 1 : 0); }
FString SRaceHud::CourseTitle(int32 I) const { return I < UE_ARRAY_COUNT(CourseName) ? FString(CourseName[I]) : Mode->Courses.IsValidIndex(I) ? Mode->Courses[I].Title : FString(); }
void SRaceHud::Refresh() { FRaceSetup S = Mode->Setup; Mode->Preview(S); }
void SRaceHud::Turn(int32 By)
{
    auto& S = Mode->Setup; const int32 K = Screen(), N = Racers().Num(); Mode->Audio->Flat(TEXT("Tick"), .5f); if (K >= Friends) { TurnRoom(By); return; }
    if (K == 1)
    {
        if (bGarage)
        {
            auto& B=Mode->Passport;
            int32* Slots[]={&B.Paint,&B.Outfit,&B.Plate};
            if (Row>=0 && Row<3) *Slots[Row]=(*Slots[Row]+By+B.Unlocked()+1)%(B.Unlocked()+1);
            else if (Row==3) B.bGhost=!B.bGhost;
            else return;
            B.Save(); Refresh(); return;
        }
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
        if (bGarage) {
            if (R==4) { Mode->LinkClub(); return; }
            if (R==5) { Mode->OpenChallenge(); return; }
            if (R==6) { bGarage=false; Row=11; Hot.Reset(); return; }
            Turn(1); return;
        }
        if (R==10) { Mode->BeginCup(); return; }
        if (R==11) { bGarage=true; Row=0; Hot.Reset(); return; }
        if (R == 5) { Ask(EAsk::Quick); return; } if (R == 6) { Mode->Begin(S); return; } if (R == 7) { bFriends = true; Code.Reset(); Hint.Reset(); return; } if (R == 8) { FPlatformMisc::RequestExit(false); return; } if (C < 0) { if (R == 0 || R == 2) Row = 5; else Turn(1); return; }   // picked with keys: on to the start
        const bool Look = (R == 0 && S.Course != C) || (R == 2 && S.Racer != C) || (R == 3 && S.bSunset != (C == 1));
        if (R == 0) S.Course = C; if (R == 1) S.bBalagan = C == 0; if (R == 2) S.Racer = C; if (R == 3) S.bSunset = C == 1; if (R == 4) S.Level = C; if (Look) Refresh();
    }
    else if (K == 2)
    {
        if (R == 0) Mode->Pause(false); if (R == 1 && !Online()) { Mode->Pause(false); Mode->Restart(); } if (R == 4) { Home(); return; } if (R == 5) Mode->SetCool(!Mode->Cool()); if (R == 6) SetHints(!bHints);
        if (C >= 0) { if (R == 2) Mode->Audio->MusicLevel = C * .1f; if (R == 3) Mode->Audio->SoundLevel = C * .1f; }
    }
    else if (K == Table) { if (R == 0) { if (Online()) bAgain = !bAgain; else if (Mode->Tourney.Round>=0) Mode->AdvanceCup(); else Mode->Restart(); }
        if (!Online() && R==3) Mode->Replay();
        if (!Online() && R==4) Mode->ShareTime();
        if (R == 1) { bCard = true; CardAt = 0; } if (R == 2) Home(); }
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
    // The free part of each page is where the car stands: its middle, and how big.
    const bool bHosting = S == Lobby && !Room().bPublic && Room().bHost();
    Mode->CarSpot = S == MainMenu ? (bGarage ? FVector(983, 560, .72) : FVector(1528, 408, 1)) : S == Lobby ? (bHosting ? FVector(1362, 452, .68) : FVector(1362, 330, 1.05)) : FVector(1400, 560, 1.15);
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
    if (S==MainMenu && bGarage && Hit({EKeys::Escape,EKeys::Gamepad_FaceButton_Right})) { Act(6,-1); return; }
    if (S >= Friends && Hit({EKeys::Escape, EKeys::Gamepad_FaceButton_Right}))
    {
        // Leaving a room takes two presses, the first of which only points at the way out.
        Mode->Audio->Flat(TEXT("Tick"), .5f); if (S == Friends) bFriends = false; else if (S == Lobby && Row != 1) Row = 1; else Home(); return;
    }
    if (S < Friends && Hit({EKeys::Escape, EKeys::P, EKeys::Gamepad_Special_Right})) { if (S == 2) Mode->Pause(false); else if (S == 0) Mode->Pause(true); return; }
    if (!S || Since < .12f) return;
    const float Y = PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftY), X = PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftX); const bool Push = FMath::Max(FMath::Abs(X), FMath::Abs(Y)) > .6f, First = Push && !bStick; bStick = Push;
    const int32 V = (Hit({EKeys::Down, EKeys::S, EKeys::Gamepad_DPad_Down}) || (First && Y < -.6f)) - (Hit({EKeys::Up, EKeys::W, EKeys::Z, EKeys::Gamepad_DPad_Up}) || (First && Y > .6f)), H = (Hit({EKeys::Right, EKeys::D, EKeys::Gamepad_DPad_Right}) || (First && X > .6f)) - (Hit({EKeys::Left, EKeys::A, EKeys::Q, EKeys::Gamepad_DPad_Left}) || (First && X < -.6f));
    if (V || H) OverRow = Over = -1;
    if (V || H) UE_LOG(LogTemp, Display, TEXT("RACE_MENU screen=%d row=%d down=%d right=%d"), S, Row, V, H);
    if (S == MainMenu)
    {
        if (bGarage) {
            if (V) Row=(Row+V+7)%7;
            if (H) Turn(H);
            if (Hit({EKeys::Enter,EKeys::SpaceBar,EKeys::Gamepad_FaceButton_Bottom})) Act(Row,-1);
            return;
        }
        // The choices down the left, the buttons down the right. Inside the pictures every direction moves by one; off their right edge lie the buttons.
        if (!(H || V) || Pace(H, H ? 0 : V)) {}
        else if (V) { static const int32 Down[] = {0, 2, 1, 3, 4, 9, 5, 6, 10}; const int32 Is = Row == 7 ? 6 : Row == 11 || Row == 8 ? 10 : Row; int32 At = 0; while (At < 8 && Down[At] != Is) ++At; do At = (At + V + 9) % 9; while (Down[At] == 3 && Dusk()); Row = Down[At]; Mode->Audio->Flat(TEXT("Tick"), .5f); }
        else if (Row == 1 || Row == 3 || Row == 4 || Row == 9) Turn(H);
        else
        {
            const int32 Is = Row; if (Row == 0 || Row == 2) { if (H > 0) Row = 5; }
            else if (Row == 5) { if (H < 0) Row = 2; }
            else if (Row == 6 || Row == 7) Row = H > 0 ? 7 : Row == 7 ? 6 : 2;
            else if (Row == 10) Row = H > 0 ? 11 : 2;
            else if (Row == 11) Row = H < 0 ? 10 : PLATFORM_WASM ? 11 : 8;
            else if (Row == 8 && H < 0) Row = 11;
            if (Row != Is) Mode->Audio->Flat(TEXT("Tick"), .5f);
        }
    }
    else if (S >= Friends) { if (V || H) { if (S == Lobby && Pace(H, H ? 0 : V)) {} else if (H && S == Lobby && Row >= 5 && Row <= 7) Turn(H); else { Row = Beside(H, V); Mode->Audio->Flat(TEXT("Tick"), .5f); } } }
    else
    {
    if (V && S == Paused) { static const int32 Down[] = {0, 1, 2, 3, 6, 5, 4}; int32 At = 0; while (At < 6 && Down[At] != Row) ++At; do At = (At + V + 7) % 7; while (Down[At] == 1 && Online()); Row = Down[At]; Mode->Audio->Flat(TEXT("Tick"), .5f); } else if (V) { Row = (Row + V + Rows()) % Rows(); Mode->Audio->Flat(TEXT("Tick"), .5f); } if (H) { if (S == Table) { Row = (Row + H + Rows()) % Rows(); Mode->Audio->Flat(TEXT("Tick"), .5f); } else Turn(H); }
    }
    if (Hit({EKeys::Enter, EKeys::SpaceBar, EKeys::Gamepad_FaceButton_Bottom})) Act(Row, -1);
}
FReply SRaceHud::OnMouseButtonDown(const FGeometry& Geo, const FPointerEvent& E)
{
    const FVector2D P = Geo.AbsoluteToLocal(E.GetScreenSpacePosition()); for (int32 I = Hot.Num() - 1; I >= 0; --I) if (Hot[I].R.ContainsPoint(P)) { const auto H = Hot[I]; if (Mode) { if (bTyping && H.Row != 3) Name(true); Act(H.Row, H.Choice); } return FReply::Handled(); } if (bTyping) Name(true); return Screen() ? FReply::Handled() : FReply::Unhandled();
}
FReply SRaceHud::OnMouseMove(const FGeometry& Geo, const FPointerEvent& E) { if (E.GetCursorDelta().IsNearlyZero()) return FReply::Unhandled(); const FVector2D P = Geo.AbsoluteToLocal(E.GetScreenSpacePosition()); OverRow = Over = -1; for (const auto& H : Hot) if (H.R.ContainsPoint(P) && !bTyping) { Row = OverRow = H.Row; Over = H.Choice; break; } return FReply::Unhandled(); }

int32 SRaceHud::OnPaint(const FPaintArgs& Args, const FGeometry& Geo, const FSlateRect& Cull, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const
{
    if (!Mode || !Mode->Courses.Num()) return Layer; const FVector2f Z = Geo.GetLocalSize(); const float S = FMath::Min(Z.X / 1920.f, Z.Y / 1080.f);
    FPage P{Geo, Out, Layer + 1, S, FVector2f((Z.X - 1920 * S) * .5f, (Z.Y - 1080 * S) * .5f), Z}; Hot.Reset(); Mess(P); Schug(P); Ticket(P); P.L += 4;
    switch (Screen()) { case Friends: FriendsPage(P); break; case Lobby: LobbyPage(P); break; case Joining: JoiningPage(P); break; case Trouble: TroublePage(P); break; case 1: if (bGarage) Garage(P); else Menu(P); break; case 2: PauseCard(P); break; case 3: Results(P); break; case 4: if (Mode->bTall) TallCard(P); else Card(P); break; default: Race(P); }
    const FString& Audience = Counter::Audience();
    if (!Audience.IsEmpty())
    {
        P.L += 8;
        const float W = FMath::Min(720.f, P.Wide(Audience, 24, true) + 40);
        P.Box(960 - W / 2, 1032, W, 42, Fade(Ink, .94f), 21);
        ++P.L; P.Fit(Audience, 960, 1053, 24, W - 32, Sand, true, .5f);
    }
    return P.L + 8;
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
const FSlateBrush* SRaceHud::Photo(const FString& Name, float Rad) const
{
    // A picture with round corners. One is kept for each size it is drawn at.
    const FString Key = FString::Printf(TEXT("%s@%d"), *Name, FMath::RoundToInt(Rad)); if (auto* F = Pics.Find(Key)) return F->Get();
    TSharedPtr<FSlateBrush> B; if (const auto* Flat = Pic(Name)) { B = MakeShared<FSlateRoundedBoxBrush>(FLinearColor::White, Rad, Flat->GetImageSize()); B->SetResourceObject(Flat->GetResourceObject()); }
    // The faces were taken with air around them: closer in, down to the edge of the hats and hair.
    if (B && Name.StartsWith(TEXT("Face_"))) B->SetUVRegion(FBox2f(FVector2f(.15f, .13f), FVector2f(.85f, .83f)));
    Pics.Add(Key, B); return B.Get();
}
void SRaceHud::Tracks(FPage& P, float X, float Y, float W, float H, int32 R) const
{
    constexpr float Gap = 12; const float Tw = (W - Gap * (TrackCols - 1)) / TrackCols, Name = H * .3f;
    for (int32 I = 0; I < Mode->Courses.Num(); ++I)
    {
        const float A = X + I % TrackCols * (Tw + Gap), B = Y + I / TrackCols * (H + Gap); const bool On = Mode->Setup.Course == I;
        P.Box(A, B, Tw, H, On ? Sand : Fade(Deep, .95f), 18); if (On) P.Ring(A - 4, B - 4, Tw + 8, H + 8, Row == R && OverRow != R ? Sun : Coral, 21, 5); else if (OverRow == R && Over == I) P.Ring(A - 3, B - 3, Tw + 6, H + 6, Sand, 20, 4);
        ++P.L; P.Image(Photo(TEXT("Course_") + Mode->Courses[I].Id, 13 * P.S), A + 5, B + 5, Tw - 10, H - Name - 5);
        // The one long title is said short here, where its neighbor is Jerusalem itself.
        const FString Title = Mode->Courses[I].Id == TEXT("intercity") ? FString(TEXT("To Jerusalem")) : CourseTitle(I);
        P.Fit(Title, A + Tw / 2, B + H - Name / 2 - 1, 22, Tw - 16, On ? Ink : Sand, true, .5f); --P.L; Zone(P, A, B, Tw + Gap, H + Gap, R, I);
    }
}
void SRaceHud::Drivers(FPage& P, float X, float Y, float W, int32 R) const
{
    constexpr float Gap = 10; const float D = (W - Gap * (DriverCols - 1)) / DriverCols, Rad = D * .17f;
    for (int32 I = 0; I < Racers().Num(); ++I)
    {
        const float A = X + I % DriverCols * (D + Gap), B = Y + I / DriverCols * (D + Gap); const bool On = Mode->Setup.Racer == I;
        P.Box(A, B, D, D, On ? Sand : Fade(Racers()[I].Paint * .55f + Deep * .45f, .95f), Rad); if (On) P.Ring(A - 4, B - 4, D + 8, D + 8, Row == R && OverRow != R ? Sun : Coral, Rad + 3, 5); else if (OverRow == R && Over == I) P.Ring(A - 3, B - 3, D + 6, D + 6, Sand, Rad + 2, 4);
        ++P.L; const FString Name = Portrait(I) ? FString(TEXT("Face_")) + Racers()[I].Id : FString::Printf(TEXT("Ride_%d"), I);
        if (const auto* Q = Photo(Name, (Rad - 4) * P.S)) P.Image(Q, A + 5, B + 5, D - 10, D - 10); else DrawRide(P, I, A + D / 2, B + D / 2, D * .8f, 1); --P.L; Zone(P, A, B, D + Gap, D + Gap, R, I);
    }
}
bool SRaceHud::Pace(int32 Side, int32 Down)
{
    const int32 K = Screen(); const bool bTrack = Row == (K == MainMenu ? 0 : 4), bDriver = Row == (K == MainMenu ? 2 : 8); if (!bTrack && !bDriver) return false;
    const int32 N = bTrack ? Mode->Courses.Num() : Racers().Num(), Cols = bTrack ? TrackCols : DriverCols, Now = bTrack ? Mode->Setup.Course : Mode->Setup.Racer; int32 To = Now;
    if (Side) { To += Side; if (To < 0 || To >= N || To / Cols != Now / Cols) return false; }
    else { if (Down < 0 && Now < Cols) return false; if (Down > 0 && Now / Cols == (N - 1) / Cols) return false; To = FMath::Min(To + Down * Cols, N - 1); }
    Mode->Audio->Flat(TEXT("Tick"), .5f);
    if (K == MainMenu) { (bTrack ? Mode->Setup.Course : Mode->Setup.Racer) = To; Refresh(); }
    else if (bDriver) Ask(EAsk::Racer, To);
    else { FRaceSetup S = Mode->Setup; S.Course = To; Ask(EAsk::Rules, 0, {}, &S); }
    return true;
}
void SRaceHud::Toggle(FPage& P, float X, float Y, float W, float H, bool bOn, const FLinearColor& Off) const
{
    P.Box(X, Y, W, H, bOn ? Lagoon : Off, H / 2); ++P.L; P.Box(bOn ? X + W - H + 5 : X + 5, Y + 5, H - 10, H - 10, Sand, H / 2 - 5); --P.L;
}
void SRaceHud::Face(FPage& P, float X, float Y, float D, int32 R, float A, bool bPerson) const
{
    // A person has a ring around the face, a computer rival has none.
    R = FMath::Clamp(R, 0, Racers().Num() - 1); if (bPerson) P.Box(X - D * .07f, Y - D * .07f, D * 1.14f, D * 1.14f, Fade(Lagoon, A), D * .57f); ++P.L; P.Box(X, Y, D, D, Fade(Racers()[R].Paint, A), D / 2); ++P.L; if (const auto* B = Portrait(R); !B) DrawRide(P,R,X+D/2,Y+D/2,D,A); else P.Image(B, X + D * .04f, Y + D * .04f, D * .92f, D * .92f, Fade(FLinearColor::White, A)); P.L -= 2;
}
void SRaceHud::Pill(FPage& P, float Right, float Y, const FString& T, const FLinearColor& Dot, float A) const { const float W = P.Wide(T, 28, true) + 86, X = Right - W; P.Box(X, Y, W, 58, Fade(Ink, .84f * A), 29); ++P.L; P.Box(X + 26, Y + 22, 14, 14, Fade(Dot, A), 7); P.Text(T, X + 58, Y + 29, 28, Fade(Sand, A), true); --P.L; }
void SRaceHud::Garage(FPage& P) const
{
    Backdrop(P,1230); ++P.L;
    const auto& B=Mode->Passport;
    P.Text(TEXT("Garage"),96,105,76,Sand);
    P.Text(FString::Printf(TEXT("Level %d    %d XP    %d wins    %d finishes"),B.Level(),B.XP,B.Wins,B.Finishes),100,196,30,Sun);
    const TCHAR* Paint[]={TEXT("Original"),TEXT("Lagoon"),TEXT("Coral"),Mode->Setup.Racer<9?TEXT("Violet GT with rear wing"):TEXT("Violet")};
    const TCHAR* Scarf[]={TEXT("Original"),TEXT("Gold"),TEXT("Mint"),TEXT("Berry")};
    const TCHAR* Plate[]={TEXT("Original"),TEXT("07"),TEXT("18"),TEXT("99")};
    const FString Names[]={FString(TEXT("Paint    "))+Paint[B.Paint],FString(TEXT("Scarf    "))+Scarf[B.Outfit],
        FString(TEXT("Plate    "))+Plate[B.Plate],B.bGhost?TEXT("Race a ghost    On"):TEXT("Race a ghost    Off")};
    for (int32 I=0;I<4;++I) Button(P,96,248+I*82,670,70,I,Names[I],30,Deep,Sand);
    P.Fit(B.Unlocked()<3 ? FString::Printf(TEXT("%d XP to unlock the next paint, scarf and plate"),250-B.XP%250) : FString(TEXT("All styles unlocked")),96,614,26,710,Lagoon);
    Button(P,96,658,326,70,4,PLATFORM_WASM?TEXT("Race Club"):TEXT("Link device"),29,Deep,Sand);
    Button(P,440,658,326,70,5,TEXT("Load challenge"),29,Deep,Sand);
    P.Fit(Mode->ClubStatus.IsEmpty()?FString(TEXT("Copy a Beat My Time link, then load the challenge.")):Mode->ClubStatus,96,770,26,810,Sun);
    if (!PLATFORM_WASM) P.Fit(TEXT("Copy a device code from Race Club to link your Mac."),96,818,24,810,Sand);
    Button(P,96,886,670,82,6,TEXT("Back to racing"),34,Coral,Dark);
    P.Box(1200,120,640,782,Fade(Ink,.90f),30); ++P.L;
    const int32 Weekly=B.Week==FPassport::WeekOf(FPassport::Day())?B.Weekly:0;
    P.Text(TEXT("Weekly tour"),1244,182,42,Sun);
    P.Fit(FString::Printf(TEXT("%d / 10 courses    Finish all ten for 250 XP"),int32(FPlatformMath::CountBits64(uint64(Weekly)))),1244,250,28,544,Sand);
    P.Text(TEXT("Trophies"),1244,318,40,Sun);
    const TCHAR* Tasks[]={TEXT("Perfect start"),TEXT("Slipstream"),TEXT("Close pass"),TEXT("Clean landing"),TEXT("Break a crate"),TEXT("Finish a Grand Prix"),TEXT("Shortcut"),TEXT("Threaded traffic")};
    for (int32 I=0;I<8;++I) {
        const bool Earned=(B.Badges&(1<<I))!=0;
        P.Text(Tasks[I],1244,380+I*47,28,Earned?Lagoon:Sand);
        if (Earned) P.Text(TEXT("Won"),1790,380+I*47,25,Lagoon,true,1);
    }
    const int32 E=FPassport::Event();
    P.Fit(E?FString::Printf(TEXT("%s    %s"),E==1?TEXT("Hanukkah"):TEXT("Purim"),(B.Festivals&E)?TEXT("200 XP earned"):TEXT("Finish for 200 XP")):
        FString::Printf(TEXT("Holiday medals    %d / 2"),int32(FPlatformMath::CountBits64(uint64(B.Festivals)))),1244,784,28,545,Sun);
    if (!Mode->ClubToken.IsEmpty()) P.Text(FString::Printf(TEXT("Race Club    %d XP"),Mode->ClubXP),1244,846,27,Lagoon);
}
void SRaceHud::Menu(FPage& P) const
{
    const auto& S = Mode->Setup; const float T = Since, In = FMath::Clamp(T * 3, 0.f, 1.f);
    { FPage Q = P; Q.O.X = 0; const float Edge = 1000 + P.O.X / P.S; Q.Sweep(0, Edge, Fade(Ink, .93f), Fade(Ink, .82f)); Q.Sweep(Edge, 460, Fade(Ink, .82f), Fade(Ink, 0)); if (const float W = Mode->GetWorld()->GetTimeSeconds(); W < 1.9f) { const FLinearColor C = Fade(Ink, FMath::Clamp((1.9f - W) * 2, 0.f, 1.f)); Q.Sweep(0, P.Size.X / P.S * 1.02f, C, C); } } ++P.L;
    // Everything to choose is on the left, all of it in sight. Who was chosen and the way to the start are on the right.
    const float X = 64, Wide = 1100; Logo(P, X, 86, 60); P.Wave(X, 128, P.Wide(TEXT("Tayelet Racer"), 60, true) - 4, T, In);
    auto Label = [&](const TCHAR* L, float A, float B, int32 R) { P.Text(L, A, B, 24, Row == R ? Sun : Fade(Sand, .85f), true); };
    Label(TEXT("Course"), X, 176, 0); Tracks(P, X, 196, Wide, 124, 0);
    Label(TEXT("Racer"), X, 486, 2); Drivers(P, X, 506, Wide, 2);
    { const float Y = 942, C = 986, H = 52;
      Label(TEXT("Mode"), X, Y, 1); Choices(P, X, C, 312, H, 23, 1, {ModeName[0], ModeName[1]}, S.bBalagan ? 0 : 1);
      if (Dusk()) P.Text(TEXT("Light"), X + 334, Y, 24, Fade(Sand, .5f), true); else Label(TEXT("Light"), X + 334, Y, 3); Light(P, X + 334, C, 216, H, 23, 3);
      Label(TEXT("Rivals"), X + 572, Y, 4); Choices(P, X + 572, C, 290, H, 23, 4, {LevelName[0], LevelName[1], LevelName[2]}, S.Level);
      Label(TEXT("Cool and Quiet"), X + 884, Y, 9); Toggle(P, X + 884, C - 25, 96, 50, Mode->Cool(), Fade(Deep, .95f)); if (Row == 9) P.Ring(X + 879, C - 30, 106, 60, Sun, 30, 4); P.Text(TEXT("Less heat"), X + 994, C, 22, Fade(Sand, .85f), false); Zone(P, X + 884, C - 32, 216, 64, 9); }
    // With whoever is online, alone, or with friends.
    const float Bx = 1200, Bw = 656, Half = (Bw - 12) / 2;
    Button(P, Bx, 790, Bw, 80, 5, TEXT("Race Online"), 42, Coral, Dark);
    Button(P, Bx, 882, Half, 68, 6, Mode->Soon ? TEXT("Loading Track") : TEXT("Race Solo"), 32, Sun, Dark); Button(P, Bx + Half + 12, 882, Half, 68, 7, TEXT("Race Friends"), 32, Lagoon, Ink);
    if (PLATFORM_WASM) { Button(P, Bx, 962, Half, 60, 10, TEXT("Grand Prix"), 27, Deep, Sand); Button(P, Bx + Half + 12, 962, Half, 60, 11, TEXT("Garage & Club"), 27, Deep, Sand); }
    else { Button(P, Bx, 962, 232, 60, 10, TEXT("Grand Prix"), 27, Deep, Sand); Button(P, Bx + 244, 962, 276, 60, 11, TEXT("Garage & Club"), 27, Deep, Sand); Button(P, Bx + 532, 962, 124, 60, 8, TEXT("Quit"), 27, Deep, Sand); }
    const auto& Book = Mode->Passport;
    const int32 Day = FPassport::Day(), Best = Book.Record(S.Course, S.bBalagan);
    if (Mode->ClubCourse==S.Course && Mode->bClubItems==S.bBalagan) P.Fit(Mode->ClubOffice.IsEmpty()?TEXT("Friend challenge   •   Race Solo"):TEXT("Tournament   •   Race Solo"),X+Wide,104,26,600,Lagoon,true,1);
    else if (!Mode->ClubStatus.IsEmpty() && Mode->ClubCourse<0) P.Fit(Mode->ClubStatus,X+Wide,104,26,600,Lagoon,true,1);
    P.Box(Bx, 40, Bw, 128, Fade(Ink,.87f), 28); ++P.L;
    FString Mission=FString::Printf(TEXT("%s   %s"), Book.LastDay == Day ? TEXT("Stamp Earned") : TEXT("Finish Today"), *CourseTitle(FPassport::Daily(Day)));
    if (const auto* Partner=Series::Find(FPassport::Daily(Day),Day,0); Partner && Partner->Daily)
        Mission+=FString(TEXT("   •   "))+Partner->Partner;
    P.Fit(Mission, Bx + 28, 80, 31, Bw - 56, Sun);
    P.Fit(FString::Printf(TEXT("%d %s    %d %s    %s"), Book.Stamps, Book.Stamps == 1 ? TEXT("stamp") : TEXT("stamps"), Book.Wins, Book.Wins == 1 ? TEXT("win") : TEXT("wins"), Best ? *(FString(TEXT("Best ")) + Clock(Best * .001f)) : TEXT("Set a best time")), Bx + 28, 130, 25, Bw - 56, Sand);
    --P.L;
    // Who and where, under the car.
    const auto& R = Racers()[S.Racer]; const auto& C = Mode->Course(); const FString Said = Cabinet::Has(S.Racer) ? FString(R.Line) : FString::Printf(TEXT("\u201C%s\u201D"), R.Line);
    P.Box(Bx, 622, Bw, 152, Fade(Ink, .86f), 28); ++P.L; const float Heb = P.Wide(R.Hebrew, 31, true);
    P.Fit(R.Name, Bx + 28, 664, 46, Bw - 80 - Heb, Sand); P.Text(R.Hebrew, Bx + Bw - 28, 664, 31, Sun, true, 1); P.Fit(Said, Bx + 28, 710, 25, Bw - 56, Sand, false);
    FString Where=FString::Printf(TEXT("%s   %.1f km"), *CourseTitle(S.Course), C.Length / 1000);
    if (const auto* Partner=Series::Find(S.Course,Day,0))
        Where+=FString(Partner->RaceNight?TEXT("   •   Race night with "):TEXT("   •   "))+Partner->Partner;
    P.Fit(Where, Bx + 28, 746, 24, Bw - 56, Fade(Sand, .85f)); --P.L;
}
void SRaceHud::Race(FPage& P) const
{
    const AKart* K = Mode->Player(); if (!K) return; const auto& C = Mode->Course(); const float T = Mode->PhaseTime; const int32 N = Mode->Karts.Num();
    if (Mode->Tourney.ReplayTime>=0) { P.Text(TEXT("Replay"),100,100,36,Sun); return; }
    if (Mode->Phase == EPhase::Grid)
    {
        const float A = FMath::Clamp(T * 2.5f, 0.f, 1.f); P.Text(CourseTitle(Mode->Setup.Course), 96, 130, 108, Fade(Sand, A), true, 0, 4); P.Text(Mode->Setup.Course < 3 ? FString(TEXT("Carlton to Charles Clore Park")) : C.Places.Num() > 1 ? C.Places[0].Value + TEXT(" to ") + C.Places.Last().Value : FString(), 100, 212, 34, Fade(Sun, A), true, 0, 3); P.Wave(100, 262, 420, T, A); Keys(P, 960, 932); return;
    }
    if (Mode->Phase == EPhase::Race) Roadside(P);
    if (K && Mode->Setup.bBalagan && Mode->CallLeft<=0 && !Mode->NaNach->Talking() && Mode->Phase<=EPhase::Race)
    {
        const float Time=Mode->RaceClock;
        const auto& Path=Mode->Bypass;
        const bool Ramp=Mode->Tourney.Drivers[Mode->PlayerAt].bJump;
        FString Tip;
        if (Mode->Phase==EPhase::Count) Tip=TEXT("Accelerate just before GO for a boost");
        else if (Ramp || (K->Along>Mode->Pads[0]-62 && K->Along<Mode->Pads[0]))
            Tip=Mode->bTouch ? TEXT("Hold Drift in the air for a trick") : bPad ? TEXT("Hold B in the air for a trick") : TEXT("Hold Space in the air for a trick");
        else if (Path.Start>0 && K->Along>Path.Start-55 && K->Along<Path.Start)
            Tip=Path.Center<0 ? TEXT("Take the mint lane on the left for a boost") : TEXT("Take the mint lane on the right for a boost");
        else if (Time<4) Tip=TEXT("Steer gently and keep the gas down");
        else if (Time<9) Tip=TEXT("Follow a rival closely for a speed boost");
        else if (Time<14) Tip=TEXT("Hold slide through a turn, then release");
        if (Quiet(C,K->Along)) Tip=TEXT("Kotel plaza   •   Items off");
        if (!Tip.IsEmpty() && (Quiet(C,K->Along) || (bHints && !Mode->Passport.Finishes))) {
            const float W=FMath::Min(780.f,P.Wide(Tip,26,true)+56.f);
            P.Box(960-W*.5f,142,W,46,Fade(Ink,.88f),23); ++P.L; P.Fit(Tip,960,165,26,W-34,Sand,true,.5f);
        }
    }
    if (Mode->Phase == EPhase::Count || Mode->Phase == EPhase::Race) { Tags(P); P.L += 4; }
    const float Live = Mode->Phase == EPhase::Done ? FMath::Clamp(1.2f - T, 0.f, 1.f) : 1;
    if (Online() && Mode->Net->Ping() >= 160)
        P.Text(FString::Printf(TEXT("Delay   %d ms"), Mode->Net->Ping()), 1848, 172, 24, Sun, true, 1, 3);
    // Place.
    const float Q = 1 + .35f * RankPop * RankPop; const FString Num = FString::FromInt(K->Rank); P.Text(Num, 72, 118, 150 * Q, Fade(K->Rank == 1 ? Sun : Sand, Live), true, 0, 6); const float Nw = P.Wide(Num, 150 * Q, true); P.Text(Nth(K->Rank), 80 + Nw, 82, 44, Fade(Sand, Live), true, 0, 4); P.Text(FString::Printf(TEXT("of %d"), N), 82 + Nw, 142, 32, Fade(Sand, .9f * Live), false, 0, 3);
    // The leader, the player and whoever is just ahead and just behind.
    const int32 Mine = K->Rank - 1; int32 Line = 0;
    for (int32 I = 0; I < Mode->Order.Num(); ++I)
    {
        if (I != 0 && FMath::Abs(I - FMath::Clamp(Mine, 2, N - 2)) > 1) continue;
        const AKart& O = *Mode->Karts[Mode->Order[I]]; const float Y = 214 + Line++ * 46; const bool Me = &O == K; P.Box(64, Y, 340, 40, Me ? Fade(Sand, .95f * Live) : Fade(Ink, .84f * Live), 20); ++P.L; Face(P, 67, Y + 3, 34, O.Racer, Live, O.Who >= 0 && !Me);
        const bool bPerson = O.Who >= 0; const FString Nm = Me ? FString(TEXT("You")) : bPerson ? Known(O) : FString(Racers()[O.Racer].Name).Replace(TEXT(" the "), TEXT(" ")); const FLinearColor Nc = Fade(Me ? Ink : Sand, bPerson || Me || !Online() ? Live : .68f * Live); P.Text(FString::FromInt(I + 1), 112, Y + 20, 20, Nc, Me || bPerson); P.Fit(Nm, 136, Y + 20, 20, 176, Nc, Me || bPerson); const FString Gp = O.bDone ? Clock(O.Finish) : I ? FString::Printf(TEXT("+%.1f"), Mode->Gap(Mode->Order[I])) : FString(); if (!Gp.IsEmpty()) P.Text(Gp, 390, Y + 20, 18, Fade(Me ? Ink : Sand, .85f * Live), false, 1); --P.L;
    }
    // The coast from Carlton to Clore, with everyone on it.
    const float Bx = 560, Bw = 800; P.Box(Bx - 10, 52, Bw + 20, 16, Fade(Ink, .90f * Live), 8); ++P.L; P.Box(Bx - 6, 56, FMath::Max(8.f, Bw * K->Along / C.Length + 12), 8, Fade(Lagoon, Live), 4); for (const auto& L : C.Places) P.Box(Bx + Bw * L.Key / C.Length - 2, 55, 4, 10, Fade(Sand, .7f * Live), 2); ++P.L;
    for (int32 I = N - 1; I >= 0; --I) { const AKart& O = *Mode->Karts[Mode->Order[I]]; if (&O == K) continue; const float X = Bx + Bw * O.Along / C.Length; P.Box(X - 9, 51, 18, 18, Fade(Ink, Live), 9); P.Box(X - 7, 53, 14, 14, Fade(Racers()[O.Racer].Paint, Live), 7); } { const float X = Bx + Bw * K->Along / C.Length; ++P.L; P.Box(X - 16, 44, 32, 32, Fade(Sand, Live), 16); P.Box(X - 11, 49, 22, 22, Fade(Coral, Live), 11); }
    if (ZoneAt > 0) { const float A = FMath::Min(1.f, ZoneAt * 2) * Live, Wd = P.Wide(Beach, 30, true) + 56; ++P.L; P.Box(960 - Wd * .5f, 84, Wd, 48, Fade(Ink, .86f * A), 24); ++P.L; P.Text(Beach, 960, 107, 30, Fade(Sand, A), true, .5f); }
    P.Text(Clock(K->bDone ? K->Finish : Mode->Clock()), 1848, 76, 52, Fade(Sand, Live), true, 1, 4); P.Text(FString::Printf(TEXT("%d m to go"), FMath::Max(0, int32(C.Length - 26 - K->Along))), 1848, 126, 26, Fade(Sand, Live), false, 1, 3);
    const float Lift = Mode->bTouch ? 356.f : 0.f;
    P.O.Y -= Lift * P.S;
    // Speed and revs. The corner under them, 1600 to 1848 by 1034 to 1072, belongs to the page on every screen.
    P.Box(1538, 780, 334, 236, Fade(Ink, .48f * Live), 28); ++P.L;
    const float V = FMath::Max(0.f, float(K->Sim.V.Size()) * 3.6f); P.Text(FString::FromInt(FMath::RoundToInt(V)), 1848, 906, 150, Fade(K->Sim.Boost > 0 ? Lagoon : Sand, Live), true, 1, 6); P.Text(TEXT("km/h"), 1848, 990, 28, Fade(Sand, Live), false, 1, 3);
    if (K->Sim.Boost>.05f) P.Text(TEXT("BOOST"),1570,978,24,Fade(Lagoon,Live));
    const float Rev = FMath::Clamp((K->Sim.Rpm - 2000) / 10500, 0.f, 1.f); for (int32 I = 0; I < 16; ++I) { const float U = I / 15.f; P.Box(1562 + I * 18.2f, 812 - U * 16, 13, 14 + U * 16, U <= Rev ? Fade(U > .85f ? Red : U > .65f ? Sun : Lagoon, Live) : Fade(Ink, .55f * Live), 4); }
    if (Mode->Setup.bBalagan)
    {
        const float X = 72, Y = 876; const bool Roll = K->ItemRoll > 0; static TArray<int32> Have; if (!Have.Num()) for (int32 J = 0; J < int32(EItem::Count); ++J) if (J >= 11 || Pic(ItemText(J).Icon)) Have.Add(J);
        const int32 I = K->Item < 0 || Quiet(C,K->Along) ? -1 : Roll && Have.Num() ? Have[int32(Mode->GetWorld()->GetRealTimeSeconds() * 14) % Have.Num()] : K->Item;
        if (I >= 0) { P.Box(X, Y, 140, 140, Fade(Ink, .66f * Live), 34); P.Ring(X, Y, 140, 140, Roll ? Fade(Sand, .5f * Live) : Fade(Sun, Live), 34, 5); } ++P.L; if (I >= 11) DrawBonus(P, I, X + 14, Y + 14, 112, Live); else if (I >= 0) P.Image(Pic(ItemText(I).Icon) ? Pic(ItemText(I).Icon) : Pic(TEXT("Item_Cooler")), X + 14, Y + 14, 112, 112, Fade(FLinearColor::White, Live));
        if (I >= 0 && !Roll && !Mode->bTouch) { P.Fit(ItemText(I).Name, X + 162, Y + 46, 34, 330, Fade(Sand, Live), true, 0, 3); P.Fit(ItemText(I).What, X + 162, Y + 84, 22, 330, Fade(Sand, Live), false, 0, 2); const float U = Used[UseItem] ? 0.f : 7 * FMath::Abs(FMath::Sin(Since * 5)); P.Box(X + 98 - U, Y + 100 - U, 48 + U * 2, 48 + U * 2, Fade(Sun, Live), 14); ++P.L; P.Text(KeyFor('E'), X + 122, Y + 124, 28, Fade(Ink, Live), true, .5f); }
        // Chickpeas picked up so far.
        if (K->Beans > 0) { const float U = 1 + .4f * BeanPop * BeanPop, By = Y - 40; P.Box(X, By - 26, 116, 52, Fade(Ink, .78f * Live), 26); ++P.L; P.Image(Pic(TEXT("Chickpeas")), X + 34 - 22 * U, By - 22 * U, 44 * U, 44 * U, Fade(FLinearColor::White, Live)); P.Text(FString::FromInt(K->Beans), X + 82, By, 32 * U, Fade(BeanPop > 0 || K->Beans >= 10 ? Sun : Sand, Live), true, .5f); --P.L; }
        // The slide's three stages, each with its own color. The word is what letting go now would give.
        if (K->Drift > .1f)
        {
            float Part; const int32 Has = FHands::Stage(K->Drift, Part); const FLinearColor Tones[] = {Sand, Lagoon, Sun, Coral}; P.Box(828, 856, 264, 22, Fade(Ink, .7f), 11); ++P.L;
            for (int32 J = 0; J < 3; ++J) { const float U = J < Has ? 1.f : J == Has ? Part : 0.f; P.Box(832 + J * 86, 860, 84, 14, Fade(Sand, .16f), 7); if (U > .02f) P.Box(832 + J * 86, 860, FMath::Max(14.f, 84 * U), 14, Has == 3 ? Coral : Tones[J < Has ? Has : FMath::Min(3, Has + 1)], 7); }
        }
    }
    P.O.Y += Lift * P.S;
    if (!Mode->bTouch) Hints(P, Live);
    if (Mode->Phase == EPhase::Count && T < 3) { const int32 X = 3 - int32(T); const float U = FMath::Frac(T); P.Text(FString::FromInt(X), 960, 430, 300 * Pop(U * 5), Fade(X == 1 ? Coral : X == 2 ? Sun : Sand, FMath::Min(1.f, (1 - U) * 4)), true, .5f, 9); }
    if (Mode->Phase == EPhase::Race && T < 1.3f) P.Text(TEXT("\u05D9\u05D0\u05DC\u05DC\u05D4!"), 960, 430, 260 * Pop(T * 5), Fade(Lagoon, FMath::Min(1.f, (1.3f - T) * 3)), true, .5f, 9);
    if (K->Wrong > .7f && Mode->Phase == EPhase::Race) { P.Box(700, 330, 520, 110, Fade(Red, .94f), 55); ++P.L; P.Text(TEXT("Wrong Way"), 960, 385, 62, Sand, true, .5f); }
    else if (K->Stuck > 1.6f && Mode->Phase == EPhase::Race) { P.Box(760, 340, 400, 84, Fade(Ink, .8f), 42); ++P.L; P.Text(KeyFor('R') + TEXT("  Back on Track"), 960, 382, 34, Sand, true, .5f); }
    if (Mode->CallLeft > 0 && !(Mode->Phase == EPhase::Race && T < 1.3f)) { const float A = FMath::Min(1.f, Mode->CallLeft * 4); FLinearColor Cc = Mode->CallColor; if (Mode->CallSmall.IsEmpty()) P.Fit(Mode->CallBig,960,180,52,880,Fade(Cc,A),true,.5f,4);
        else P.Fit(Mode->CallBig,960,246,105,1040,Fade(Cc,A),true,.5f,7); P.Text(Mode->CallSmall, 960, 332, 38, Fade(Sand, A), true, .5f, 4); }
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
    TArray<TPair<FString, FString>> All = {{bPad ? TEXT("B") : TEXT("Space"), bItems ? TEXT("Slide / Trick") : TEXT("Handbrake")}}; if (bItems) All.Add({KeyFor('E'), TEXT("Use Item")});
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
    const bool bRace = Mode->Phase == EPhase::Race, bLost = bRace && (K->Stuck > 1.6f || K->Wrong > .7f), bHas = Mode->Setup.bBalagan && K->Item >= 0 && K->ItemRoll <= 0 && !Quiet(Mode->Course(),K->Along); if (Mode->Paused()) return;
    if (bRace)
    {
        // Seconds of use, enough to know that it was meant.
        if (K->Input.Throttle > .3f) Used[Go] += Dt / 2.5f; if (FMath::Abs(K->Input.Steer) > .3f) Used[Steer] += Dt / 1.5f; if (K->Input.Hand) Used[Slide] += Dt / .8f; if (bHeld && K->Item < 0) Used[UseItem] = 1; bHeld = bHas;
        // Nobody has to practise going back to the track: that one stays as long as there is something else to learn.
        if (Used[Go] >= 1 && Used[Steer] >= 1 && Used[Slide] >= 1) Used[Back] += Dt / 2;
        if (bLost) { Used[Go] = Used[Steer] = 0; Used[Back] = 0; }
    }
    HintAside = FMath::FInterpConstantTo(HintAside, bHas ? 1.f : 0.f, Dt, 4.f);
    const bool Teach=Mode->Clock()<10 || bLost;
    const bool On[HintCount] = {Teach && Used[Go] < 1, bLost, Teach && Used[Steer] < 1,
        (Teach || Mode->Tourney.Drivers[Mode->PlayerAt].bJump) && Used[Slide]<1, bHas && Used[UseItem]<1,Teach && Used[Back]<1};
    for (int32 I = 0; I < HintCount; ++I) HintIn[I] = FMath::FInterpConstantTo(HintIn[I], bHints && On[I] && Mode->Phase != EPhase::Done ? 1.f : 0.f, Dt, 3.f);
}
void SRaceHud::Hints(FPage& P, float Live) const
{
    // One dark strip above the Na Nach words, as wide as what is left to show. It moves aside for the name of an item.
    struct FCap { FString T; int32 Way = -1; }; struct FItem { int32 I; TArray<FCap> Caps; const TCHAR* What; }; auto Of = [](TCHAR C) { return FCap{FString::Chr(Page::Key(C))}; };
    TArray<FItem> All; const TCHAR* Skid = Mode->Setup.bBalagan ? TEXT("Slide / Trick") : TEXT("Handbrake");
    if (bPad) All = {{Go, {{TEXT("RT")}}, TEXT("Go")}, {Reverse, {{TEXT("LT")}}, TEXT("Reverse")}, {Steer, {{TEXT("Left Stick")}}, TEXT("Steer")}, {Slide, {{TEXT("B")}}, Skid}, {UseItem, {{KeyFor('E')}}, TEXT("Use Item")}, {Back, {{KeyFor('R')}}, TEXT("Back on Track")}};
    else All = {{Go, {{FString(), 0}, Of('W')}, TEXT("Go")}, {Reverse, {{FString(), 2}, Of('S')}, TEXT("Reverse")}, {Steer, {{FString(), 3}, {FString(), 1}, Of('A'), Of('D')}, TEXT("Steer")}, {Slide, {{TEXT("Space")}}, Skid}, {UseItem, {Of('E')}, TEXT("Use Item")}, {Back, {Of('R')}, TEXT("Back on Track")}};
    constexpr float H = 40, Gap = 6, Y = 1010; auto Broad = [&](const FCap& C) { return C.Way >= 0 ? H : FMath::Max(H, P.Wide(C.T, 23, true) + 24); };
    float Sum = 0, Most = 0; TArray<float> Wide; for (const FItem& A : All) { float W = 12 + P.Wide(A.What, 25, true) + 34; for (const FCap& C : A.Caps) W += Broad(C) + Gap; Wide.Add(W); const float U = FMath::SmoothStep(0.f, 1.f, HintIn[A.I]); Sum += W * U; Most = FMath::Max(Most, HintIn[A.I]); }
    if (Most <= .01f) return;
    const float Seen = Most * Live;
    // Reserve space for the caption during the item roll and for the speed plate.
    const float Left = Mode->Player() && Mode->Player()->Item >= 0 ? 600.f : FMath::Lerp(90.f, 600.f, HintAside);
    const float Right = 1510.f;
    const float Fit = FMath::Min(1.f, (Right - Left) / FMath::Max(1.f, Sum));
    const float Span = Fit * Sum;
    const float Start = FMath::Clamp(960.f - Span * .5f, Left, FMath::Max(Left, Right - Span));
    const auto SavedOrigin = P.O;
    const float SavedScale = P.S;
    P.O += FVector2f(Start, Y * (1.f - Fit)) * P.S;
    P.S *= Fit;
    float X = 0;
    P.Box(X - 20, Y - 31, Sum + 40 - 34 + 14, 62, Fade(Ink, .80f * Seen), 31); ++P.L;
    for (int32 J = 0; J < All.Num(); ++J)
    {
        // A hint on its way in or out is only seen while there is nearly room for it.
        const FItem& A = All[J]; const float U = FMath::SmoothStep(0.f, 1.f, HintIn[A.I]), V = FMath::Clamp(U * 2.5f - 1.5f, 0.f, 1.f) * Live; float At = X; X += Wide[J] * U; if (V <= .01f) continue; const FLinearColor Tone = Fade(A.I == UseItem ? Sun : Sand, V);
        for (const FCap& C : A.Caps) { const float W = Broad(C); P.Box(At, Y - H / 2, W, H, Tone, 11); ++P.L; if (C.Way >= 0) Arrow(P, At + W / 2, Y, 9, C.Way, Fade(Ink, V)); else P.Text(C.T, At + W / 2, Y, 23, Fade(Ink, V), true, .5f); --P.L; At += W + Gap; }
        P.Text(A.What, At + 6, Y, 25, Tone, true);
    }
    P.O = SavedOrigin; P.S = SavedScale;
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
        if (I == 2 || I == 3)
        {
            const float V = I == 2 ? Mode->Audio->MusicLevel : Mode->Audio->SoundLevel;
            P.Text(L[I], 772, Y + H / 2, 28, On ? Ink : Sand);
            P.Text(TEXT("0"), 890, Y + H / 2, 24, V == 0 ? Coral : (On ? Ink : Sand), true, .5f);
            Zone(P, 870, Y, 40, H, I, 0);
            for (int32 J = 1; J <= 10; ++J) { P.Box(890 + J * 24, Y + H / 2 - 13, 16, 26, V * 10 + .5f >= J ? Coral : Fade(On ? Ink : Sand, .22f), 5); Zone(P, 886 + J * 24, Y, 24, H, I, J); }
        }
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
    if (Cabinet::Speech(K->Racer,K->Rank,K->bDone))
    {
        // The Grand Prix table stands where the speaker's words would go, so there the speech stays a line over the results.
        if (Mode->Tourney.Round>=0) P.Fit(TEXT("Victory speech: We won! Count the podiums!"), X, 261, 26, 780, Sun);
        else {
            const float Up=FMath::Clamp((Mode->PhaseTime-2.8f)*4,0.f,1.f), Y=92-18*(1-Up);
            P.Box(1040,Y,784,156,Fade(Sand,Up),34);
            for (int32 I=0;I<12;++I) P.Box(1330+I*2.f,Y+154+I*3.f,52-I*4.3f,4,Fade(Sand,Up),0);
            ++P.L;
            P.Text(TEXT("Victory Speech"),1432,Y+42,28,Fade(Ink,.78f*Up),false,.5f);
            P.Fit(TEXT("We won! Count the podiums!"),1078,Y+102,50,708,Fade(Ink,Up));
            --P.L;
        }
    }
    // The rows share the height, however many raced.
    const float Step = FMath::Min(68.f, 556.f / FMath::Max(1, Mode->Order.Num())), H = Step - 8;
    for (int32 I = 0; I < Mode->Order.Num(); ++I)
    {
        const AKart& O = *Mode->Karts[Mode->Order[I]]; const float Y = 288 + I * Step; const bool Me = &O == K, bPerson = O.Who >= 0; P.Box(X, Y, 780, H, Me ? Sand : Fade(Deep, bNet && !bPerson ? .55f : .86f), H / 2); ++P.L; const FLinearColor C = Me ? Ink : Fade(Sand, bNet && !bPerson ? .66f : 1.f); P.Text(FString::FromInt(I + 1), X + 38, Y + H / 2, 30, C, true, .5f); Face(P, X + 74, Y + 5, H - 10, O.Racer, 1, bPerson && !Me);
        P.Fit(Known(O), X + 144, Y + H / 2, 27, 300, C, !bNet || bPerson); if (Mode->Setup.bBalagan && O.Landed) P.Text(FString::Printf(TEXT("%d %s"), O.Landed, O.Landed == 1 ? TEXT("hit") : TEXT("hits")), X + 560, Y + H / 2, 23, Fade(C, .8f), false, 1);
        const bool bOut = bNet && !bGoing; P.Text(O.bDone ? Clock(O.Finish) : FString(bOut ? TEXT("Did Not Finish") : TEXT("Racing")), X + 750, Y + H / 2, O.bDone ? 27 : 24, O.bDone || Me || bOut ? C : Fade(Lagoon, bNet ? .86f + .14f * FMath::Sin(Since * 4 + I) : 1.f), true, 1); --P.L;
    }
    const FString L[] = {!bNet ? (Mode->Tourney.Round<0 ? TEXT("Race Again") : Mode->Tourney.Round<3 ? TEXT("Next Race") : TEXT("End Cup")) : bAgain ? TEXT("Waiting") : TEXT("Race Again"), Saved > 0 ? TEXT("Saved") : TEXT("Save Picture"), bNet ? TEXT("Leave") : TEXT("Main Menu")}; for (int32 I = 0; I < 3; ++I) Button(P, X + I * 264, 868, 252, 84, I, L[I], 30, I ? Fade(Deep, .92f) : bAgain && bNet ? Sand : Coral, I ? Sand : Dark);
    if (!bNet && Mode->bRecordEligible && K->bDone)
    {
        const auto& Book = Mode->Passport;
        Button(P,1120,872,302,74,3,TEXT("Watch Replay"),28,Deep,Sand);
        Button(P,1436,872,392,74,4,Mode->ClubShare.IsEmpty()?TEXT("Share Time"):TEXT("Beat My Time"),28,Sun,Dark);
        if (Mode->Tourney.Round>=0) {
            const auto& Cup=Mode->Tourney;
            TArray<int32> List;
            for (const auto& O:Mode->Karts) List.Add(O->Racer);
            List.StableSort([&](int32 A,int32 B){return Cup.Points[A]>Cup.Points[B];});
            P.Box(1270,80,558,586,Fade(Ink,.93f),28); ++P.L;
            P.Text(FString::Printf(TEXT("Grand Prix    %d / 4"),Cup.Round+1),1306,138,40,Sun);
            for (int32 I=0;I<List.Num();++I) {
                const int32 Id=List[I];
                const auto Color=Id==K->Racer?Lagoon:Sand;
                P.Fit(Racers()[Id].Name,1306,214+54*I,28,360,Color);
                P.Text(FString::FromInt(Cup.Points[Id]),1780,214+54*I,28,Color,true,1);
            }
        }
        P.Fit(FString::Printf(TEXT("+%d XP   Level %d    %s"),Book.LastXP,Book.Level(),*Mode->ClubStatus),1120,1000,26,708,Sand);
        const FString Best = Clock(Book.Record(Mode->Setup.Course, Mode->Setup.bBalagan) * .001f);
        const FString Caption = FString::Printf(TEXT("%s %s    %s    %d %s"), Book.bImproved ? TEXT("New Best") : TEXT("Best"), *Best, Book.bStamped ? TEXT("Daily Stamp Earned") : TEXT("Solo"), Book.Finishes, Book.Finishes == 1 ? TEXT("finish") : TEXT("finishes"));
        P.Fit(Book.bSaved ? Caption : FString(TEXT("Couldn't save this result on your device")), X, 1000, 28, 780, Sun);
    }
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
void SRaceHud::Roadside(FPage& P) const
{
    const AKart* Me = Mode->Player();
    if (!Me || Mode->Paused() || Mode->Watching >= 0 || Mode->View == EView::Orbit) return;
    // Keep the road, horizon and text sharp. Only peripheral rings separate. Never roll the camera.
    const float Fog = Me->Smoke, Spirit = Me->Arak;
    if (Fog <= 0 && Spirit <= 0) return;
    const float Life = FMath::Max(Fog, Spirit);
    const float A = FMath::Min(1.f, Life * 3.f) * FMath::Clamp(((Fog > 0 ? 1.65f : 2.4f) - Life) * 5, 0.f, 1.f);
    FPage Q = P; Q.O = FVector2f::ZeroVector;
    const float W = Q.Size.X / Q.S, H = Q.Size.Y / Q.S;
    Q.Image(Pic(TEXT("Edge")), 0, 0, W, H, Fade(Fog > 0 ? Hex(0x9789C4) : Lagoon, .46f * A));
    for (int32 J = 0; J < 10; ++J)
    {
        const float D = 76 + 38 * (J % 4), X = W * (J % 2 ? .89f : .11f) - D * .5f;
        const float Y = H * (.13f + .17f * (J / 2)) - D * .5f + 9 * FMath::Sin(Since * 1.6f + J);
        if (Fog > 0) Q.Box(X,Y,D,D,Fade(Sand,A*.24f),D*.5f);
        else
        {
            Q.Ring(X-8,Y,D,D,Fade(Coral,.43f*A),D*.5f,5);
            Q.Ring(X+8,Y,D,D,Fade(Lagoon,.55f*A),D*.5f,5);
        }
    }
    ++P.L;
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
