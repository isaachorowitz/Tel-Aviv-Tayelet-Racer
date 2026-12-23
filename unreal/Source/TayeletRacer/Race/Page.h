#pragma once
#include "CoreMinimal.h"

/** The web page around the browser version: the engine there has no web requests and no folders of the player's own. */
namespace Race::Page
{
#if PLATFORM_WASM
    /** Posts one beat to the counter and returns how many are playing by the last answer. */
    int32 Beat(const FString& Json);
    /** Hands a finished picture to the browser as a download. */
    void Keep(const FString& Name, const TArray64<uint8>& Png);
#endif
}
