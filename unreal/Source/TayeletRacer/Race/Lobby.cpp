#include "RaceHudPage.h"
#include "RideIcons.h"
#include "BonusArt.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformApplicationMisc.h"
#include "HAL/PlatformProcess.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Page.h"
#include "RaceMode.h"
#include "RaceSound.h"
#include "UnrealClient.h"
#if PLATFORM_WASM
#include <emscripten.h>
#include <emscripten/threading.h>
#endif

using namespace Race;
using namespace HudInk;

/** A room that answers by itself, for looking at the screens without a server: -RaceFakeRoom=<number of people>. */
struct SRaceHud::FFake
{
    EOnline Now = EOnline::Off; FRoom R; FString Why; int32 Ping = 48, People = 8; float At = 0, Next = 0; bool bHold = false, bSlide = false; FString Mine = TEXT("Noa"); bool bGuest = false, bDressed = false;
    // Walking through the screens.
    struct FStep { float Wait; TFunction<void()> Do; FString Shot; int32 On; }; TArray<FStep> Steps; int32 Step = -1; double Since = 0; bool bAsked = false; FString Folder;
    static FSeat Person(int32 I)
    {
        static const TCHAR* Names[] = {TEXT("Maya"), TEXT("Maximilianus"), TEXT("נועה כהן-לוי"), TEXT("WWWWWWWWWWWW"), TEXT("Dan דני"), TEXT("\u202E\u0301\u4F60\n "), TEXT("אבי 2 Cool"), TEXT("Christopher1")};
        FSeat S; S.Seat = I; S.Racer = (I * 3 + 1) % Racers().Num(); S.Name = Names[I % 8]; S.bReady = I % 3 != 1; return S;
    }
};

EOnline SRaceHud::Link() const { return Fake ? Fake->Now : Mode && Mode->Net ? Mode->Net->State() : EOnline::Off; }
const FRoom& SRaceHud::Room() const { return Fake ? Fake->R : Mode->Net->Room(); }
const FString& SRaceHud::Why() const { return Fake ? Fake->Why : Mode->Net->Trouble(); }
int32 SRaceHud::Lag() const { return Fake ? Fake->Ping : Mode->Net->Ping(); }
void SRaceHud::Ask(EAsk What, int32 N, const FString& T, const FRaceSetup* S)
{
    if (What <= EAsk::Join) { Asked = What; if (What == EAsk::Join) Last = T; else Last.Reset(); bSat = false; }
    if (!Fake)
    {
        auto& Net = *Mode->Net; switch (What) { case EAsk::Quick: Net.Quick(); break; case EAsk::Create: Net.Create(); break; case EAsk::Join: Net.Join(T); break; case EAsk::Leave: Net.Leave(); break; case EAsk::Racer: Net.SetRacer(N); break; case EAsk::Name: Net.SetName(T); break; case EAsk::Ready: Net.SetReady(N != 0); break; case EAsk::Rules: Net.SetRules(*S); break; case EAsk::Go: Net.Go(); break; case EAsk::Again: Net.Again(); break; } return;
    }
    auto& F = *Fake; auto* Me = F.R.Seats.FindByPredicate([&F](const FSeat& X) { return X.Seat == F.R.You; }); F.At = 0;
    switch (What)
    {
    case EAsk::Quick: case EAsk::Create: case EAsk::Join: F.Now = EOnline::Joining; F.Why.Reset(); F.R = {}; F.R.bPublic = What == EAsk::Quick; F.bGuest = What == EAsk::Join; F.R.Code = What == EAsk::Join ? T : FString(TEXT("48213")); break;
    case EAsk::Leave: F.Now = EOnline::Off; F.Why.Reset(); F.R = {}; break;
    case EAsk::Racer: { if (Me) Me->Racer = N; FRaceSetup X = Mode->Setup; X.Racer = N; Mode->Preview(X); break; }
    case EAsk::Name: F.Mine = T; if (Me) Me->Name = T; break;
    case EAsk::Ready: if (Me) Me->bReady = N != 0; break;
    case EAsk::Rules: Mode->Preview(*S); break;
    case EAsk::Go: F.Now = EOnline::Racing; F.bDressed = false; Mode->Begin(Mode->Setup); break;
    case EAsk::Again: F.Now = EOnline::Lobby; for (auto& X : F.R.Seats) X.bReady = false; Mode->Preview(Mode->Setup); break;
    }
}
void SRaceHud::Joined(const AKart& K) { Note(Known(K), TEXT("Joined the race")); }
void SRaceHud::Home() { bFriends = bAgain = false; if (bTyping) Name(false); Ask(EAsk::Leave); if (Mode->Phase != EPhase::Menu) Mode->ToMenu(); }
void SRaceHud::Number(int32 D)
{
    // The fifth digit is the whole number, so it goes straight in.
    Hint.Reset(); Mode->Audio->Flat(TEXT("Tick"), .5f); if (D < 0) { Code.LeftChopInline(1); return; } if (Code.Len() >= 5) Code.Reset(); if (!D && Code.IsEmpty()) return; Code.AppendInt(D); if (Code.Len() == 5) Ask(EAsk::Join, 0, Code);
}
void SRaceHud::Enter(const FString& Words)
{
    // The number alone, or the invite link with the number in it.
    FString Run; for (int32 I = 0; I <= Words.Len(); ++I) { if (I < Words.Len() && Words[I] >= '0' && Words[I] <= '9') { Run.AppendChar(Words[I]); continue; } if (Run.Len() == 5 && Run[0] != '0') { Code = Run; Hint.Reset(); Ask(EAsk::Join, 0, Code); return; } Run.Reset(); }
    Hint = TEXT("No room number was copied");
}
void SRaceHud::Paste()
{
#if PLATFORM_WASM
    // The page is asked for its clipboard, and answers when the player has allowed it.
    bPasting = true; MAIN_THREAD_ASYNC_EM_ASM({
        globalThis.tayeletPaste = undefined;
        var none = function () { globalThis.tayeletPaste = null; };
        if (!navigator.clipboard || !navigator.clipboard.readText) none(); else navigator.clipboard.readText().then(function (t) { globalThis.tayeletPaste = t.slice(0, 200); }).catch(none);
    });
#else
    FString T; FPlatformApplicationMisc::ClipboardPaste(T); if (bTyping) for (TCHAR C : T) Letter(C); else Enter(T);
#endif
}
void SRaceHud::Focus(bool b) { auto& App = FSlateApplication::Get(); if (b) App.SetKeyboardFocus(AsShared(), EFocusCause::SetDirectly); else if (HasAnyUserFocus()) App.SetAllUserFocusToGameViewport(); }
void SRaceHud::Name(bool bKeep) { if (!bTyping) return; bTyping = false; if (bKeep) Ask(EAsk::Name, 0, Clean(Typed)); Focus(false); }
void SRaceHud::Letter(TCHAR C) { if (Typed.Len() < 12 && Drawable(C) && !(C == ' ' && Typed.IsEmpty())) Typed.AppendChar(C); }
FReply SRaceHud::OnKeyDown(const FGeometry& Geo, const FKeyEvent& E)
{
    if (!Mode) return FReply::Unhandled(); const FKey K = E.GetKey();
    if (K == EKeys::V && (E.IsControlDown() || E.IsCommandDown()) && (bTyping || Screen() == Friends)) { Paste(); return FReply::Handled(); }
    if (!bTyping) return FReply::Unhandled();
    if (K == EKeys::Enter) Name(true); else if (K == EKeys::Escape) Name(false); else if (K == EKeys::BackSpace) Typed.LeftChopInline(1); else if (K.IsGamepadKey()) return FReply::Unhandled(); return FReply::Handled();
}
FReply SRaceHud::OnKeyChar(const FGeometry& Geo, const FCharacterEvent& E) { if (!Mode || !bTyping) return FReply::Unhandled(); if (!E.IsControlDown() && !E.IsCommandDown()) Letter(E.GetCharacter()); return FReply::Handled(); }

