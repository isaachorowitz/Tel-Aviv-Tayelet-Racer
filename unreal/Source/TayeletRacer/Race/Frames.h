#pragma once
#include "CoreMinimal.h"

/** In the browser the engine's own frame limit (t.MaxFPS) waits by spinning and pays no attention to the screen. This makes it leave out whole screen frames and sleep. */
namespace Race { void KeepFrames(); }
