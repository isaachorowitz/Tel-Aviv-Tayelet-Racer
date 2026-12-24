#pragma once
#include "CoreMinimal.h"

class ARaceEnvironment;

/** Uman, the course away from home. It lives in its own level, which is read only while the course is chosen and let go afterwards. */
namespace Uman
{
    /** Call after the light is set, every time a course is shown. Loads or drops the level, hides or returns Tel Aviv, and turns the evening down to dusk. */
    void Show(ARaceEnvironment& World, bool bOn);
    /** True when the level is on screen, or is not needed. */
    bool Ready();
}