// Row numbers. Friends: 0 create, 10 to 19 digits, 20 paste, 21 delete, 22 join, 23 back. Lobby: 0 start or ready, 1 leave, 2 copy link, 3 name, 4 to 7 the rules, 8 racer. Joining: 0 cancel. Trouble: 0 the way back, 1 menu.
int32 SRaceHud::First(int32 S) const { if (S == MainMenu) return 5; if (S == Lobby) { const auto& R = Room(); return !R.bPublic && R.bHost() && R.Seats.Num() < 2 ? 2 : 0; } return 0; }
int32 SRaceHud::Beside(int32 X, int32 Y) const
{
    // The nearest control in that direction, from where they were last drawn.
    TMap<int32, FSlateRect> All; for (const FHot& H : Hot) { if (auto* R = All.Find(H.Row)) *R = R->Expand(H.R); else All.Add(H.Row, H.R); }
    const FSlateRect* Now = All.Find(Row); if (!Now) return First(Screen()); int32 Best = Row; float Least = FLT_MAX; const FVector2f C(Now->GetCenter());
    // First whatever lies wholly that way, then, so that nothing is a dead end, whatever is at all that way.
    for (int32 Try = 0; Try < 2 && Best == Row; ++Try) for (const auto& [R, B] : All)
    {
        if (R == Row) continue; const FVector2f D = FVector2f(B.GetCenter()) - C; const float Gap = X > 0 ? B.Left - Now->Right : X < 0 ? Now->Left - B.Right : Y > 0 ? B.Top - Now->Bottom : Now->Top - B.Bottom; if (Try ? D.X * X + D.Y * Y < 4 : Gap < -4) continue;
        const float Off = X ? FMath::Max3(0.f, B.Top - Now->Bottom, Now->Top - B.Bottom) : FMath::Max3(0.f, B.Left - Now->Right, Now->Left - B.Right), Far = FMath::Max(0.f, Gap) + Off * 3 + .2f * FMath::Abs(X ? D.Y : D.X); if (Far < Least) { Least = Far; Best = R; }
    }
    return Best;
}
void SRaceHud::TurnRoom(int32 By)
{
    if (Screen() != Lobby) return; const int32 N = Racers().Num(); if (Row == 8) { Ask(EAsk::Racer, (Mode->Setup.Racer + By + N) % N); return; } if (Row < 4 || Row > 7 || (Row == 6 && Dusk()) || Room().bPublic || !Room().bHost()) return;
    FRaceSetup S = Mode->Setup; if (Row == 4) S.Course = (S.Course + By + Mode->Courses.Num()) % Mode->Courses.Num(); if (Row == 5) S.bBalagan = !S.bBalagan; if (Row == 6) S.bSunset = !S.bSunset; if (Row == 7) S.Level = (S.Level + By + 3) % 3; Ask(EAsk::Rules, 0, {}, &S);
}
void SRaceHud::ActRoom(int32 K, int32 R, int32 C)
{
    if (K == Friends)
    {
        if (R == 0) Ask(EAsk::Create); else if (R >= 10 && R < 20) Number(R - 10); else if (R == 20) Paste(); else if (R == 21) Number(-1); else if (R == 23) bFriends = false;
        else if (R == 22) { if (Code.Len() == 5) Ask(EAsk::Join, 0, Code); else Hint = TEXT("A room number has 5 digits"); } return;
    }
    if (K == Joining) { Home(); return; }
    if (K == Trouble)
    {
        if (R == 1) { Home(); return; }
#if PLATFORM_WASM
        if (Why().Contains(TEXT("Reload"))) { MAIN_THREAD_ASYNC_EM_ASM({ location.reload(); }); return; }
#else
        if (Why().Contains(TEXT("Reload"))) { if (!Fake) FPlatformProcess::LaunchURL(TEXT("https://tayelet.ziplyne.agency"), nullptr, nullptr); return; }
#endif
        const FString To = Last; const EAsk Same = Asked; const bool bBack = bSat && To.Len() == 5; Home(); if (bBack) Ask(EAsk::Join, 0, To); else if (Same == EAsk::Create || Same == EAsk::Quick) Ask(Same); else { bFriends = true; Code = To; Hint.Reset(); } return;
    }
    const FRoom& H = Room(); const bool bHost = !H.bPublic && H.bHost(); const FSeat* Me = H.Me();
    if (R == 0) { if (bHost && !H.bRaceOn) Ask(EAsk::Go); else if (!bHost) Ask(EAsk::Ready, !(Me && Me->bReady)); } if (R == 1) { Home(); return; }
    if (R == 2) { if (!Fake) Page::Share(TEXT("Race me on the Tel Aviv tayelet"), Mode->Net->InviteLink()); Copied = 2.5f; }
    if (R == 3) { if (bTyping) Name(true); else { Typed = Clean(Fake ? Fake->Mine : Mode->Net->MyName()).Left(12); bTyping = true; Focus(true); } }
    if (R == 8) { if (C >= 0) Ask(EAsk::Racer, C); else TurnRoom(1); }
    if (R >= 4 && R <= 7 && bHost) { if (C < 0) { TurnRoom(1); return; } FRaceSetup S = Mode->Setup; if (R == 4) S.Course = C; if (R == 5) S.bBalagan = C == 0; if (R == 6) S.bSunset = C == 1; if (R == 7) S.Level = C; Ask(EAsk::Rules, 0, {}, &S); }
}
void SRaceHud::TickRoom(float Dt, int32 S)
{
    static bool bLooked = false; if (!bLooked) { bLooked = true; int32 N = 0;
#if PLATFORM_WASM
        if (Race::Page::RoomAsked() == TEXT("create")) Asked = EAsk::Create;   // the page's Race Friends link makes a room by itself
#endif
        if (FParse::Value(FCommandLine::Get(), TEXT("RaceFakeRoom="), N)) { Fake = MakeShared<FFake>(); Fake->People = FMath::Clamp(N, 1, MaxSeats); if (!FParse::Value(FCommandLine::Get(), TEXT("RaceOut="), Fake->Folder)) Fake->Folder = FPaths::ProjectSavedDir() / TEXT("Race"); if (FParse::Param(FCommandLine::Get(), TEXT("RaceFakeTour"))) Fake->Step = 0; } }
    if (Fake) { Pretend(Dt); if (Fake->Step >= 0) Walk(); static FString Old; if (const FString Is = FString::Printf(TEXT("screen=%d row=%d code=%s racer=%d course=%d typed=%s"), S, Row, *Code, Mode->Setup.Racer, Mode->Setup.Course, *Typed); Is != Old) { Old = Is; UE_LOG(LogTemp, Display, TEXT("RACE_ON %s"), *Is); } }
    Copied = FMath::Max(0.f, Copied - Dt); if (Online() && Link() != EOnline::Joining && !Room().Code.IsEmpty()) { Last = Room().Code; bSat = true; bFriends = false; }
    // Slow for two seconds before the sign comes up, and well for two before it goes.
    static float Bad = 0; Bad = FMath::Clamp(Bad + (Link() == EOnline::Racing && Lag() > 220 ? Dt : -Dt), 0.f, 4.f); if (Bad > 2 || (Poor > 0 && Bad > .1f)) Poor = FMath::Min(1.f, Poor + Dt * 2); else Poor = FMath::Max(0.f, Poor - Dt * 2);
    if (bAgain && Link() == EOnline::Results) { bAgain = false; Ask(EAsk::Again); return; }
    if (S == Trouble && Since == 0 && Mode->Phase != EPhase::Menu) Mode->Pause(true);
    if (bTyping && S != Lobby) Name(false); if (S == Friends && !HasAnyUserFocus()) Focus(true); else if (S != Friends && !bTyping) Focus(false);
    if (S == Lobby)
    {
        // The rules light up for a moment when the host changes them, and a control that went away with the host's chair is not left chosen.
        const auto& R = Mode->Setup; const int32 New[] = {R.Course, R.bBalagan ? 0 : 1, R.bSunset ? 1 : 0, R.Level}; for (int32 I = 0; I < 4; ++I) { Changed[I] = Told[I] >= 0 && Told[I] != New[I] ? 1.f : FMath::Max(0.f, Changed[I] - Dt * .7f); Told[I] = New[I]; }
        if (Hot.Num() && Since > .2f && !Hot.ContainsByPredicate([this](const FHot& H) { return H.Row == Row; })) Row = 0;
    }
    else for (int32& T : Told) T = -1;
#if PLATFORM_WASM
    if (bPasting) if (const int32 N = MAIN_THREAD_EM_ASM_INT({ var t = globalThis.tayeletPaste; return t === undefined ? 0 : t === null ? -1 : t.length + 1; }))
    {
        bPasting = false; FString T; for (int32 I = 0; I < N - 1; ++I) T.AppendChar(TCHAR(MAIN_THREAD_EM_ASM_INT({ return globalThis.tayeletPaste.charCodeAt($0); }, I)));
        if (bTyping) for (TCHAR C : T) Letter(C); else if (S == Friends) { if (N > 0) Enter(T); else Hint = TEXT("Pasting is blocked. Type the number"); }
    }
#endif
}

