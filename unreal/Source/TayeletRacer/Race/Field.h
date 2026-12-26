#pragma once
#include "CoreMinimal.h"

/** What lies along the course between the coolers: runs of loose chickpeas and the beach showers. Worked out from the course and the race seed alone, so it is the same in every player's game. */
namespace Race
{
    struct FCourse;
    // Neighboring coolers overlap at the edge of the player's reach. One pass
    // can span several frames, so remember the row until the kart leaves it.
    struct FCoolerPass
    {
        float Taken = -1;
        template<class Rows, class Distance>
        int32 Pick(const Rows& Boxes, float Along, double Reach, Distance DistanceSquared)
        {
            if (FMath::Abs(Along - Taken) > 10) Taken = -1;
            int32 Best = -1;
            double Near = Reach * Reach;
            for (int32 J = 0; J < Boxes.Num(); ++J)
            {
                const auto& B = Boxes[J];
                if (B.Back > 0 || B.Along == Taken || FMath::Abs(Along - B.Along) > 10) continue;
                const double D = DistanceSquared(B.P);
                if (D < Near || (D == Near && Best < 0)) { Near = D; Best = J; }
            }
            if (Best >= 0) Taken = Boxes[Best].Along;
            return Best;
        }
    };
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
