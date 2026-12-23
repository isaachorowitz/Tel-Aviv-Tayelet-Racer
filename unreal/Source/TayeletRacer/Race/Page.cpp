#include "Page.h"
#if PLATFORM_WASM
#include <emscripten.h>
#include <emscripten/threading.h>

namespace Race::Page
{
    int32 Beat(const FString& Json)
    {
        // ?nocount=1 in the address is for tests.
        return MAIN_THREAD_EM_ASM_INT({
            // No comma outside brackets in here: it would split this macro.
            var body = UTF8ToString($0);
            var rest = (globalThis.tayeletRest || 0) - Date.now();
            // A busy counter asks to be told less often; a stopped one (an hour) is not told anything.
            var quiet = rest > 600000 || (rest > 0 && body.indexOf("\"e\":\"\"") > 0);
            if (location.hostname === "tayelet.ziplyne.agency" && !/[?&]nocount=1/.test(location.search) && !quiet)
                fetch("/api/beat", { method: "POST", headers: { "Content-Type": "application/json" }, body: body })
                    .then(function (r) { return r.ok ? r.json() : { now: 0, next: 120 }; })
                    .then(function (j) { globalThis.tayeletNow = j.now | 0; globalThis.tayeletRest = Date.now() + Math.max(0, (j.next | 0) - 5) * 1000; }, function () { globalThis.tayeletNow = 0; });
            return globalThis.tayeletNow | 0;
        }, TCHAR_TO_UTF8(*Json));
    }
    void Keep(const FString& Name, const TArray64<uint8>& Png)
    {
        MAIN_THREAD_EM_ASM({
            var at = Number($0);
            var link = document.createElement("a");
            link.href = URL.createObjectURL(new Blob([HEAPU8.slice(at, at + Number($1))], { type: "image/png" }));
            link.download = UTF8ToString($2);
            document.body.appendChild(link); link.click(); link.remove();
            setTimeout(function () { URL.revokeObjectURL(link.href); }, 60000);
        }, Png.GetData(), double(Png.Num()), TCHAR_TO_UTF8(*Name));
    }
}
#endif
