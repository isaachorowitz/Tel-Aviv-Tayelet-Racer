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

#include "HAL/PlatformApplicationMisc.h"
#if PLATFORM_MAC
#include "Mac/CocoaThread.h"
#include <Carbon/Carbon.h>
#endif
#include "Dom/JsonObject.h"
#include "HttpModule.h"
#include "Interfaces/IHttpRequest.h"
#include "Interfaces/IHttpResponse.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace Race::Page
{
    static const TCHAR* Site = TEXT("https://tayelet.ziplyne.agency");
#if PLATFORM_WASM
    static TFunction<void(int32)> Waiting;
    FString RoomAsked()
    {
        const int32 N = MAIN_THREAD_EM_ASM_INT({ var m = /[?&]room=([0-9]{5})(&|$)/.exec(location.search); return m ? Number(m[1]) : /[?&]room=new(&|$)/.test(location.search) ? 1 : 0; });
        return N == 1 ? FString(TEXT("create")) : N ? FString::FromInt(N) : FString();
    }
    FString Home()
    {
        const int32 Port = MAIN_THREAD_EM_ASM_INT({ return location.hostname === "localhost" || location.hostname === "127.0.0.1" ? Number(location.port) || 80 : 0; });
        return Port ? FString::Printf(TEXT("http://localhost:%d"), Port) : FString(Site);
    }
    bool Azerty()
    {
        // The browser answers a moment after it is asked. Until then, and in a browser that does not tell, the answer is no.
        static bool bAsked = false, bIs = false; static int32 Look = 0; if (bIs || (bAsked && ++Look % 30)) return bIs;
        bAsked = true; return bIs = MAIN_THREAD_EM_ASM_INT({
            if (globalThis.tayeletAzerty === undefined) {
                globalThis.tayeletAzerty = 0;
                globalThis.tayeletKeys = new Map();
                if (navigator.keyboard && navigator.keyboard.getLayoutMap) navigator.keyboard.getLayoutMap().then(function (m) { globalThis.tayeletKeys = m; globalThis.tayeletAzerty = m.get("KeyW") === "z" ? 1 : 0; }).catch(function () {});
                // The row of digits counts as digits on every keyboard, also where it types something else without Shift.
                var old = Object.getOwnPropertyDescriptor(KeyboardEvent.prototype, "keyCode");
                // The letters count by their place, so that the keys to drive with sit together on every keyboard, whatever language it is set to.
                // Not with Ctrl or Command, where the letter itself is meant, and a key comes up as whatever it went down as.
                var held = new Map();
                var marks = new Map([["Semicolon", 186], ["Comma", 188], ["Period", 190], ["Slash", 191], ["BracketLeft", 219], ["BracketRight", 221], ["Quote", 222]]);
                Object.defineProperty(KeyboardEvent.prototype, "keyCode", { configurable: true, enumerable: true, get: function () {
                    var m = /^Digit([0-9])$/.exec(this.code); if (m) return 48 + Number(m[1]);
                    var is = old.get.call(this); if (is === 229 || (this.type !== "keydown" && this.type !== "keyup")) return is;
                    if (this.type === "keyup" && held.has(this.code)) return held.get(this.code);
                    var k = /^Key([A-Z])$/.exec(this.code); var letter = is > 64 && is < 91;
                    if (!this.ctrlKey && !this.metaKey) is = k ? k[1].charCodeAt(0) : letter && marks.has(this.code) ? marks.get(this.code) : is;
                    if (this.type === "keydown") held.set(this.code, is); return is;
                } });
            }
            return globalThis.tayeletAzerty;
        }) != 0;
    }
    TCHAR Key(TCHAR Letter)
    {
        // Asked again now and then, because the browser answers late. A key that types nothing the typeface has keeps its American letter.
        static TMap<TCHAR, TPair<TCHAR, int32>> Known; auto& K = Known.FindOrAdd(Letter, {Letter, 0}); if (K.Value++ % 60) return K.Key; Azerty();
        const int32 N = MAIN_THREAD_EM_ASM_INT({ var c = globalThis.tayeletKeys && globalThis.tayeletKeys.get("Key" + String.fromCharCode($0)); return c && c.length === 1 ? c.toUpperCase().charCodeAt(0) : 0; }, int32(Letter));
        return K.Key = N > 0x20 && N < 0x7F ? TCHAR(N) : Letter;
    }
    void NewRoom(const FString& Url, TFunction<void(int32)> Then)
    {
        Waiting = MoveTemp(Then);
        MAIN_THREAD_EM_ASM({
            // The number tells a late answer to an earlier question apart.
            var mine = globalThis.tayeletAsk = (globalThis.tayeletAsk | 0) + 1;
            var tell = function (n) { if (mine === globalThis.tayeletAsk) globalThis.tayeletRoom = n; };
            globalThis.tayeletRoom = 0;
            fetch(UTF8ToString($0), { method: "POST", headers: { "Content-Type": "application/json" }, body: "{\"v\":1}", signal: AbortSignal.timeout(10000) })
                .then(function (r) { return r.ok ? r.json().then(function (j) { tell(Number(j.code) || -1); }) : tell(-r.status); })
                .catch(function () { tell(-1); });
        }, TCHAR_TO_UTF8(*Url));
    }
    void Step()
    {
        if (!Waiting) return; const int32 N = MAIN_THREAD_EM_ASM_INT({ return globalThis.tayeletRoom | 0; }); if (!N) return;
        auto Then = MoveTemp(Waiting); Waiting = nullptr; Then(N);
    }
    void Share(const FString&, const FString& Link)
    {
        // The click that led here lets the page write to the clipboard; where that is refused, an ordinary copy command does it.
        MAIN_THREAD_EM_ASM({
            var link = UTF8ToString($0);
            var old = function () {
                var t = document.createElement("textarea"); t.value = link; t.style.position = "fixed"; t.style.opacity = "0";
                document.body.appendChild(t); t.select(); document.execCommand("copy"); t.remove(); if (Module["canvas"]) Module["canvas"].focus();
            };
            if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(link).catch(old); else old();
        }, TCHAR_TO_UTF8(*Link));
    }
#else
    FString Home() { return Site; }
#if PLATFORM_MAC
    bool Azerty()
    {
        static const bool bIs = MainThreadReturn(^{
            TISInputSourceRef Source = TISCopyCurrentASCIICapableKeyboardLayoutInputSource(); if (!Source) return false;
            UniChar Out[4] = {}; UniCharCount Count = 0; UInt32 Dead = 0;
            if (auto Data = (CFDataRef)TISGetInputSourceProperty(Source, kTISPropertyUnicodeKeyLayoutData)) UCKeyTranslate((const UCKeyboardLayout*)CFDataGetBytePtr(Data), kVK_ANSI_W, kUCKeyActionDown, 0, LMGetKbdType(), kUCKeyTranslateNoDeadKeysMask, &Dead, 4, &Count, Out);
            CFRelease(Source); return Count > 0 && Out[0] == 'z';
        });
        return bIs;
    }
#else
    bool Azerty() { return false; }
#endif
    // Outside the browser the letters count as letters, and Z and Q stand in for W and A.
    TCHAR Key(TCHAR Letter) { return !Azerty() ? Letter : Letter == 'W' ? 'Z' : Letter == 'A' ? 'Q' : Letter; }
    void NewRoom(const FString& Url, TFunction<void(int32)> Then)
    {
        auto Q = FHttpModule::Get().CreateRequest(); Q->SetURL(Url); Q->SetVerb(TEXT("POST")); Q->SetHeader(TEXT("Content-Type"), TEXT("application/json")); Q->SetTimeout(10); Q->SetContentAsString(TEXT("{\"v\":1}"));
        Q->OnProcessRequestComplete().BindLambda([Then](FHttpRequestPtr, FHttpResponsePtr R, bool bOk)
        {
            TSharedPtr<FJsonObject> J; FString Code; if (!bOk || !R) { Then(-1); return; } if (R->GetResponseCode() / 100 != 2) { Then(-R->GetResponseCode()); return; }
            Then(FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(R->GetContentAsString()), J) && J && J->TryGetStringField(TEXT("code"), Code) && FCString::Atoi(*Code) > 0 ? FCString::Atoi(*Code) : -1);
        });
        Q->ProcessRequest();
    }
    void Step() {}
    void Share(const FString&, const FString& Link) { FPlatformApplicationMisc::ClipboardCopy(*Link); }
#endif
}
