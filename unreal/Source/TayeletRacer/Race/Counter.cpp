#include "Counter.h"
#include "Page.h"
#include "Dom/JsonObject.h"
#include "HttpModule.h"
#include "Interfaces/IHttpRequest.h"
#include "Interfaces/IHttpResponse.h"
#include "Misc/FileHelper.h"
#include "Misc/Guid.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace Race::Counter
{
    static FString Url, Id, Pending; static int32 Playing = 0, Misses = 0; static float Wait = 0, Since = 0; static bool bBusy = false;
    static constexpr float Usual = 60, Least = 30, Most = 3600, Gap = 5;
    void Start(bool bOn, const FString& To)
    {
        Url.Reset(); if (!bOn) return; Url = To; Pending = TEXT("open"); Wait = 0; Since = Gap;
        const FString File = FPaths::ProjectSavedDir() / TEXT("player.txt"); FFileHelper::LoadFileToString(Id, *File); Id.TrimStartAndEndInline();
        FGuid Old; if (!FGuid::ParseExact(Id, EGuidFormats::DigitsLower, Old)) { Id = FGuid::NewGuid().ToString(EGuidFormats::DigitsLower); FFileHelper::SaveStringToFile(Id, *File); }
    }
    static void Answer(FHttpRequestPtr, FHttpResponsePtr R, bool bOk)
    {
        bBusy = false; TSharedPtr<FJsonObject> J; double Next = Usual, N = 0;
        if (bOk && R && R->GetResponseCode() == 200 && FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(R->GetContentAsString()), J) && J) { J->TryGetNumberField(TEXT("next"), Next); J->TryGetNumberField(TEXT("now"), N); Playing = FMath::Clamp(int32(N), 0, 9999999); Misses = 0; Wait = FMath::Clamp(float(Next), Least, Most); }
        // Offline or refused: ask less and less often, and never let the game notice.
        else { Playing = 0; Misses = FMath::Min(Misses + 1, 6); Wait = FMath::Min(Usual * float(1 << Misses), Most); }
    }
    void Step(float Dt, const TCHAR* State)
    {
        if (Url.IsEmpty()) return; Dt = FMath::Min(Dt, 1.f); Wait -= Dt; Since += Dt;
        if (bBusy || Since < Gap || (Wait > 0 && (Pending.IsEmpty() || Misses))) return;
        const FString Body = FString::Printf(TEXT("{\"id\":\"%s\",\"os\":\"%s\",\"s\":\"%s\",\"e\":\"%s\"}"), *Id, PLATFORM_WASM ? TEXT("web") : TEXT("mac"), State, *Pending);
#if PLATFORM_WASM
        Playing = FMath::Clamp(Page::Beat(Body), 0, 9999999); Pending.Reset(); Since = 0; Wait = Usual;
#else
        auto Q = FHttpModule::Get().CreateRequest(); Q->SetURL(Url); Q->SetVerb(TEXT("POST")); Q->SetHeader(TEXT("Content-Type"), TEXT("application/json")); Q->SetTimeout(10);
        Q->SetContentAsString(Body);
        Q->OnProcessRequestComplete().BindStatic(&Answer); Pending.Reset(); Since = 0; bBusy = true; Wait = Usual; if (!Q->ProcessRequest()) { bBusy = false; ++Misses; }
#endif
    }
    void Event(const TCHAR* What) { if (!Url.IsEmpty()) Pending = What; }
    int32 Now() { return Playing; }
}
