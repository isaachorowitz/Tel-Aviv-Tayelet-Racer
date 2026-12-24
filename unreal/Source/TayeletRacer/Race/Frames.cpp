#include "Frames.h"
#if PLATFORM_WASM
#include "HAL/PlatformTime.h"
#include "Performance/MaxTickRateHandlerModule.h"
#include <atomic>
#include <emscripten.h>
#include <emscripten/threading.h>

namespace Race
{
    static std::atomic<int32> Frame{0};   // counted up by the page at every screen frame that is ours

    /** The page's animation frames, thinned out to the limit. The engine presents from them too, so a picture is up for the same number of screen frames each time. */
    static void Hook()
    {
        MAIN_THREAD_EM_ASM({
            // No comma outside round brackets in here: it would split this macro.
            var pace = globalThis.tayeletPace = {};
            var at = Number($0) >> 2;
            var ask = globalThis.requestAnimationFrame.bind(globalThis);
            var drop = globalThis.cancelAnimationFrame.bind(globalThis);
            var jobs = new Map();
            var id = 1000000000;
            var last = -1000;
            var before = 0;
            var due = 0;
            var period = 1000 / 60;
            pace.limit = 0;
            globalThis.requestAnimationFrame = function (f) { jobs.set(++id, f); return id; };
            globalThis.cancelAnimationFrame = function (n) { if (!jobs.delete(n)) drop(n); };
            var step = function (t) {
                ask(step);
                // How long this screen shows one frame. A late one hardly counts, a faster screen shows at once.
                var d = t - before;
                before = t;
                if (d > 2 && d < 50) period += (d - period) * (d < period * 1.5 ? 0.1 : 0.01);
                var want = pace.limit > 0 ? 1000 / pace.limit : 0;
                // Every second, third or fourth frame where that comes near the limit (120, 144, 240). On a 75 Hz screen it would halve the
                // rate, so there the odd frame is left out instead.
                var even = Math.ceil(want * 0.95 / period) * period <= want * 1.34;
                if (even ? t - last < want * 0.95 : t < due - period / 2) return;
                due = Math.max(due + want, t - period / 2);
                last = t;
                Atomics.add(HEAP32, at, 1);
                Atomics.notify(HEAP32, at);
                var now = jobs;
                jobs = new Map();
                now.forEach(function (f) { try { f(t); } catch (e) { reportError(e); } });
            };
            ask(step);
        }, &Frame);
    }
    struct FFrames final : IMaxTickRateHandlerModule
    {
        float Limit = 0; int32 Seen = 0;
        virtual bool HandleMaxTickRate(const float Rate) override
        {
            if (Rate != Limit) { Limit = Rate; MAIN_THREAD_ASYNC_EM_ASM({ globalThis.tayeletPace.limit = $0; }, double(Rate)); }
            if (Rate <= 0) return false;
            // Asleep until the page counts the next frame, or not at all when it already has. A page nobody sees gets no frames, so the wait ends by itself.
            const double Until = FPlatformTime::Seconds() + 2. / Rate; double Left;
            while (Frame.load() == Seen && (Left = Until - FPlatformTime::Seconds()) > 0) emscripten_futex_wait(&Frame, uint32(Seen), Left * 1000.);
            Seen = Frame.load(); return true;
        }
        virtual void SetEnabled(bool) override {} virtual bool GetEnabled() override { return true; } virtual bool GetAvailable() override { return true; }
        virtual void SetFlags(uint32) override {} virtual uint32 GetFlags() override { return 0; } virtual void Initialize() override {}
    };
    void KeepFrames()
    {
        static FFrames* Own = nullptr; if (Own) return;
        Own = new FFrames; Hook(); IModularFeatures::Get().RegisterModularFeature(IMaxTickRateHandlerModule::GetModularFeatureName(), Own);
    }
}
#else
void Race::KeepFrames() {}
#endif
