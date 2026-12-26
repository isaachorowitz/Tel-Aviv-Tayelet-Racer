#pragma once
#include "Course.h"
#include "Cabinet.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

namespace Race
{
    inline bool Quiet(const FCourse& C, float Along)
    {
        return C.Id == TEXT("jerusalem") && Along >= 780.f && Along <= 970.f;
    }
    struct FDriverBonus
    {
        float LastAlong=0, Draft=0, Cooldown=0, Air=0, High=0;
        bool bJump=false, bTrick=false, bLane=false;
        bool bPad[2]{};   // came to this ramp from its low end
        float LineTime=0;
        int32 Traffic=0;
        uint32 Passed=0;
        float Gaps[8]{};
        void Recover()
        {
            // Keep earned progress and cooldowns, discard the interrupted maneuver.
            bLane = bJump = bTrick = bPad[0] = bPad[1] = false;
            Air = High = LineTime = Draft = LastAlong = 0;
            for (float& Gap : Gaps) Gap = 0;
        }
    };
    struct FBypass
    {
        float Start=0, End=0, Center=0, Wide=1.53f;
        static FBypass For(const FCourse& C)
        {
            if (C.Id==TEXT("jerusalem")) return {354,451,-2.95f,2.15f};   // as far as the barrier: no kart fits between the two
            if (C.Id==TEXT("rothschild")) return {320,450,4};
            if (C.Id==TEXT("intercity")) return {720,960,-4.5f};
            return {};
        }
        bool Inside(float S,float Side) const { return Start>0 && S>Start && S<End && FMath::Abs(Side-Center)<Wide; }
        float Height(float S) const
        {
            const float D=FMath::Min(S-Start,End-S);
            return FMath::SmoothStep(0.f,16.f,D)*1.25f;
        }
    };
    /** The two jump ramps of a course, from barrier to barrier. The wheels and the picture use the same height. */
    struct FRamp
    {
        static constexpr float Long=4.5f, High=.48f;
        static float Height(float FromLip)
        {
            const float T=1.f+FromLip/Long; constexpr float Ease=.35f;
            if (T<=0 || T>1) return 0;
            return High*(T<Ease ? T*T/(2*Ease) : T-Ease*.5f)/(1-Ease*.5f);
        }
        /** Where the lip stands: near the usual place, on the straightest road there, clear of the coolers and the raised lane. */
        static float Find(const FCourse& C, int32 I)
        {
            if (I==0 && C.Id==TEXT("jerusalem")) return 312.f;
            const float Base=C.Length*(I==0 ? .22f : .73f); const auto Lane=FBypass::For(C);
            float Best=Base, Least=1e9f;
            for (float Off=-150;Off<=150;Off+=2)
            {
                const float A=Base+Off; if (A<60 || A>C.Length-130) continue;
                float Cost=FMath::Abs(Off)*.04f;
                for (float S=A-10;S<A+28;S+=2)
                    Cost+=FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(float(FVector::DotProduct(C.At(S).Dir.GetSafeNormal2D(),C.At(S+2).Dir.GetSafeNormal2D())),-1.f,1.f)));
                if (Lane.Start>0 && A+35>Lane.Start && A-Long-10<Lane.End) Cost+=1000;
                if (Quiet(C,A-10) || Quiet(C,A+30)) Cost+=1000;
                for (float Row=130;Row<C.Length;Row+=165) for (float At : {Row,Row+20})
                    Cost+=At>A-Long-16 && At<A+2 ? 60 : At>=A+2 && At<A+24 ? 8 : 0;
                for (int32 J=0;J<8;++J) { const float P=C.Length*(.128f+.104f*J); if (P>A-Long-2 && P<A+2) Cost+=60; }
                if (Cost<Least) { Least=Cost; Best=A; }
            }
            return Best;
        }
    };
    struct FTracePoint { float Time=0, Along=0, Side=0; };
    struct FFestival
    {
        FDriverBonus Drivers[8];
        int32 Round=-1, Points[Cabinet::Count]{}, Feats=0;
        int32 Tracks[4]{};
        float ReadyAt=-1, ReplayTime=-1, Visible=0;
        bool bHeld=false, bSign=false;
        TArray<FTracePoint> Line, Target;
        int32 GhostRacer=0;
        FString Status;
        void Reset()
        {
            for (auto& S : Drivers) S={};
            Feats=0; ReadyAt=ReplayTime=-1; Visible=0; bHeld=bSign=false;
            Line.Reset(); Target.Reset(); Status.Reset();
        }
        static float Prop(const FCourse& C, int32 I) { return C.Length*(.128f+.104f*I); }
        static float Lane(const FCourse& C, int32 I) { return (I%2?-1:1)*C.At(Prop(C,I)).Half*.67f; }
        static FString GhostPath(int32 Course, bool bItems)
        {
            return FPaths::ProjectSavedDir()/FString::Printf(TEXT("personal-%d-%d.run"),Course,int32(bItems));
        }
        static void SaveRun(const TArray<FTracePoint>& Points,int32 Course,bool bItems,int32 Racer)
        {
            FString Out=FString::FromInt(Racer);
            for (const auto& P: Points) Out+=FString::Printf(TEXT("\n%.3f %.2f %.2f"),P.Time,P.Along,P.Side);
            FFileHelper::SaveStringToFile(Out,*GhostPath(Course,bItems));
        }
        void LoadRun(int32 Course,bool bItems,float Length)
        {
            FString Data;
            if (!FFileHelper::LoadFileToString(Data,*GhostPath(Course,bItems)) || Data.Len()>65536) return;
            TArray<FString> V; Data.ParseIntoArrayWS(V);
            if (V.Num()<7 || V.Num()%3!=1 || V.Num()>1537) return;
            GhostRacer=FMath::Clamp(FCString::Atoi(*V[0]),0,int32(Cabinet::Count)-1);
            for (int32 I=1;I<V.Num();I+=3)
            {
                const FTracePoint P{FCString::Atof(*V[I]),FCString::Atof(*V[I+1]),FCString::Atof(*V[I+2])};
                if (!(P.Time>=0 && P.Time<=600 && P.Along>=0 && P.Along<=Length && FMath::Abs(P.Side)<100)
                    || (Target.Num() && P.Time<=Target.Last().Time)) { Target.Reset(); return; }
                Target.Add(P);
            }
        }
    };
}
