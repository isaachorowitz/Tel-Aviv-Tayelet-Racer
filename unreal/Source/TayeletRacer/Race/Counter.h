#pragma once
#include "CoreMinimal.h"

/** Tells the game's own page that somebody is playing: a random number for this copy, and whether a race is on. Nothing about the person or the machine. */
namespace Race::Counter
{
    void Start(bool bOn, const FString& To);
    /** Once a frame. State is "menu" or "race". */
    void Step(float Dt, const TCHAR* State);
    /** "start" when a race begins, "finish" when the player crosses the line. */
    void Event(const TCHAR* What);
    /** Cached HUD text. Empty for disabled runs and browser builds with a DOM counter. */
    const FString& Audience();
}
