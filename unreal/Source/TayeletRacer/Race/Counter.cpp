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
    static FString Url, Id, Pending, Label, Total;
    static int32 Misses = 0;
    static float Wait = 0, Since = 0;
    static bool bBusy = false;
    static constexpr float Usual = 60, Least = 30, Most = 3600, Gap = 5;
    void Start(bool bOn, const FString& To)
    {
        Url.Reset(); Label.Reset(); Total.Reset(); Misses = 0;
        if (!bOn) return;
        Url = To; Pending = TEXT("open"); Wait = 0; Since = Gap;
#if !PLATFORM_WASM
        Label = TEXT("Counting players...");
#endif
        const FString File = FPaths::ProjectSavedDir() / TEXT("player.txt"); FFileHelper::LoadFileToString(Id, *File); Id.TrimStartAndEndInline();
        FGuid Old; if (!FGuid::ParseExact(Id, EGuidFormats::DigitsLower, Old)) { Id = FGuid::NewGuid().ToString(EGuidFormats::DigitsLower); FFileHelper::SaveStringToFile(Id, *File); }
    }
#if !PLATFORM_WASM
    static void Failed()
    {
        Label = Total.IsEmpty() ? FString(TEXT("Player count unavailable")) : Total + TEXT("  |  Last known");
        Misses = FMath::Min(Misses + 1, 6);
        Wait = FMath::Min(Usual * float(1 << Misses), Most);
    }
    static bool Count(const TSharedPtr<FJsonObject>& J, const TCHAR* Name, int32& Value)
    {
        double N;
        if (!J->TryGetNumberField(Name, N) || !FMath::IsFinite(N) || N < 0 || N > MAX_int32 || N != int32(N)) return false;
        Value = int32(N);
        return true;
    }
    static void Answer(FHttpRequestPtr, FHttpResponsePtr R, bool bOk)
    {
        bBusy = false;
        TSharedPtr<FJsonObject> J;
        int32 Players, Online;
        bool bCapped;
        if (!bOk || !R || R->GetResponseCode() != 200 ||
            !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(R->GetContentAsString()), J) || !J)
        {
            Failed(); return;
        }
        double Next = Usual;
        J->TryGetNumberField(TEXT("next"), Next);
        if (!Count(J, TEXT("players"), Players) || !Count(J, TEXT("now"), Online) || !J->TryGetBoolField(TEXT("capped"), bCapped))
        {
            Failed(); Wait = FMath::Max(Wait, FMath::Clamp(float(Next), Least, Most)); return;
        }
        Total = FText::AsNumber(Players).ToString() + (bCapped ? TEXT("+") : TEXT("")) +
            (Players == 1 ? TEXT(" player all time") : TEXT(" players all time"));
        Label = Total + TEXT("  |  ") + FText::AsNumber(Online).ToString() + TEXT(" online");
        Misses = 0; Wait = FMath::Clamp(float(Next), Least, Most);
    }
#endif
    void Step(float Dt, const TCHAR* State)
    {
        if (Url.IsEmpty()) return; Dt = FMath::Min(Dt, 1.f); Wait -= Dt; Since += Dt;
        if (bBusy || Since < Gap || (Wait > 0 && (Pending.IsEmpty() || Misses))) return;
        const FString Body = FString::Printf(TEXT("{\"id\":\"%s\",\"os\":\"%s\",\"s\":\"%s\",\"e\":\"%s\"}"), *Id, PLATFORM_WASM ? TEXT("web") : TEXT("mac"), State, *Pending);
#if PLATFORM_WASM
        Page::Beat(Body); Pending.Reset(); Since = 0; Wait = Usual;
#else
        auto Q = FHttpModule::Get().CreateRequest(); Q->SetURL(Url); Q->SetVerb(TEXT("POST")); Q->SetHeader(TEXT("Content-Type"), TEXT("application/json")); Q->SetTimeout(10);
        Q->SetContentAsString(Body);
        Q->OnProcessRequestComplete().BindStatic(&Answer); Pending.Reset(); Since = 0; bBusy = true; Wait = Usual;
        if (!Q->ProcessRequest() && bBusy) { bBusy = false; Failed(); }
#endif
    }
    void Event(const TCHAR* What) { if (!Url.IsEmpty()) Pending = What; }
    const FString& Audience() { return Label; }
}