void SRaceHud::Backdrop(FPage& P, float W) const { FPage Q = P; Q.O.X = 0; Q.Sweep(0, W + P.O.X / P.S, Fade(Ink, .93f), Fade(Ink, 0)); }
void SRaceHud::FriendsPage(FPage& P) const
{
    Backdrop(P, 1180); ++P.L; const float X = 96; Logo(P, X, 158, 92); P.Wave(X, 224, 680, Since, 1);
    Button(P, X, 276, 680, 92, 0, TEXT("Create Room"), 42, Coral, Dark);
    P.Text(TEXT("Join a Room"), X, 428, 34, Sand); P.Fit(Hint.IsEmpty() ? FString(TEXT("Type the number or paste the link")) : Hint, X + 680, 430, 24, 440, Hint.IsEmpty() ? Fade(Sand, .72f) : Sun, false, 1);
    const float W = 126.4f, G = 12; for (int32 I = 0; I < 5; ++I)
    {
        const float A = X + I * (W + G); const bool bNext = I == Code.Len(); P.Box(A, 462, W, 112, Fade(Sand, I < Code.Len() ? 1.f : .16f), 22); if (bNext) P.Ring(A, 462, W, 112, Sand, 22, 4); ++P.L;
        if (I < Code.Len()) P.Text(Code.Mid(I, 1), A + W / 2, 518, 76, Ink, true, .5f); else if (bNext && FMath::Frac(Since) < .55f) P.Box(A + W / 2 - 2, 490, 4, 56, Sand, 2); --P.L;
    }
    for (int32 I = 0; I < 10; ++I) { const int32 D = (I + 1) % 10; Button(P, X + I % 5 * (W + G), 602 + I / 5 * 88, W, 74, 10 + D, FString::FromInt(D), 38, Fade(Deep, .92f), Sand); }
    Button(P, X, 790, 218.7f, 74, 20, TEXT("Paste"), 30, Fade(Deep, .92f), Sand); Button(P, X + 230.7f, 790, 218.7f, 74, 21, TEXT("Delete"), 30, Fade(Deep, .92f), Sand); Button(P, X + 461.4f, 790, 218.7f, 74, 22, TEXT("Join"), 30, Code.Len() == 5 ? Lagoon : Fade(Lagoon, .35f), Code.Len() == 5 ? Ink : Sand);
    Button(P, X, 908, 218.7f, 74, 23, TEXT("Back"), 30, Fade(Deep, .92f), Sand);
}
void SRaceHud::JoiningPage(FPage& P) const
{
    Backdrop(P, 1180); ++P.L; const float X = 96; Logo(P, X, 158, 92); P.Wave(X, 224, 680, Since, 1);
    P.Busy(X + 34, 420, 24, Since, Sun); P.Fit(Asked == EAsk::Quick && Last.IsEmpty() ? FString(TEXT("Finding a Race")) : Asked == EAsk::Create && Last.IsEmpty() ? FString(TEXT("Creating a Room")) : Last.IsEmpty() ? FString(TEXT("Joining the Room")) : TEXT("Joining Room ") + Last, X + 92, 420, 50, 588, Sand);
    Button(P, X, 516, 260, 80, 0, TEXT("Cancel"), 32, Fade(Deep, .92f), Sand);
}
void SRaceHud::TroublePage(FPage& P) const
{
    if (Mode->Phase != EPhase::Menu) { FPage Q = P; Q.O = FVector2f::ZeroVector; Q.Box(0, 0, P.Size.X / P.S, P.Size.Y / P.S, Fade(Ink, .45f), 0); } Backdrop(P, 1180); ++P.L; const float X = 96; Logo(P, X, 158, 92); P.Wave(X, 224, 680, Since, 1);
    const bool bOld = Why().Contains(TEXT("Reload")), bRoom = Asked == EAsk::Join || Asked == EAsk::Leave;
    P.Text(bOld ? TEXT("New Version") : bSat ? TEXT("Disconnected") : bRoom ? TEXT("Couldn't Join") : TEXT("Couldn't Connect"), X, 390, 64, Sand);
    const float Y = 468 + P.Lines(Why().IsEmpty() ? FString(TEXT("The connection was lost.")) : bOld && !PLATFORM_WASM ? FString(TEXT("There is a newer version of the game. Download it to play with others.")) : Why(), X, 468, 32, 680, Sand) + 22;
    const TCHAR* Go = bOld ? (PLATFORM_WASM ? TEXT("Reload Page") : TEXT("Get New Version")) : bSat && Last.Len() == 5 ? TEXT("Rejoin Room") : bRoom ? TEXT("Enter Number") : TEXT("Try Again");
    Button(P, X, Y, 400, 88, 0, Go, 36, Coral, Dark); Button(P, X + 416, Y, 264, 88, 1, TEXT("Main Menu"), 30, Fade(Deep, .92f), Sand);
}
void SRaceHud::LobbyPage(FPage& P) const
{
    const FRoom& R = Room(); const auto& S = Mode->Setup; const bool bHost = !R.bPublic && R.bHost(); const FSeat* Me = R.Me(); const float X = 96; Backdrop(P, 1240); ++P.L;
    int32 Here = 0, Ready = 0; for (const FSeat& Q : R.Seats) { Here += !Q.bAway; Ready += Q.bReady && !Q.bAway && Q.Seat != R.Host; }
    if (R.bPublic)
    {
        P.Text(TEXT("Race Online"), X - 4, 122, 78, Sand); const FString Dots = FString::ChrN(1 + int32(Since * 2) % 3, '.');
        if (R.StartsIn >= 0) { const int32 N = FMath::CeilToInt(R.StartsIn); P.Text(TEXT("Starts in"), X + 680, 190, 28, Fade(Sand, .85f), false, 1); P.Text(FString::FromInt(N), X + 684, 114, 112, N <= 5 ? Sun : Sand, true, 1); }
        P.Text(Here < 2 ? TEXT("Looking for players") + Dots : FString::Printf(TEXT("%d players"), Here), X, 190, 30, Sun, true);
    }
    else
    {
        P.Text(TEXT("Room"), X, 72, 30, Sun); P.Text(R.Code, X - 4, 146, 108, Sand); const bool b = Copied > 0;
        Button(P, X + 400, 106, 280, 76, 2, b ? TEXT("Link Copied") : TEXT("Copy Invite Link"), 28, b ? Lagoon : Sun, b ? Ink : Dark);
    }
    P.Wave(X, 228, 680, Since, 1);
    // Eight places: the people first, then whoever fills the rest.
    const float W = 334, H = 72; const int32 Field = FMath::Max(FMath::Clamp(S.Field, 1, MaxSeats), R.Seats.Num());
    for (int32 I = 0; I < Field; ++I)
    {
        const float A = X + I % 2 * (W + 12), B = 268 + I / 2 * (H + 10);
        if (!R.Seats.IsValidIndex(I))
        {
            const bool bSeek = R.bPublic && I == R.Seats.Num(); P.Box(A, B, W, H, Fade(Deep, .42f), 24); ++P.L; if (bSeek) P.Busy(A + 40, B + H / 2, 13, Since, Sand); else P.Ring(A + 17, B + 13, 46, 46, Fade(Sand, .28f), 23, 3); P.Text(bSeek ? TEXT("Looking for a player") : TEXT("Computer Rival"), A + 82, B + H / 2, 22, Fade(Sand, .66f), false); --P.L; continue;
        }
        const FSeat& Q = R.Seats[I]; const bool bMe = Q.Seat == R.You, bBoss = !R.bPublic && Q.Seat == R.Host; const float Al = Q.bAway ? .5f : 1.f; const FLinearColor C = Fade(bMe ? Ink : Sand, Al);
        P.Box(A, B, W, H, bMe ? Fade(Sand, Al) : Fade(Deep, .92f), 24); ++P.L; Face(P, A + 12, B + 8, 56, Q.Racer, Al, !bMe); const float Tag = bBoss ? 82 : 54;
        P.Fit(Known(Q.Name, Q.Racer), A + 82, B + (Q.bAway ? 26 : H / 2), 25, W - 82 - Tag - 8, C); if (Q.bAway) P.Text(TEXT("Reconnecting"), A + 82, B + 52, 20, C, false);
        if (bBoss) { P.Box(A + W - 78, B + 20, 64, 32, bMe ? Ink : Sun, 16); ++P.L; P.Text(TEXT("Host"), A + W - 46, B + 36, 20, bMe ? Sand : Dark, true, .5f); --P.L; }
        else if (Q.bReady && !Q.bAway) { P.Box(A + W - 50, B + 18, 36, 36, Lagoon, 18); ++P.L; P.Image(Pic(TEXT("Tick")), A + W - 32 - 14, B + 36 - 14, 28, 28, Ink); --P.L; }
        --P.L;
    }
    // The rules: the host's to change, everyone else's to see change.
    const TCHAR* Label[] = {TEXT("Course"), TEXT("Mode"), TEXT("Light"), TEXT("Rivals")}; const FString Now[] = {CourseTitle(S.Course), ModeName[S.bBalagan ? 0 : 1], LightName[S.bSunset ? 1 : 0], LevelName[FMath::Clamp(S.Level, 0, 2)]}; const int32 On[] = {S.Course, S.bBalagan ? 0 : 1, S.bSunset ? 1 : 0, S.Level};
    const TArray<FString> All[] = {CourseTitles(), {ModeName[0], ModeName[1]}, {LightName[0], LightName[1]}, {LevelName[0], LevelName[1], LevelName[2]}};
    for (int32 I = 0; I < 4; ++I)
    {
        if (bHost) { const float Y = 634 + I * 60; if (I == 2 && Dusk()) { NoLight(P, X, Y, 530, 50, 23); continue; } P.Text(Label[I], X, Y, 24, Row == 4 + I ? Sun : Fade(Sand, .72f), false); Choices(P, X + 150, Y, 530, 50, 23, 4 + I, All[I], On[I]); continue; }
        const float A = X + I % 2 * (W + 12), Y = 652 + I / 2 * 92; if (I == 2 && Dusk()) { ++P.L; P.Text(Label[I], A, Y - 18, 22, Fade(Sand, .4f), false); P.Text(TEXT("Always Dusk"), A, Y + 16, 32, Fade(Sand, .5f)); --P.L; continue; } if (Changed[I] > 0) P.Box(A - 14, Y - 38, W + 14, 80, Fade(Sun, .30f * Changed[I]), 20); ++P.L; P.Text(Label[I], A, Y - 18, 22, Fade(Sand, .72f), false); P.Fit(Now[I], A, Y + 16, 32, W - 16, FMath::Lerp(Sand, Sun, Changed[I])); --P.L;
    }
    const bool bSet = Me && Me->bReady, bStarting = Link() == EOnline::Racing;
    if (bStarting) { P.Busy(X + 30, 920, 20, Since, Sun); P.Text(TEXT("Starting"), X + 76, 920, 42, Sand); }
    else if (bHost) Button(P, X, 876, 500, 88, 0, TEXT("Start Race"), 42, R.bRaceOn ? Fade(Coral, .4f) : Coral, Dark);
    else { Button(P, X, 876, 500, 88, 0, bSet ? TEXT("You're Ready") : TEXT("Ready"), 42, bSet ? Lagoon : Coral, bSet ? Ink : Dark); if (bSet) { ++P.L; P.Image(Pic(TEXT("Tick")), X + 64 - 25, 920 - 25, 51, 51, Ink); --P.L; } }
    Button(P, X + 516, 876, 164, 88, 1, TEXT("Leave"), 30, Fade(Deep, .92f), Sand);
    // One line on what everyone is waiting for.
    TArray<FString> Said; if (bStarting || R.bRaceOn) {} else if (R.bPublic) { if (Here > 1) Said = {FString::Printf(TEXT("%d of %d ready. Starts early when everyone is."), Ready + (R.Seats.ContainsByPredicate([&R](const FSeat& Q) { return Q.Seat == R.Host && Q.bReady && !Q.bAway; }) ? 1 : 0), Here)}; }
    else if (bHost) Said = {Here < 2 ? FString(TEXT("Send the link to a friend, or start with computer rivals")) : FString::Printf(TEXT("%d of %d ready"), Ready, Here - 1)};
    else if (const FSeat* B = R.Seats.FindByPredicate([&R](const FSeat& Q) { return Q.Seat == R.Host; })) Said = {TEXT("Waiting for "), Known(B->Name, B->Racer), TEXT(" to start")};
    P.Parts(Said, X + 4, 1008, 25, Fade(Sand, .85f));
    // This player's own corner, under the kart: the name and the face.
    const int32 N = Racers().Num(); constexpr int Cols=11; const float Fw=56, Pw=Cols*(Fw+10)-10+48, L=1824-Pw, T=1020-2*(Fw+10)-104; P.Box(L, T - 8, Pw, 1020 - T + 8, Fade(Ink, .84f), 34); ++P.L;
    if (R.bPublic) { const auto& Q = Racers()[FMath::Clamp(S.Racer, 0, N - 1)]; P.Text(Q.Name, L + 26, T + 36, 38, Sand); P.Text(Q.Hebrew, L + Pw - 26, T + 36, 32, Sun, true, 1); }
    else
    {
        const FString Mine = bTyping ? Typed : Clean(Fake ? Fake->Mine : Mode->Net->MyName()); const float A = L + 182, Wd = Pw - 182 - 24; P.Text(TEXT("Your Name"), L + 28, T + 36, 25, Row == 3 ? Sun : Fade(Sand, .8f), false); P.Box(A, T + 6, Wd, 60, bTyping ? Sand : Deep, 20); if (Row == 3 || bTyping) P.Ring(A, T + 6, Wd, 60, Sun, 20, 4); ++P.L;
        const float Tw = P.Fit(Mine.IsEmpty() && !bTyping ? FString(Racers()[FMath::Clamp(S.Racer, 0, N - 1)].Name) : Mine, A + 22, T + 36, 30, Wd - 150, bTyping ? Ink : Mine.IsEmpty() ? Fade(Sand, .5f) : Sand);
        // A Hebrew name grows to the left, so the cursor waits at its left end.
        if (bTyping && FMath::Frac(Since * 1.2f) < .6f) P.Box(A + 22 + (Mine.IsEmpty() || !FromLeft(Mine) ? -5 : Tw + 3), T + 18, 3, 36, Coral, 1); P.Text(bTyping ? FString::Printf(TEXT("%d of 12"), Typed.Len()) : FString(TEXT("Change")), A + Wd - 22, T + 36, 22, bTyping ? Fade(Ink, .6f) : Sun, !bTyping, 1); --P.L; Zone(P, A, T + 6, Wd, 60, 3);
    }
    for (int32 I = 0; I < N; ++I)
    {
        const float A = L + 24 + I%Cols * (Fw + 10), B = T + 84 + I/Cols * (Fw+10); const bool b = S.Racer == I; P.Box(A, B, Fw, Fw, b ? Sand : Fade(Racers()[I].Paint * .55f + Deep * .45f, .95f), 18); if (b) P.Ring(A - 4, B - 4, Fw + 8, Fw + 8, Row == 8 ? Sun : Coral, 21, 5); ++P.L; if (const auto* Q = Portrait(I); !Q) DrawRide(P,I,A+Fw/2,B+Fw/2,Fw-4,1); else P.Image(Q, A + 4, B + 3, Fw - 8, Fw - 3); --P.L; Zone(P, A, B, Fw + 10, Fw, 8, I);
    }
    if (!Why().IsEmpty()) Pill(P, 1824, 48, Why(), Coral); else if (R.bRaceOn) Pill(P, 1824, 48, TEXT("They're racing now. You're in the next one."), Sun);
}

