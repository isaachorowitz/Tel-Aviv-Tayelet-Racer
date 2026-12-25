#include "RaceMode.h"
#include "Page.h"
#include "HAL/PlatformApplicationMisc.h"
#include "HttpModule.h"
#include "Interfaces/IHttpRequest.h"
#include "Interfaces/IHttpResponse.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#if PLATFORM_WASM
#include <emscripten.h>
#include <emscripten/threading.h>
#endif

using namespace Race;
using FClubReply=TSharedPtr<FJsonObject>;
static FClubReply DecodeClub(const FString& Data)
{
    FClubReply Out;
    if (Data.Len()<65536 && FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Data),Out)) return Out;
    return nullptr;
}
static bool ClubHex(const FString& S,int32 N)
{
    if (S.Len()!=N) return false;
    for (TCHAR Ch:S) if (!FChar::IsHexDigit(Ch)) return false;
    return true;
}
namespace Race::Page
{
#if PLATFORM_WASM
    static TMap<int32,TFunction<void(FClubReply)>> Pending;
    static int32 Sequence=0;
    void ClubStep()
    {
        if (Pending.IsEmpty() || GFrameCounter%6) return;
        TArray<ANSICHAR> Buffer; Buffer.SetNumUninitialized(65536);
        const int32 Id=MAIN_THREAD_EM_ASM_INT({
            var a=globalThis.trResponses;
            if (!a || !a.length) return 0;
            var r=a.shift();
            stringToUTF8(r.body,Number($0),65536); return r.id;
        },Buffer.GetData());
        TFunction<void(FClubReply)> Done;
        if (Id && Pending.RemoveAndCopyValue(Id,Done)) Done(DecodeClub(UTF8_TO_TCHAR(Buffer.GetData())));
    }
    FString ClubValue(const FString& Name)
    {
        ANSICHAR Buffer[256]={};
        MAIN_THREAD_EM_ASM({
            try {
                var k=UTF8ToString($0);
                var v=k==="token"?localStorage.getItem("tayelet.club.token"):new URLSearchParams(location.search).get(k);
                if (v && v.length<240) stringToUTF8(v,Number($1),256);
            } catch(e){}
        },TCHAR_TO_UTF8(*Name),Buffer);
        return UTF8_TO_TCHAR(Buffer);
    }
#else
    FString ClubValue(const FString&) { return {}; }
    void ClubStep() {}
#endif
    void ClubRequest(const FString& Path,const FString& Token,const FString& Body,TFunction<void(FClubReply)> Done)
    {
        const FString Url=TEXT("/api/club/")+Path;
#if PLATFORM_WASM
        if (Pending.Num()>=4) { Done(nullptr); return; }
        const int32 Id=++Sequence; Pending.Add(Id,MoveTemp(Done));
        MAIN_THREAD_EM_ASM({
            var id=$0;
            var body=UTF8ToString($1);
            var token=UTF8ToString($2);
            var headers={"Content-Type":"application/json"};
            if (token) headers.Authorization="Bearer "+token;
            var reply=function(data){ (globalThis.trResponses=globalThis.trResponses||[]).push({id:id,body:data}); };
            var ctl=new AbortController();
            var timer=setTimeout(function(){ctl.abort();},12000);
            fetch(UTF8ToString($3),{method:body?"POST":"GET",body:body||undefined,headers:headers,signal:ctl.signal,redirect:"error"})
              .then(function(r){return r.ok?r.text():"";}).then(reply,function(){reply("");}).finally(function(){clearTimeout(timer);});
        },Id,TCHAR_TO_UTF8(*Body),TCHAR_TO_UTF8(*Token),TCHAR_TO_UTF8(*Url));
#else
        auto Req=FHttpModule::Get().CreateRequest();
        Req->SetURL(Home()+Url); Req->SetTimeout(12);
        Req->SetVerb(Body.IsEmpty()?TEXT("GET"):TEXT("POST"));
        Req->SetHeader(TEXT("Content-Type"),TEXT("application/json"));
        if (!Token.IsEmpty()) Req->SetHeader(TEXT("Authorization"),TEXT("Bearer ")+Token);
        if (!Body.IsEmpty()) Req->SetContentAsString(Body);
        Req->OnProcessRequestComplete().BindLambda([Done](FHttpRequestPtr,FHttpResponsePtr Res,bool Ok) {
            Done(Ok && Res && Res->GetResponseCode()==200 ? DecodeClub(Res->GetContentAsString()) : nullptr);
        });
        if (!Req->ProcessRequest()) { Req->OnProcessRequestComplete().Unbind(); Done(nullptr); }
#endif
    }
}
void ARaceMode::InitClub()
{
    const FString Token=Page::ClubValue(TEXT("token"));
    if (ClubHex(Token,64)) ClubToken=Token;
    const FString Id=Page::ClubValue(TEXT("challenge")), Office=Page::ClubValue(TEXT("office")), Track=Page::ClubValue(TEXT("course"));
    if (Track.Len()==1 && Track.IsNumeric() && Courses.IsValidIndex(FCString::Atoi(*Track))) {
        Setup.Course=FCString::Atoi(*Track); Setup.bBalagan=Page::ClubValue(TEXT("items"))!=TEXT("0");
        if (ClubHex(Office,16)) { ClubOffice=Office; ClubCourse=Setup.Course; bClubItems=Setup.bBalagan; }
        Preview(Setup);
    }
    if (ClubHex(Id,16)) LoadChallenge(Id);
    if (!ClubToken.IsEmpty()) Page::ClubRequest(TEXT("me"),ClubToken,{},[Weak=TWeakObjectPtr<ARaceMode>(this)](FClubReply J) {
        if (auto* M=Weak.Get(); M && J && J->TryGetNumberField(TEXT("xp"),M->ClubXP))
            M->Passport.RestoreClub(M->ClubXP);
    });
}
void ARaceMode::LinkClub()
{
#if PLATFORM_WASM
    MAIN_THREAD_EM_ASM({window.open("/club/#profile","_blank","noopener");});
    ClubStatus=TEXT("Return here and reload after linking your profile.");
#else
    if (bClubBusy) return;
    FString Code; FPlatformApplicationMisc::ClipboardPaste(Code); Code.TrimStartAndEndInline(); Code.ToLowerInline();
    if (!ClubHex(Code,16)) { ClubStatus=TEXT("Copy your device code, then choose Link device."); return; }
    bClubBusy=true; ClubStatus=TEXT("Connecting to Race Club...");
    Page::ClubRequest(TEXT("claim"),{},TEXT("{\"code\":\"")+Code+TEXT("\"}"),[Weak=TWeakObjectPtr<ARaceMode>(this)](FClubReply J){
        auto* M=Weak.Get(); if (!M) return;
        M->bClubBusy=false; FString Token;
        if (J && J->TryGetStringField(TEXT("token"),Token) && ClubHex(Token,64)) {
            M->ClubToken=Token; M->ClubStatus=TEXT("Linked for this session. Solo times will be public.");
            M->InitClub();
        } else M->ClubStatus=TEXT("Couldn't link. Copy a fresh code from Race Club.");
    });
#endif
}
void ARaceMode::OpenChallenge()
{
#if PLATFORM_WASM
    MAIN_THREAD_EM_ASM({
        var v=window.prompt("Paste a Beat My Time link");
        if (v) {try {
            var id=new URL(v).searchParams.get("challenge");
            if (id && /^[a-f0-9]{16}$/.test(id)) location.assign("/play/?challenge="+id);
        } catch(e){}}
    });
#else
    FString Link,Id; FPlatformApplicationMisc::ClipboardPaste(Link);
    if (!Link.Split(TEXT("?challenge="),nullptr,&Id) || !ClubHex(Id.TrimStartAndEnd(),16)) {
        ClubStatus=TEXT("Copy a Beat My Time link first."); return;
    }
    LoadChallenge(Id.TrimStartAndEnd());
#endif
}
void ARaceMode::LoadChallenge(const FString& Id)
{
    if (bClubBusy || !ClubHex(Id,16)) return;
    ClubStatus=TEXT("Loading challenge..."); bClubBusy=true;
    Page::ClubRequest(TEXT("challenge/")+Id,{},{},[Id,Weak=TWeakObjectPtr<ARaceMode>(this)](FClubReply J) {
        auto* M=Weak.Get(); if (!M) return;
        M->bClubBusy=false; M->ClubStatus=TEXT("Challenge unavailable. You can still race solo.");
        int32 CourseIndex=-1,Rider=-1; bool Items=false;
        const TArray<TSharedPtr<FJsonValue>>* Samples=nullptr;
        if (!J || M->Phase!=EPhase::Menu || M->Net->Online() || !J->TryGetNumberField(TEXT("course"),CourseIndex)
            || !M->Courses.IsValidIndex(CourseIndex) || !J->TryGetNumberField(TEXT("racer"),Rider) || Rider<0 || Rider>=Racers().Num()
            || !J->TryGetBoolField(TEXT("items"),Items) || !J->TryGetArrayField(TEXT("ghost"),Samples) || Samples->Num()>512) return;
        TArray<FTracePoint> Line;
        for (const auto& V:*Samples) {
            const TArray<TSharedPtr<FJsonValue>>* Row=nullptr;
            if (!V->TryGetArray(Row) || Row->Num()!=3) return;
            const FTracePoint Point{float((*Row)[0]->AsNumber()/1000.),float((*Row)[1]->AsNumber()),float((*Row)[2]->AsNumber())};
            if (Point.Along<0 || Point.Along>M->Courses[CourseIndex].Length || FMath::Abs(Point.Side)>100 || (Line.Num() && Point.Time<=Line.Last().Time)) return;
            Line.Add(Point);
        }
        M->ClubLine=MoveTemp(Line); M->ClubChallenge=Id; M->ClubOffice.Reset();
        M->ClubRacer=Rider; M->Setup.Course=M->ClubCourse=CourseIndex; M->Setup.bBalagan=M->bClubItems=Items;
        M->ClubStatus=TEXT("Challenge loaded. Choose Race Solo."); M->Preview(M->Setup);
    });
}
void ARaceMode::ClubStart()
{
    if (ClubToken.IsEmpty() || !bRecordEligible || Net->Online() || FCString::Stristr(FCommandLine::Get(),TEXT("RaceFrom="))) return;
    ClubRun=FGuid::NewGuid().ToString(EGuidFormats::DigitsLower);
    FString Body=FString::Printf(TEXT("{\"run\":\"%s\",\"course\":%d,\"racer\":%d,\"items\":%s"),*ClubRun,Setup.Course,Setup.Racer,Setup.bBalagan?TEXT("true"):TEXT("false"));
    if (ClubCourse==Setup.Course && bClubItems==Setup.bBalagan) {
        if (!ClubOffice.IsEmpty()) Body+=TEXT(",\"office\":\"")+ClubOffice+TEXT("\"");
        if (!ClubChallenge.IsEmpty()) Body+=TEXT(",\"challenge\":\"")+ClubChallenge+TEXT("\"");
    }
    ClubStatus=TEXT("Connecting...");
    Page::ClubRequest(TEXT("start"),ClubToken,Body+TEXT("}"),[Weak=TWeakObjectPtr<ARaceMode>(this),Run=ClubRun](FClubReply J) {
        if (auto* M=Weak.Get(); M && M->ClubRun==Run) {
            M->bClubStarted=J.IsValid(); M->ClubStatus=J?TEXT("Race Club"):TEXT("Club unavailable. Local result only.");
        }
    });
}
void ARaceMode::ClubFinish(AKart& K)
{
    if (!bClubStarted || ClubRun.IsEmpty()) return;
    bClubStarted=false; ClubStatus=TEXT("Saving time...");
    const int32 Ms=FMath::RoundToInt(K.Finish*1000);
    FString Body=FString::Printf(TEXT("{\"run\":\"%s\",\"course\":%d,\"racer\":%d,\"items\":%s,\"ms\":%d,\"place\":%d,\"visibleMs\":%d,\"ghost\":["),
        *ClubRun,Setup.Course,Setup.Racer,Setup.bBalagan?TEXT("true"):TEXT("false"),Ms,K.Rank,FMath::Clamp(FMath::RoundToInt(Tourney.Visible*1000),0,Ms));
    int32 Last=-1;
    for (const auto& P:Tourney.Line) {
        const int32 T=FMath::RoundToInt(P.Time*1000);
        if (T<=Last || T>Ms) continue;
        Body+=FString::Printf(TEXT("%s[%d,%.2f,%.2f]"),Last<0?TEXT(""):TEXT(","),T,P.Along,P.Side); Last=T;
    }
    Page::ClubRequest(TEXT("finish"),ClubToken,Body+TEXT("]}"),[Weak=TWeakObjectPtr<ARaceMode>(this),Run=ClubRun](FClubReply J) {
        if (auto* M=Weak.Get(); M && M->ClubRun==Run) {
            FString Share;
            M->ClubStatus=TEXT("Local result only");
            if (J && J->TryGetStringField(TEXT("challenge"),Share) && ClubHex(Share,16)) {
                M->ClubShare=Page::Home()+TEXT("/club/?challenge=")+Share;
                if (J->TryGetNumberField(TEXT("xp"),M->ClubXP)) M->Passport.RestoreClub(M->ClubXP);
                M->ClubStatus=TEXT("Time saved to Race Club");
            }
        }
    });
}
void ARaceMode::ShareTime()
{
    if (!Player()) return;
    const FString Text=FString::Printf(TEXT("I raced %s in %.2f seconds. "),*Course().Title,Player()->Finish);
    Page::Share(Text,ClubShare.IsEmpty()?Text+Page::Home()+FString::Printf(TEXT("/play/?course=%d&items=%d"),Setup.Course,int32(Setup.bBalagan)):ClubShare);
    ClubStatus=TEXT("Copied to clipboard");
}
