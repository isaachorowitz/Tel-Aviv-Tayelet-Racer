#pragma once
#include "CoreMinimal.h"
#include "KartSim.h"

/** One surveyed racing course. Distances are metres along the centre line, side is positive to the right. */
namespace Race
{
    struct FSpot { FVector P, Dir, Right; float Half = 4, Line = 0, Speed = 20; };
    struct FCourse
    {
        FString Id, Title;
        TArray<FVector> C; TArray<float> Half, Line, Speed, S, Road;
        TArray<TPair<float, FString>> Places;
        float Length = 0;
        FSpot At(float Along) const;
        /** Nearest distance along the course. Search starts near Hint so parallel stretches never get confused. */
        float Along(const FVector& P, float Hint, float Window, float& Side) const;
        FString Place(float Along) const;
        /** True where the surface is asphalt, false on the promenade paving. */
        bool Street(float Along) const { return Road.IsValidIndex(0) && Road[FMath::Clamp(int32(Along / FMath::Max(Length, 1.f) * (Road.Num() - 1)), 0, Road.Num() - 1)] > .5f; }
    };
    struct FSurfaceMap
    {
        int32 W = 0, H = 0; float X0 = 0, Y0 = 0, Cell = .5f; TArray<uint8> Data;
        ESurface At(double X, double Y) const;
    };
    bool LoadCourses(TArray<FCourse>& Out, FSurfaceMap& Map);
}