void SRaceHud::Pretend(float Dt)
{
    auto& F = *Fake; F.At += Dt; if (F.bHold) return; auto& R = F.R;
    // Room 11111 is full. In any other room the host starts a little after this player is ready.
    if (F.Now == EOnline::Joining && F.At > 1.2f && F.R.Code == TEXT("11111")) { F.Now = EOnline::Lost; F.Why = TEXT("That room is full."); return; }
    if (F.Now == EOnline::Joining && F.At > 1.2f)
    {
        F.Now = EOnline::Lobby; F.At = 0; F.Next = 1.2f; R.You = F.bGuest ? 1 : 0; R.Host = 0; R.StartsIn = R.bPublic ? 15 : -1; Mode->Setup.Field = 8;
        for (int32 I = 0; I <= R.You; ++I) { FSeat S = FFake::Person(I); if (I == R.You) { S.Racer = Mode->Setup.Racer; S.Name = R.bPublic ? FString() : F.Mine; S.bReady = false; } R.Seats.Add(S); }
    }
    if (F.Now == EOnline::Lobby)
    {
        if (F.bGuest && F.At > 4 && R.Me() && R.Me()->bReady) { Ask(EAsk::Go); return; }
        if (F.At > F.Next && R.Seats.Num() < F.People) { FSeat S = FFake::Person(R.Seats.Num()); if (R.bPublic) S.Name.Reset(); R.Seats.Add(S); F.Next = F.At + 1.2f; }
        if (R.bPublic) { R.StartsIn = FMath::Max(0.f, R.StartsIn - Dt); if (R.StartsIn <= 0) Ask(EAsk::Go); }
    }
    if ((F.Now == EOnline::Racing || F.Now == EOnline::Results) && !F.bDressed && Mode->Karts.Num() > 1)
    {
        F.bDressed = true; int32 Next = 0; for (int32 I = 0; I < Mode->Karts.Num(); ++I) { AKart& K = *Mode->Karts[I]; if (I == Mode->PlayerAt) { K.Who = R.You; K.Handle = R.bPublic ? FString() : F.Mine; continue; } if (Next == R.You) ++Next; if (R.Seats.IsValidIndex(Next)) { K.Who = R.Seats[Next].Seat; K.Handle = R.Seats[Next].Name; } ++Next; }
    }
    if (F.Now == EOnline::Racing && Mode->Phase == EPhase::Done) { int32 Out = -1; for (int32 I : Mode->Order) if (Mode->Karts[I]->Who >= 0 && !Mode->Karts[I]->bDone && Out < 0) Out = I; Mode->Watching = Out; if (Out < 0) F.Now = EOnline::Results; }
}
void SRaceHud::Walk()
{
    // Every screen and state once, with a picture of each, at whatever size the game was started.
    auto& F = *Fake; auto& R = F.R; if (F.bSlide && Mode->Player()) Mode->Player()->Drift = 1.2f;
    if (!F.Steps.Num())
    {
        auto Add = [&F](float Wait, const TCHAR* Shot, TFunction<void()> Do, int32 On = -1) { F.Steps.Add({Wait, MoveTemp(Do), Shot, On}); }; const int32 Off = -2; // Off: the countdown is over.
        auto Fill = [this, &F, &R](int32 N, int32 You, bool bPublic) { F.bHold = true; F.Why.Reset(); F.Now = EOnline::Lobby; R = {}; R.Code = TEXT("48213"); R.bPublic = bPublic; R.You = You; R.Host = 0; R.StartsIn = bPublic ? 11.4f : -1; Mode->Setup.Field = 8; for (int32 I = 0; I < N; ++I) { R.Seats.Add(FFake::Person(I)); if (bPublic) R.Seats.Last().Name.Reset(); if (I == You) { R.Seats.Last().Racer = Mode->Setup.Racer; if (!bPublic) R.Seats.Last().Name = F.Mine; } } };
        auto Lose = [this, &F, &R](EAsk How, bool bIn, const TCHAR* Words) { F.bHold = true; F.Now = EOnline::Lost; F.Why = Words; R = {}; Asked = How; bSat = bIn; Last = How == EAsk::Join || bIn ? TEXT("48213") : TEXT(""); Was = -1; };
        auto Put = [this](int32 I, float Along, float Side, float V) { AKart& K = *Mode->Karts[I]; const FSpot X = Mode->Course().At(Along); K.Sim.Place(X.P + X.Right * Side + FVector(0, 0, .05), FMath::Atan2(X.Dir.Y, X.Dir.X)); K.Sim.V = X.Dir * V; K.Along = K.Best = K.Gained = Along; K.Side = Side; K.Stuck = K.Idle = 0; };
        // A real click in the middle of a control, the way a mouse does it.
        auto Click = [this](int32 R, int32 C) { const FHot* H = Hot.FindByPredicate([R, C](const FHot& X) { return X.Row == R && X.Choice == C; }); if (!H) { UE_LOG(LogTemp, Display, TEXT("RACE_CLICK WRONG no control %d %d"), R, C); return; } const FGeometry& Geo = GetCachedGeometry(); const FVector2D At = Geo.LocalToAbsolute(H->R.GetCenter()); OnMouseButtonDown(Geo, FPointerEvent(0, At, At, TSet<FKey>(), EKeys::LeftMouseButton, 0, FModifierKeysState())); };
        // The player in the middle of the pack, everybody else close ahead and behind.
        auto Pack = [this, Put](float At, float V) { static const float Ahead[] = {5, 9, 9.6f, 16, 27, 45, -5, 70}, Side[] = {1.2f, -1.4f, .5f, 1.6f, -.6f, .4f, -1.2f, 1}; int32 N = 0; for (int32 I = 0; I < Mode->Karts.Num(); ++I) { if (I == Mode->PlayerAt) Put(I, At, -.4f, V); else { Put(I, At + Ahead[N % 8], Side[N % 8], V); ++N; } } Mode->Pause(false); };
        F.Since = 0; IFileManager::Get().MakeDirectory(*F.Folder, true);
        if (FParse::Param(FCommandLine::Get(), TEXT("RaceFakeShort")))
        {
            // Only what depends on the course and the mode.
            auto To = [this](const TCHAR* Id, bool bBalagan) { FRaceSetup S = Mode->Setup; S.Course = FMath::Max(0, Mode->Courses.IndexOfByPredicate([Id](const FCourse& C) { return C.Id == Id; })); S.bBalagan = bBalagan; Mode->Preview(S); };
            Add(20, TEXT("60_uman_menu"), [To] { To(TEXT("uman"), true); }); Add(2, TEXT("61_uman_host"), [Fill] { Fill(3, 0, false); }); Add(1, TEXT("62_uman_guest"), [Fill] { Fill(3, 1, false); });
            Add(4, TEXT("63_grid_balagan"), [this, &F, To] { Home(); To(TEXT("boardwalk"), true); F.bHold = false; Mode->Begin(Mode->Setup); }); Add(1, TEXT("64_start"), [] {}, Off);
            Add(.8f, TEXT("65_slide"), [this, &F, Pack] { Pack(1330, 14); F.bSlide = true; Mode->Player()->Item = 5; Mode->Player()->ItemRoll = 0; Note(TEXT("Galgalatz"), TEXT("Pop on the way to the beach")); }); Add(.5f, TEXT("66_slide_verse"), [Pack] { Pack(1400, 14); });
            Add(.6f, TEXT("67_pause_balagan"), [this, &F] { F.bSlide = false; Mode->Pause(true); }); Add(4, TEXT("68_grid_simulation"), [this, To] { Mode->Pause(false); To(TEXT("boardwalk"), false); Mode->Begin(Mode->Setup); }); Add(.6f, TEXT("69_pause_simulation"), [this] { Mode->Pause(true); }); return;
        }
        Add(20, TEXT("01_menu"), [] {}); Add(.6f, TEXT("02_menu_solo"), [this, Click] { Row = 6; }); Add(.6f, TEXT("52_menu_cool"), [this, Click] { Click(9, -1); }); Add(.6f, TEXT("03_friends"), [this, Click] { Click(9, -1); Click(7, -1); }); Add(.4f, TEXT("04_friends_typing"), [this, Click] { for (int32 D : {4, 8, 2}) Number(D); }); Add(.4f, TEXT("05_friends_hint"), [this, Click] { Click(22, -1); });
        Add(.5f, TEXT("06_joining"), [this, &F] { F.bHold = true; Number(1); Number(3); }); Add(.5f, TEXT("07_finding"), [this, &F] { Home(); F.bHold = true; Ask(EAsk::Quick); }); Add(.5f, TEXT("08_creating"), [this, &F] { Home(); F.bHold = true; Ask(EAsk::Create); });
        Add(1, TEXT("09_host_alone"), [this, Click, Fill] { Fill(1, 0, false); }); Add(.4f, TEXT("10_host_copied"), [this, Click] { Click(2, -1); }); Add(3, TEXT("11_host_eight"), [this, Click, Fill] { Fill(8, 0, false); Row = 0; }); Add(.7f, TEXT("12_host_rules"), [this, Click] { Click(4, Mode->Courses.Num() - 1); Click(6, 1); });
        Add(.5f, TEXT("13_name_typing"), [this, Click] { Click(3, -1); Typed.Reset(); for (TCHAR C : FString(TEXT("Bartholomew"))) Letter(C); }); Add(.5f, TEXT("14_name_hebrew"), [this] { Typed.Reset(); for (TCHAR C : FString(TEXT("אברהם שמואלי"))) FSlateApplication::Get().ProcessKeyCharEvent(FCharacterEvent(C, FModifierKeysState(), 0, false)); UE_LOG(LogTemp, Display, TEXT("RACE_TYPED %d of 12 by key, focus %d"), Typed.Len(), int32(HasAnyUserFocus().IsSet())); }); Add(.5f, TEXT("15_name_saved"), [this] { Name(true); });
        Add(1, TEXT("16_guest"), [this, Click, Fill, &F] { FRaceSetup S = Mode->Setup; S.Course = 0; S.bSunset = false; F.Mine = TEXT("Noa"); Mode->Preview(S); Fill(3, 1, false); Fake->R.Seats[1].bReady = false; }); Add(.25f, TEXT("17_guest_rules_change"), [this] { FRaceSetup S = Mode->Setup; S.bBalagan = false; S.Level = 2; Ask(EAsk::Rules, 0, {}, &S); }); Add(.6f, TEXT("18_guest_ready"), [this, Click, &R] { Click(0, -1); R.Seats[2].bAway = true; }); Add(.6f, TEXT("19_guest_race_on"), [&R] { R.bRaceOn = true; }); Add(.6f, TEXT("20_guest_line_dropped"), [&F, &R] { R.bRaceOn = false; F.Why = TEXT("Connection lost. Trying again."); });
        Add(1, TEXT("21_quick_alone"), [Fill] { Fill(1, 0, true); }); Add(.6f, TEXT("22_quick_eight"), [this, Click, Fill, &R] { Fill(8, 2, true); R.StartsIn = 3.2f; Click(8, 0); });
        Add(.6f, TEXT("23_full"), [Lose] { Lose(EAsk::Join, false, TEXT("That room is full.")); }); Add(.6f, TEXT("24_no_room"), [Lose] { Lose(EAsk::Join, false, TEXT("There is no room with that number.")); }); Add(.6f, TEXT("25_old_version"), [Lose] { Lose(EAsk::Quick, false, TEXT("There is a newer version of the game. Reload the page to play with others.")); }); Add(.6f, TEXT("26_no_answer"), [Lose] { Lose(EAsk::Create, false, TEXT("The race server did not answer. Check your connection and try again.")); }); Add(.6f, TEXT("27_lost"), [Lose] { Lose(EAsk::Create, true, TEXT("The connection was lost.")); });
        Add(3, TEXT("28_grid"), [this, Fill] { FRaceSetup S = Mode->Setup; S.bBalagan = true; S.Level = 1; S.Course = 0; Mode->Preview(S); Fill(8, 0, false); Ask(EAsk::Go); }); Add(3.6f, TEXT("29_count"), [&F] { F.bHold = false; }); Add(4, TEXT("30_start"), [] {}, Off);
        Add(1.2f, TEXT("31_race_names"), [Pack] { Pack(420, 14); }); Add(.35f, TEXT("32_beans"), [this, Pack] { Pack(700, 14); Mode->Player()->Item = 7; Mode->Player()->ItemRoll = 0; Mode->Player()->Beans = 6; BeanPop = 1; LastBeans = 5; Note(TEXT("Galgalatz"), TEXT("Pop on the way to the beach")); }); Add(.5f, TEXT("51_call_over_names"), [this, Pack] { Pack(800, 14); Mode->Player()->Beans = 10; }); Add(1, TEXT("33_slow_line"), [this, &F, Pack] { F.Ping = 400; Poor = 1; Pack(900, 14); });
        Add(.07f, TEXT("34_schug_lands"), [this, &F, Pack] { F.Ping = 40; Pack(1100, 14); SchugLong = 0; Mode->Player()->Schug = 3; }); Add(.35f, TEXT("35_schug"), [] {}); Add(.9f, TEXT("36_schug_later"), [this] { Mode->Player()->Schug = FMath::Max(Mode->Player()->Schug, .9f); }); Add(.6f, TEXT("37_ticket"), [this, Pack] { Mode->Player()->Schug = 0; Pack(1400, 14); Mode->Player()->Slowed = 3; });
        Add(.8f, TEXT("38_race_menu"), [this, Pack] { Mode->Player()->Slowed = 0; Pack(1700, 14); Mode->Pause(true); }); Add(.6f, TEXT("53_race_menu_cool"), [Click] { Click(5, -1); }); Add(.6f, TEXT("39_lost_in_race"), [this, &F, Click] { Click(5, -1); Mode->Pause(false); Asked = EAsk::Join; F.Now = EOnline::Lost; F.Why = TEXT("The connection was lost."); });
        Add(3.6f, TEXT("40_results_filling"), [this, Click, &F, Put] { F.Now = EOnline::Racing; F.Why.Reset(); Mode->Pause(false); const float L = Mode->Course().Length; int32 N = 0; for (int32 I = 0; I < Mode->Karts.Num(); ++I) if (I == Mode->PlayerAt) Put(I, L - 34, 0, 16); else { Put(I, N < 2 ? L - 30 - N * 2 : 900 + N * 90, N & 1 ? 1.5f : -1.5f, 16); ++N; } }, Table); Add(.6f, TEXT("41_results_waiting"), [this, Click] { Click(0, -1); });
        Add(1.5f, TEXT("42_results"), [this, Click, &F] { bAgain = false; F.Now = EOnline::Results; F.bHold = true; Mode->Watching = -1; int32 N = 0; for (int32 I : Mode->Order) { AKart& K = *Mode->Karts[I]; if (!K.bDone && N++ < 4) { K.bDone = true; K.Finish = 182.4f + N * 2.31f; K.Landed = N * 3; } } }); Add(2, TEXT("43_again"), [this, Click, &F] { F.bHold = true; Click(0, -1); });
        Add(3, TEXT("44_one_person_race"), [this, Click, Fill, &F] { Fill(1, 0, false); F.bHold = false; F.People = 1; Ask(EAsk::Go); }); Add(8, TEXT("45_one_person_start"), [] {}, Off); Add(3.6f, TEXT("46_one_person_results"), [this, Put] { Put(Mode->PlayerAt, Mode->Course().Length - 34, 0, 16); }, Table); Add(2, TEXT("47_menu_again"), [this, Click] { Click(2, -1); });
        Add(3, TEXT("48_alone_grid"), [this, Click] { Click(6, -1); }); Add(6, TEXT("49_alone_pause"), [this] { Mode->Pause(true); });
        // The order Hebrew is put in for the browser, where nothing else would show a mistake.
        const TCHAR* Say[][2] = {{TEXT("שלום"), TEXT("םולש")}, {TEXT("Dan דני"), TEXT("Dan ינד")}, {TEXT("אבי 2 Cool"), TEXT("Cool 2 יבא")}, {TEXT("Dan דני כהן 7"), TEXT("Dan 7 ןהכ ינד")}, {TEXT("נועה 12"), TEXT("12 העונ")}, {TEXT("Maya"), TEXT("Maya")}, {TEXT("2Cool דני"), TEXT("2Cool ינד")}, {TEXT("דני 2Cool אבי"), TEXT("יבא 2Cool ינד")}, {TEXT("נועה כהן-לוי"), TEXT("יול-ןהכ העונ")}, {TEXT("Dan 7 דני"), TEXT("Dan 7 ינד")}, {TEXT("7 דני"), TEXT("ינד 7")}, {TEXT("דני7"), TEXT("7ינד")}, {TEXT("אבי Cool Guy 3"), TEXT("Cool Guy 3 יבא")}};
        for (const auto& X : Say) { const bool b = Drawn(X[0]) == X[1]; UE_LOG(LogTemp, Display, TEXT("RACE_DRAWN %s %s -> %s"), b ? TEXT("ok") : TEXT("WRONG"), X[0], *Drawn(X[0])); }
    }
    const double T = FPlatformTime::Seconds(); if (FScreenshotRequest::IsScreenshotRequested()) return; if (F.Step >= F.Steps.Num()) { UE_LOG(LogTemp, Display, TEXT("RACE_WALK_DONE %d"), F.Step); FPlatformMisc::RequestExit(false); return; }
    auto& X = F.Steps[F.Step]; if (!F.bAsked) { F.bAsked = true; F.Since = T; X.Do(); return; }
    // On a slow machine the finish takes longer: the picture waits for the screen it is of, and then for it to settle.
    if (X.On == -2 && (Mode->Phase != EPhase::Race || Mode->Clock() < 1.5f) && T - F.Since < 90) return;
    if (X.On >= 0 && Screen() != X.On && T - F.Since < 150) { X.Wait = float(T - F.Since) + 1; return; } if (T - F.Since < X.Wait) return;
    // Every control inside the window, clear of the page's corner, and no two over each other.
    const FVector2D Z = GetCachedGeometry().GetLocalSize(); const double K = FMath::Min(Z.X / 1920, Z.Y / 1080); int32 Bad = 0; FString All; for (int32 I = 0; I < Hot.Num(); ++I)
    {
        const auto& A = Hot[I]; const FVector2D C = A.R.GetCenter(); All += FString::Printf(TEXT(" %d/%d@%.0f,%.0f"), A.Row, A.Choice, C.X, C.Y); Bad += (A.R.Bottom > Z.Y - 46 * K && A.R.Right > Z.X * .5 + 640 * K && A.R.Left < Z.X * .5 + 888 * K) || A.R.Left < 0 || A.R.Top < 0 || A.R.Right > Z.X || A.R.Bottom > Z.Y;
        for (int32 J = 0; J < I; ++J) if (Hot[J].Row != A.Row) { bool bOver = false; const FSlateRect O = A.R.IntersectionWith(Hot[J].R, bOver); Bad += bOver && O.GetSize().X > 1 && O.GetSize().Y > 1; }
    }
    UE_LOG(LogTemp, Display, TEXT("RACE_HOT %s %s screen=%d%s"), Bad ? TEXT("WRONG") : TEXT("ok"), *X.Shot, Screen(), *All);
    FScreenshotRequest::RequestScreenshot(F.Folder / X.Shot + TEXT(".png"), true, false); ++F.Step; F.bAsked = false;
}
