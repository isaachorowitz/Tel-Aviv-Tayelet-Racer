#pragma once

#include "CoreMinimal.h"
#if PLATFORM_WASM
#include <emscripten.h>
#include <emscripten/threading.h>
#endif

namespace Race::Touch
{
    // Keep these in sync with shell/touch.js. Read once per frame, including menus.
    enum : int32
    {
        Left = 1, Right = 2, Gas = 4, Brake = 8, Slide = 16,
        Item = 32, Recover = 64, Pause = 128, Visible = 256
    };

    inline int32 Read(bool bDriving, bool bItems = true)
    {
#if PLATFORM_WASM
        // A desktop without a touch digitizer never needs a per-frame main-thread round trip.
        static const bool bCapable = MAIN_THREAD_EM_ASM_INT({
            return navigator.maxTouchPoints > 0 || matchMedia("(pointer: coarse)").matches ? 1 : 0;
        }) != 0;
        if (!bCapable) return 0;
        return MAIN_THREAD_EM_ASM_INT({
            return globalThis.tayeletTouch ? globalThis.tayeletTouch($0, $1) : 0;
        }, int32(bDriving), int32(bItems));
#else
        return 0;
#endif
    }
}
