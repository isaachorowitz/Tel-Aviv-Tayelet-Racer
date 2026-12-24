#pragma once
#include "CoreMinimal.h"

/** What lies along the course between the coolers: runs of loose chickpeas and the beach showers. Worked out from the course and the race seed alone, so it is the same in every player's game. */
namespace Race
{
    struct FCourse;
    struct FBean { float Along, Side; FVector P; bool bGold = false; float Back = 0; };
    /** Up to eight chickpeas in a row. One message can then say which of them somebody took. */
    struct FRun { float From, To; int32 First, Num; };
    struct FShower { float Along, Side, Sign; FVector P; };
    struct FField
    {
        TArray<FBean> Beans; TArray<FRun> Runs; TArray<FShower> Showers;
        void Lay(const FCourse& C, int32 Seed);
        void Step(float Dt) { for (auto& B : Beans) B.Back = FMath::Max(0.f, B.Back - Dt); }
    };
}
