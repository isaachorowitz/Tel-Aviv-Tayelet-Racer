#include "RaceMode.h"
#include "Balagan.h"
#include "Course.h"
#include "Kart.h"
#include "UnrealClient.h"
#include "Engine/GameViewportClient.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "Misc/FileHelper.h"

using namespace Race;

/**
 * -RaceTurns=<folder> plays the race a moment at a time for whoever cannot play it live: the game stands still until do.txt appears there.
 *   for 1.5 every 0.5         how long to play and how often to keep a picture
 *   W 0 1.5                   a key, when it goes down and when it comes up. Held to the very end, it stays down into the next turn if that names it from 0.
 * It then writes seen.txt with ten lines a second of what the kart did, keeps the pictures beside it, and takes do.txt away. "quit" ends the game.
 * Run it with a fixed step, so that the same keys always give the same race.
 */
bool ARaceMode::Turn(float Dt)
{
    struct FPress { FKey Key; float From, To; bool bDown = false; };
    static FString Dir; static const bool bOn = FParse::Value(FCommandLine::Get(), TEXT("RaceTurns="), Dir); if (!bOn || Phase == EPhase::Menu) return true;
    static TArray<FPress> Plan; static TArray<FString> Seen; static float At = -1, For = 0, Every = 0, Pic = 0, Row = 0; static int32 Number = 0, Settle = 0;
    // The start lights are watched, not played. The first turn begins with the race.
    if (Phase < EPhase::Race) return true;
    auto* PC = GetWorld()->GetFirstPlayerController(); auto* Port = GetWorld()->GetGameViewport() ? GetWorld()->GetGameViewport()->Viewport : nullptr; AKart* K = Player(); if (!PC || !Port || !K) return true;
    auto Press = [&](const FKey& Key, bool bDown) { PC->InputKey(FInputKeyEventArgs(Port, FInputDeviceId::CreateFromInternalId(0), Key, bDown ? IE_Pressed : IE_Released, bDown ? 1.f : 0.f, false, FPlatformTime::Cycles64())); };
    auto Snap = [&] { FScreenshotRequest::RequestScreenshot(Dir / FString::Printf(TEXT("turn%03d_%04.0f.png"), Number, At * 1000), true, false); };
    const FString Do = Dir / TEXT("do.txt"), Out = Dir / TEXT("seen.txt");
    if (At < 0)
    {
        FString Text; if (Settle > 0) { --Settle; return false; }   // the last picture is still being taken
        if (!FPaths::FileExists(Do) || !FFileHelper::LoadFileToString(Text, *Do) || !Text.Contains(TEXT("end"))) { FPlatformProcess::Sleep(.05f); return false; }
        IFileManager::Get().Delete(*Do); TArray<FString> Rows; Text.ParseIntoArrayLines(Rows); TArray<FPress> Next; For = 1; Every = .5f;
        for (const FString& R : Rows)
        {
            TArray<FString> W; R.ParseIntoArrayWS(W); if (!W.Num() || W[0] == TEXT("end")) continue;
            if (W[0] == TEXT("quit")) { FPlatformMisc::RequestExit(false); return false; }
            if (W[0] == TEXT("for")) { For = FMath::Clamp(FCString::Atof(*W[1]), .05f, 30.f); if (W.Num() > 3) Every = FMath::Max(.05f, FCString::Atof(*W[3])); continue; }
            FPress P{FKey(*W[0]), W.Num() > 1 ? FCString::Atof(*W[1]) : 0.f, W.Num() > 2 ? FCString::Atof(*W[2]) : For}; if (P.Key.IsValid() && P.To > P.From) Next.Add(P); else Seen.Add(TEXT("not understood: ") + R);
        }
        for (auto& P : Plan) if (P.bDown) { FPress* Same = Next.FindByPredicate([&](const FPress& X) { return X.Key == P.Key && X.From <= 0; }); if (Same) Same->bDown = true; else Press(P.Key, false); }
        Plan = MoveTemp(Next); At = Pic = Row = 0; ++Number;
        Seen.Add(TEXT("t      along   side/half  speed  nose  slip  wheel  slide boost bump  rank item beans  ahead: bend at 10 25 50 m | nearest kart ahead, side"));
    }
    for (auto& P : Plan) { const bool bWant = At >= P.From && At < P.To; if (bWant != P.bDown) { Press(P.Key, bWant); P.bDown = bWant; } }
    if (At >= Row)
    {
        Row += .1f; const FCourse& C = Course(); const FSpot X = C.At(K->Along); const FVector F = K->Sim.Pose.Q.GetForwardVector(); auto Deg = [](double V) { return FMath::RadiansToDegrees(V); };
        auto Bend = [&](float D) { const FSpot Y = C.At(FMath::Min(K->Along + D, C.Length - 1)); return Deg(FMath::Atan2(X.Dir.X * Y.Dir.Y - X.Dir.Y * Y.Dir.X, X.Dir.X * Y.Dir.X + X.Dir.Y * Y.Dir.Y)); };
        const AKart* Near = nullptr; for (const auto& O : Karts) if (O != K && O->Along > K->Along && (!Near || O->Along < Near->Along)) Near = O;
        Seen.Add(FString::Printf(TEXT("%6.1f %6.1f %5.1f/%.1f %6.1f %5.0f %5.0f %6.2f %6.2f %5.2f %4.1f %4d %4d %5d  %4.0f %4.0f %4.0f | %s"), RaceClock, K->Along, K->Side, X.Half, K->Sim.V.Size(), Deg(FMath::Atan2(X.Dir.X * F.Y - X.Dir.Y * F.X, X.Dir.X * F.X + X.Dir.Y * F.Y)), Deg(K->Sim.SlipAngle()), K->Sim.SteerAngle, K->Drift, K->Sim.Boost, K->LastBump, K->Rank, K->ItemRoll > 0 ? -2 : K->Item, K->Beans, Bend(10), Bend(25), Bend(50), Near ? *FString::Printf(TEXT("%.1f %.1f"), Near->Along - K->Along, Near->Side - K->Side) : TEXT("none")));
    }
    if (At >= Pic) { Snap(); Pic += Every; }
    At += Dt;
    if (At >= For - 1e-4f || Phase == EPhase::Done)
    {
        At = For; Snap(); if (Phase == EPhase::Done) Seen.Add(FString::Printf(TEXT("finished in %.2f, place %d"), K->Finish, K->Rank)); FFileHelper::SaveStringArrayToFile(Seen, *(Out + TEXT(".part"))); IFileManager::Get().Move(*Out, *(Out + TEXT(".part"))); Seen.Reset(); At = -1; Settle = 3;
    }
    return true;
}
